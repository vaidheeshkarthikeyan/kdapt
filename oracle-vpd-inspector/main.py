import json
from pathlib import Path
import oracledb


def load_config(path: str = "config.json") -> dict:
    cfg_path = Path(path)
    if not cfg_path.exists():
        raise FileNotFoundError(
            f"Config file {cfg_path} not found. Create it based on config_example.json."
        )
    with cfg_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def connect(cfg: dict) -> oracledb.Connection:
    # Thin mode is default when init_oracle_client() is not called
    return oracledb.connect(user=cfg["user"], password=cfg["password"], dsn=cfg["dsn"])


def try_query(conn: oracledb.Connection, sql_templates: list[str]):
    last_err = None
    with conn.cursor() as cur:
        for sql in sql_templates:
            try:
                cur.execute(sql)
                cols = [d[0] for d in cur.description]
                rows = cur.fetchall()
                return cols, rows, sql
            except Exception as e:  # insufficient privilege or view not found
                last_err = e
        raise last_err


def list_vpd_policies(conn: oracledb.Connection):
    sqls = [
        """
        SELECT
            object_owner,
            object_name,
            policy_name,
            pf_owner,
            package,
            function,
            policy_type,
            enable,
            sel, ins, upd, del
        FROM dba_policies
        ORDER BY object_owner, object_name, policy_name
        """,
        """
        SELECT
            object_owner,
            object_name,
            policy_name,
            pf_owner,
            package,
            function,
            policy_type,
            enable,
            sel, ins, upd, del
        FROM all_policies
        ORDER BY object_owner, object_name, policy_name
        """,
    ]

    try:
        cols, rows, used_sql = try_query(conn, sqls)
    except Exception as e:
        print("No access to DBA_POLICIES/ALL_POLICIES or none found.")
        print(str(e))
        return []

    if not rows:
        print("No VPD policies found.")
        return []

    print(f"Found {len(rows)} VPD policies:\n")
    idx = {c: i for i, c in enumerate(cols)}
    policies = []
    for r in rows:
        print("------------------------------------------------------------")
        print(f"Object     : {r[idx['OBJECT_OWNER']]}.{r[idx['OBJECT_NAME']]}")
        print(f"Policy     : {r[idx['POLICY_NAME']]}")
        pf_owner = r[idx['PF_OWNER']]
        pkg = r[idx['PACKAGE']]
        func = r[idx['FUNCTION']]
        fn = f"{pf_owner + '.' if pf_owner else ''}{pkg + '.' if pkg else ''}{func}"
        print(f"Function   : {fn}")
        print(f"Type       : {r[idx['POLICY_TYPE']]}")
        print(f"Enabled    : {r[idx['ENABLE']]}")
        print(
            "Ops        : "
            f"SELECT={r[idx['SEL']]}, INSERT={r[idx['INS']]}, "
            f"UPDATE={r[idx['UPD']]}, DELETE={r[idx['DEL']]}"
        )
        policies.append(
            {
                "owner": r[idx['OBJECT_OWNER']],
                "object": r[idx['OBJECT_NAME']],
                "policy": r[idx['POLICY_NAME']],
                "pf_owner": pf_owner,
                "package": pkg,
                "function": func,
            }
        )
    print("------------------------------------------------------------")
    return policies


def list_column_level_security(conn: oracledb.Connection):
    sqls = [
        """
        SELECT owner, table_name, policy_name, column_name
        FROM dba_sec_relevant_cols
        ORDER BY owner, table_name, policy_name, column_name
        """,
        """
        SELECT owner, table_name, policy_name, column_name
        FROM all_sec_relevant_cols
        ORDER BY owner, table_name, policy_name, column_name
        """,
    ]

    try:
        cols, rows, used_sql = try_query(conn, sqls)
    except Exception:
        return  # silently skip if not accessible

    if not rows:
        return

    print("\nColumn-level security (sensitive columns):\n")
    print("OWNER.TABLE - POLICY_NAME - COLUMN_NAME")
    for owner, table_name, policy_name, column_name in rows:
        print(f"{owner}.{table_name} - {policy_name} - {column_name}")


def _trigger_vpd_for_object(conn: oracledb.Connection, owner: str, obj: str):
    """
    Execute a harmless query to cause Oracle to apply VPD in this session,
    so V$VPD_POLICY captures the generated predicate text.
    """
    try:
        with conn.cursor() as cur:
            cur.execute(f"SELECT 1 FROM {owner}.{obj} WHERE ROWNUM < 1")
            cur.fetchall()
    except Exception:
        # If select fails (e.g., not a table or insufficient privilege), ignore.
        pass


def list_row_level_predicates(conn: oracledb.Connection, policies: list[dict]):
    """
    Attempt to show the actual row-level predicate text used by VPD policies by:
    1) triggering a no-op SELECT to cause predicate generation
    2) reading V$VPD_POLICY for the current session
    Requires privilege to query V$VPD_POLICY.
    """
    if not policies:
        return

    # Trigger for each unique owner.object
    seen = set()
    for p in policies:
        key = (p["owner"], p["object"])
        if key in seen:
            continue
        seen.add(key)
        _trigger_vpd_for_object(conn, p["owner"], p["object"])

    # Try to read from V$VPD_POLICY for this session
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT /*+ dynamic_sampling(0) */
                       object_schema, object_name, policy, predicate
                  FROM v$vpd_policy
                 WHERE sid = SYS_CONTEXT('USERENV','SID')
                """
            )
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
    except Exception as e:
        print("\nRow-level predicates not available (cannot access V$VPD_POLICY).")
        return

    if not rows:
        print("\nRow-level predicates not recorded for this session.")
        return

    print("\nRow-level predicates (from V$VPD_POLICY for this session):\n")
    idx = {c: i for i, c in enumerate(cols)}
    for r in rows:
        obj_schema = r[idx.get('OBJECT_SCHEMA')]
        obj_name = r[idx.get('OBJECT_NAME')]
        policy = r[idx.get('POLICY')]
        predicate = r[idx.get('PREDICATE')]
        print(f"{obj_schema}.{obj_name} - {policy}: {predicate}")


def show_policy_function_sources(conn: oracledb.Connection, policies: list[dict]):
    """
    For policies owned by the application schema, print the PL/SQL source of the
    policy function (or function within package) so the selection logic can be reviewed.
    Uses ALL_SOURCE; this shows code if the user has rights to view it (typically for own objects).
    """
    if not policies:
        return

    # Focus on user-owned functions to avoid system packages
    with conn.cursor() as cur:
        cur.execute("SELECT USER FROM dual")
        (current_user,) = cur.fetchone()

    targets = set()
    for p in policies:
        pf_owner = (p.get("pf_owner") or "").upper()
        pkg = (p.get("package") or "").upper()
        func = (p.get("function") or "").upper()
        if not func:
            continue
        # Only include functions owned by current user to ensure visibility
        if pf_owner and pf_owner != current_user:
            continue
        targets.add((pf_owner or current_user, pkg, func))

    if not targets:
        return

    print("\nPolicy function source snippets (user-owned):\n")
    for owner, pkg, func in sorted(targets):
        try:
            with conn.cursor() as cur:
                if pkg:
                    # Look inside PACKAGE BODY text
                    cur.execute(
                        """
                        SELECT TEXT
                          FROM ALL_SOURCE
                         WHERE OWNER = :owner
                           AND NAME = :pkg
                           AND TYPE = 'PACKAGE BODY'
                         ORDER BY LINE
                        """,
                        owner=owner,
                        pkg=pkg,
                    )
                    lines = [row[0] for row in cur.fetchall()]
                    full = "".join(lines)
                    up = full.upper()
                    start_token = f"FUNCTION {func}"
                    end_token = f"END {func}"
                    s = up.find(start_token)
                    snippet = None
                    if s != -1:
                        e = up.find(end_token, s)
                        if e != -1:
                            snippet = full[s:e + len(end_token)]
                        else:
                            snippet = full[s:s + 1000]
                    print(f"- {owner}.{pkg}.{func}")
                    if snippet:
                        print(snippet.strip())
                    else:
                        print("  (Could not locate function body in package text)")
                else:
                    cur.execute(
                        """
                        SELECT TEXT
                          FROM ALL_SOURCE
                         WHERE OWNER = :owner
                           AND NAME = :func
                           AND TYPE = 'FUNCTION'
                         ORDER BY LINE
                        """,
                        owner=owner,
                        func=func,
                    )
                    rows = cur.fetchall()
                    print(f"- {owner}.{func}")
                    if rows:
                        print("".join(r[0] for r in rows).strip())
                    else:
                        print("  (No source found in ALL_SOURCE)")
        except Exception as e:
            print(f"- {owner}.{pkg + '.' if pkg else ''}{func}")
            print(f"  (Error reading source: {e})")


def list_user_tables_and_columns(conn: oracledb.Connection):
    with conn.cursor() as cur:
        cur.execute("SELECT USER FROM dual")
        (current_user,) = cur.fetchone()
    with conn.cursor() as cur:
        cur.execute("SELECT table_name FROM user_tables ORDER BY table_name")
        tables = [r[0] for r in cur.fetchall()]
    if not tables:
        print("No user tables found.")
        return
    print(f"\nUser tables and columns (schema {current_user}):\n")
    with conn.cursor() as cur:
        for t in tables:
            print(f"Table: {current_user}.{t}")
            cur.execute(
                """
                SELECT column_name,
                       data_type,
                       data_length,
                       data_precision,
                       data_scale,
                       nullable,
                       data_default
                  FROM user_tab_columns
                 WHERE table_name = :t
                 ORDER BY column_id
                """,
                t=t,
            )
            rows = cur.fetchall()
            for col, dtype, length, prec, scale, nullable, default in rows:
                type_str = dtype
                if dtype in ("CHAR", "NCHAR", "VARCHAR2", "NVARCHAR2", "RAW"):
                    if length is not None:
                        type_str = f"{dtype}({length})"
                elif dtype == "NUMBER":
                    if prec is not None and scale is not None:
                        type_str = f"{dtype}({prec},{scale})"
                    elif prec is not None:
                        type_str = f"{dtype}({prec})"
                print(f"  - {col}: {type_str} NULLABLE={nullable} DEFAULT={default}")
            print()

def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def print_one_record_from_each_user_table(conn: oracledb.Connection):
    with conn.cursor() as cur:
        cur.execute("SELECT USER FROM dual")
        (current_user,) = cur.fetchone()

    with conn.cursor() as cur:
        cur.execute("SELECT table_name FROM user_tables ORDER BY table_name")
        tables = [r[0] for r in cur.fetchall()]

    if not tables:
        print("\nNo user tables found to read data from.")
        return

    print(f"\nOne record from each table (schema {current_user}):\n")

    for t in tables:
        full_name = f"{_quote_ident(current_user)}.{_quote_ident(t)}"
        print("------------------------------------------------------------")
        print(f"Table: {current_user}.{t}")

        sqls = [
            f"SELECT * FROM {full_name} FETCH FIRST 1 ROWS ONLY",
            f"SELECT * FROM {full_name} WHERE ROWNUM <= 1",
        ]

        last_err = None
        row = None
        cols = None
        used_sql = None

        for sql in sqls:
            try:
                with conn.cursor() as cur:
                    cur.execute(sql)
                    cols = [d[0] for d in cur.description] if cur.description else []
                    row = cur.fetchone()
                used_sql = sql
                last_err = None
                break
            except Exception as e:
                last_err = e

        if last_err is not None:
            print(f"  Error reading row: {last_err}")
            continue

        print(f"  SQL: {used_sql}")

        if row is None:
            print("  (no rows)")
            continue

        print(f"  Columns: {cols}")
        try:
            as_map = {cols[i]: row[i] for i in range(len(cols))}
            print(f"  Row: {as_map}")
        except Exception:
            print(f"  Row: {row}")

def main():
    cfg = load_config()
    conn = None
    try:
        conn = connect(cfg)
        list_user_tables_and_columns(conn)
        print_one_record_from_each_user_table(conn)
        policies = list_vpd_policies(conn)
        list_row_level_predicates(conn, policies)
        show_policy_function_sources(conn, policies)
        list_column_level_security(conn)
    finally:
        if conn:
            conn.close()


if __name__ == "__main__":
    main()
