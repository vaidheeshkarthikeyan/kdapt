import importlib
import os
import json
import base64
import re

import httpx
import sqlglot
from sqlglot.errors import SchemaError
from anyio import to_thread
from loguru import logger
from opentelemetry import trace

from app.config import get_config
from app.mdl.core import (
    get_manifest_extractor,
    get_session_context,
    to_json_base64,
)
from app.mdl.java_engine import JavaEngineConnector
from app.model.data_source import DataSource

# InternalServerError / UnprocessableEntityError were added to app.model in a later
# version of the ibis-server codebase. Fall back gracefully so this file works with
# the v0.20.2 base image as well as newer local builds.
try:
    from app.model import InternalServerError, UnprocessableEntityError
except ImportError:
    from app.model.error import WrenError as _WrenError, ErrorCode as _EC, ErrorPhase as _EP

    class UnprocessableEntityError(Exception):
        """Shim: maps to HTTP 422 via WrenError(INVALID_SQL) in older base image."""
        pass

    class InternalServerError(Exception):
        """Shim: maps to HTTP 500 via WrenError(GENERIC_INTERNAL_ERROR) in older base image."""
        pass

# To register custom dialects from ibis library for sqlglot
importlib.import_module("ibis.backends.sql.dialects")

# Register custom dialects
importlib.import_module("app.custom_sqlglot.dialects")

tracer = trace.get_tracer(__name__)


class Rewriter:
    def __init__(
        self,
        manifest_str: str,
        data_source: DataSource = None,
        java_engine_connector: JavaEngineConnector = None,
        experiment=False,
        properties: dict | None = None,
    ):
        self.manifest_str = manifest_str
        self.data_source = data_source
        self.experiment = experiment
        self.properties = properties
        if experiment:
            function_path = get_config().get_remote_function_list_path(data_source)
            self._rewriter = EmbeddedEngineRewriter(function_path)
        else:
            self._rewriter = ExternalEngineRewriter(java_engine_connector)

    @tracer.start_as_current_span("transpile", kind=trace.SpanKind.INTERNAL)
    def _transpile(self, planned_sql: str, schema: dict[str, list[str]] | None = None) -> str:
        read = self._get_read_dialect(self.experiment)
        write = self._get_write_dialect(self.data_source)
        # Parse, optimize, and transpile with column qualification for Oracle
        try:
            parsed = sqlglot.parse_one(planned_sql, read=read)
        except Exception as e:
            # Fallback: when sqlglot cannot parse (e.g., tricky window/alias edge cases),
            # log and return a minimally normalized SQL to keep the request flowing.
            logger.warning("sqlglot.parse_one failed, falling back to minimal Oracle normalization: {}", e)
            sql_out = planned_sql
            if self._get_write_dialect(self.data_source).lower() == "oracle":
                try:
                    sql_out = self._convert_limit_to_fetch_first(sql_out)
                    sql_out = self._force_disambiguate(sql_out)
                    sql_out = self._convert_on_equi_join_to_using(sql_out)
                    sql_out = self._strip_as_in_table_aliases(sql_out)
                    sql_out = self._normalize_oracle_builtins(sql_out)
                    sql_out = self._wrap_group_by_with_outer_order(sql_out)
                except Exception as e2:
                    logger.warning("oracle minimal normalization fallback failed: {}", e2)
            return sql_out
        # Qualify all columns with table names to prevent ORA-00918 ambiguity
        # Support multiple sqlglot versions: prefer qc.qualify(expr, schema=...),
        # fallback to qc.qualify_columns(expr, schema=...) if available.
        from sqlglot.optimizer import simplify as sf
        # Try multiple sqlglot qualify modules for compatibility
        qc = None
        try:
            from sqlglot.optimizer import qualify as qc  # type: ignore[assignment]
        except Exception:
            try:
                from sqlglot.optimizer import qualify_columns as qc  # type: ignore[assignment]
            except Exception:
                qc = None
        qualified = parsed
        if qc is None:
            logger.warning("sqlglot: no qualify module available; skipping column qualification")
        else:
            # Try to qualify with provided schema; if schema invalid, fall back to None
            try:
                if hasattr(qc, "qualify"):
                    qualified = qc.qualify(parsed, schema=schema, dialect=write)  # type: ignore[attr-defined]
                elif hasattr(qc, "qualify_columns"):
                    qualified = qc.qualify_columns(parsed, schema=schema)  # type: ignore[attr-defined]
                else:
                    logger.warning("sqlglot: qualify module without known entry points; skipping")
            except TypeError:
                # Older signature may not accept schema kw; try without it
                try:
                    if hasattr(qc, "qualify"):
                        qualified = qc.qualify(parsed)  # type: ignore[call-arg]
                    elif hasattr(qc, "qualify_columns"):
                        qualified = qc.qualify_columns(parsed)  # type: ignore[call-arg]
                except Exception as e:
                    logger.warning("sqlglot: failed to qualify columns: {}", e)
            except SchemaError as e:
                logger.warning("sqlglot: schema error during qualification (falling back to None): {}", e)
                try:
                    if hasattr(qc, "qualify"):
                        qualified = qc.qualify(parsed, schema=None, dialect=write)  # type: ignore[attr-defined]
                    elif hasattr(qc, "qualify_columns"):
                        qualified = qc.qualify_columns(parsed, schema=None)  # type: ignore[attr-defined]
                except Exception as e2:
                    logger.warning("sqlglot: fallback qualification failed: {}", e2)
        # Simplify and normalize the query
        optimized = sf.simplify(qualified)
        # Generate final SQL for target dialect
        sql_out = optimized.sql(dialect=write, pretty=False)

        # Oracle fix: convert trailing LIMIT n to FETCH FIRST n ROWS ONLY
        if (write or "").lower() == "oracle":
            sql_out = self._convert_limit_to_fetch_first(sql_out)
            # As a last resort, force-disambiguate any bare columns that appear in multiple joined tables
            sql_out = self._force_disambiguate(sql_out)
            # Prefer USING(col) over ON a.col = b.col where safe to avoid Oracle ambiguity
            sql_out = self._convert_on_equi_join_to_using(sql_out)
            # Oracle doesn't allow AS for table aliases: strip it (keep AS for column aliases)
            sql_out = self._strip_as_in_table_aliases(sql_out)
            # Normalize Oracle built-ins and functions possibly turned into identifiers during qualification
            sql_out = self._normalize_oracle_builtins(sql_out)
            # If query contains GROUP BY and also ORDER BY/FETCH, wrap ORDER BY outside to avoid ORA-03162
            sql_out = self._wrap_group_by_with_outer_order(sql_out)

        return sql_out

    def _convert_limit_to_fetch_first(self, sql: str) -> str:
        """Convert a trailing LIMIT n to FETCH FIRST n ROWS ONLY for Oracle.

          Handles cases like:
          ... ) LIMIT 1
          ... LIMIT 10
          Does not alter LIMIT inside subqueries; only the final trailing clause.

          Also handles the case where pushdown_limit (Rust, ANSI dialect) appends
          LIMIT n to a SQL that already ends with FETCH FIRST n ROWS ONLY, producing
          the invalid "LIMIT 100 FETCH FIRST 100 ROWS ONLY" pattern.  In that case
          the stray LIMIT clause is stripped so only FETCH FIRST remains.
        """
        try:
            tail = sql.rstrip()
            # Case 1: SQL has "LIMIT n FETCH FIRST n ROWS ONLY" — strip the LIMIT.
            m_both = re.search(
                r"(?is)\bLIMIT\s+\d+\s+(FETCH\s+FIRST\s+\d+\s+ROWS\s+ONLY)\s*$", tail
            )
            if m_both:
                fetch_clause = m_both.group(1)
                cleaned = tail[: m_both.start()] + fetch_clause
                return cleaned + sql[len(tail):]

            # Case 2: trailing LIMIT n with no FETCH FIRST — replace with FETCH FIRST.
            m = re.search(r"(?is)\bLIMIT\s+(\d+)\s*$", tail)
            if not m:
                return sql
            n = m.group(1)
            start, end = m.span()
            converted = tail[: start] + f"FETCH FIRST {n} ROWS ONLY" + tail[end:]
            # Preserve original trailing whitespace removed by rstrip()
            return converted + sql[len(tail):]
        except Exception:
            return sql


    def _strip_as_in_table_aliases(self, sql: str) -> str:
        """Remove AS keyword used for table aliases in FROM/JOIN clauses for Oracle.

        Oracle supports AS for column aliases but not for table aliases. This function
        removes the AS in patterns like:
          FROM "SCH"."TBL" AS "t"   -> FROM "SCH"."TBL" "t"
          JOIN "SCH"."TBL" AS "t"   -> JOIN "SCH"."TBL" "t"
          FROM (<subquery>) AS "t"    -> FROM (<subquery>) "t"
          JOIN (<subquery>) AS t       -> JOIN (<subquery>) t

        It preserves quotes and spacing, and avoids touching column alias usages by
        anchoring to FROM/JOIN tokens.
        """
        try:
            s = sql
            # FROM ... AS "alias"
            s = re.sub(
                r'(?is)\bFROM\s+("[A-Za-z0-9_]+"\s*\.\s*"[A-Za-z0-9_]+")\s+AS\s+("[A-Za-z0-9_]+")',
                r'FROM \1 \2',
                s,
            )
            # FROM ... AS alias (unquoted alias)
            s = re.sub(
                r'(?is)\bFROM\s+("[A-Za-z0-9_]+"\s*\.\s*"[A-Za-z0-9_]+")\s+AS\s+([A-Za-z0-9_]+)\b',
                r'FROM \1 \2',
                s,
            )
            # JOIN ... AS "alias"
            s = re.sub(
                r'(?is)\bJOIN\s+("[A-Za-z0-9_]+"\s*\.\s*"[A-Za-z0-9_]+")\s+AS\s+("[A-Za-z0-9_]+")',
                r'JOIN \1 \2',
                s,
            )
            # JOIN ... AS alias (unquoted alias)
            s = re.sub(
                r'(?is)\bJOIN\s+("[A-Za-z0-9_]+"\s*\.\s*"[A-Za-z0-9_]+")\s+AS\s+([A-Za-z0-9_]+)\b',
                r'JOIN \1 \2',
                s,
            )
            # FROM <cte_or_table> AS "alias"
            s = re.sub(
                r'(?is)\bFROM\s+("[A-Za-z0-9_]+")\s+AS\s+("[A-Za-z0-9_]+")',
                r'FROM \1 \2',
                s,
            )
            # FROM <cte_or_table> AS alias (unquoted)
            s = re.sub(
                r'(?is)\bFROM\s+([A-Za-z0-9_]+)\s+AS\s+([A-Za-z0-9_]+)\b',
                r'FROM \1 \2',
                s,
            )
            # JOIN <cte_or_table> AS "alias"
            s = re.sub(
                r'(?is)\bJOIN\s+("[A-Za-z0-9_]+")\s+AS\s+("[A-Za-z0-9_]+")',
                r'JOIN \1 \2',
                s,
            )
            # JOIN <cte_or_table> AS alias (unquoted)
            s = re.sub(
                r'(?is)\bJOIN\s+([A-Za-z0-9_]+)\s+AS\s+([A-Za-z0-9_]+)\b',
                r'JOIN \1 \2',
                s,
            )
            # FROM (<subquery>) AS "alias"
            s = re.sub(
                r'(?is)\bFROM\s+(\(\s*SELECT.+?\))\s+AS\s+("[A-Za-z0-9_]+")',
                r'FROM \1 \2',
                s,
            )
            # FROM (<subquery>) AS alias (unquoted)
            s = re.sub(
                r'(?is)\bFROM\s+(\(\s*SELECT.+?\))\s+AS\s+([A-Za-z0-9_]+)\b',
                r'FROM \1 \2',
                s,
            )
            # JOIN (<subquery>) AS "alias"
            s = re.sub(
                r'(?is)\bJOIN\s+(\(\s*SELECT.+?\))\s+AS\s+("[A-Za-z0-9_]+")',
                r'JOIN \1 \2',
                s,
            )
            # JOIN (<subquery>) AS alias (unquoted)
            s = re.sub(
                r'(?is)\bJOIN\s+(\(\s*SELECT.+?\))\s+AS\s+([A-Za-z0-9_]+)\b',
                r'JOIN \1 \2',
                s,
            )
            # Generic fallback: ) AS alias followed by a clause boundary (JOIN/WHERE/ORDER/FETCH/etc.)
            # This targets subquery aliases that previous patterns might miss due to nested parentheses.
            # Guarded with a lookahead to avoid touching SELECT list aliases like "expr) AS col".
            s = re.sub(
                r'(?is)(\))\s+AS\s+("?[A-Za-z0-9_]+"?)\s+(?=(JOIN|WHERE|GROUP|ORDER|FETCH|LIMIT|OFFSET|CONNECT|START|UNION|INTERSECT|EXCEPT|HAVING|QUALIFY|$))',
                r'\1 \2 ',
                s,
            )
            return s
        except Exception:
            return sql
            n = m.group(1)
            start, end = m.span()
            converted = tail[: start] + f"FETCH FIRST {n} ROWS ONLY" + tail[end:]
            # Preserve original trailing whitespace removed by rstrip()
            return converted + sql[len(tail):]
        except Exception:
            return sql

    def _convert_on_equi_join_to_using(self, sql: str) -> str:
        """Convert JOIN ... ON a."COL" = b."COL" to JOIN ... USING("COL") when safe.

        Safety conditions:
        - The equality is on the SAME column name between two different aliases.
        - That qualified column (alias."COL") is NOT referenced elsewhere in the query.
        - We only transform simple ON clauses with a single equi-predicate.
        """
        try:
            s = sql
            # Pattern captures: join ... alias2 [AS] "b" ON "a"."COL" = "b"."COL"
            # We also capture the entire ON predicate span to remove it safely.
            pat = re.compile(
                r"(?is)\bJOIN\s+(?:\"[A-Za-z0-9_]+\"\s*\.\s*)?\"[A-Za-z0-9_]+\"\s+(?:AS\s+)?\"(?P<a2>[A-Za-z0-9_]+)\"\s+ON\s+(?P<on>\"(?P<a1>[A-Za-z0-9_]+)\"\s*\.\s*\"(?P<col>[A-Za-z0-9_]+)\"\s*=\s*\"(?P<a3>[A-Za-z0-9_]+)\"\s*\.\s*\"(?P=col)\")",
            )
            def repl(m: re.Match) -> str:
                on_span = m.group('on')
                a1 = m.group('a1')
                a2_decl = m.group('a2')
                a3 = m.group('a3')
                col = m.group('col')
                # Must be two different aliases around the equality
                if a1 == a3:
                    return m.group(0)
                # Build a query body without the ON predicate occurrence to scan for other references
                before = s[:m.start()]
                after = s[m.end():]
                rest = before + after
                q1 = f'"{a1}"."{col}"'
                q3 = f'"{a3}"."{col}"'
                # If the qualified column appears elsewhere, skip to avoid breaking references (USING removes alias qualification)
                if q1 in rest or q3 in rest:
                    return m.group(0)
                # Replace the ON predicate with USING("COL") while keeping preceding JOIN target and alias
                prefix = s[m.start():m.start()+m.group(0).lower().find(' on ')]
                # However, computing prefix this way is brittle; rebuild by removing the ON ... part only
                text = m.group(0)
                join_without_on = re.sub(r"(?is)\s+ON\s+.+$", "", text)
                return f"{join_without_on} USING (\"{col}\")"
            out = pat.sub(repl, s)
            if out != sql:
                try:
                    logger.info("Applied ON->USING normalization for Oracle on column(s) with identical names where safe")
                except Exception:
                    pass
            return out
        except Exception:
            return sql

    def _wrap_group_by_with_outer_order(self, sql: str) -> str:
        """Wrap grouped queries so ORDER BY/FETCH applies outside the GROUP BY scope for Oracle.

        FROM:
          SELECT <grp_cols>, <aggs>
          FROM ...
          [WHERE ...]
          GROUP BY <grp_cols>
          ORDER BY <expr>
          [FETCH FIRST n ROWS ONLY]

        TO:
          SELECT * FROM (
            SELECT <grp_cols>, <aggs>
            FROM ...
            [WHERE ...]
            GROUP BY <grp_cols>
          ) t
          ORDER BY <expr>
          [FETCH FIRST n ROWS ONLY]
        """
        try:
            s = sql.strip().rstrip(";")
            # Quick checks
            if not re.search(r"(?is)\bGROUP\s+BY\b", s):
                return sql
            # Do NOT attempt wrapping when analytic window functions are present.
            # Regex is conservative: if OVER(...) exists, we skip to avoid breaking
            # ORDER BY inside window clauses like DENSE_RANK() OVER (ORDER BY ...).
            if re.search(r"(?is)\bOVER\s*\(", s):
                return sql
            has_order = re.search(r"(?is)\bORDER\s+BY\b", s) is not None
            has_fetch = re.search(r"(?is)\bFETCH\s+FIRST\b", s) is not None
            if not (has_order or has_fetch):
                return sql
            # Split into main and trailing ORDER/FETCH parts conservatively
            m = re.search(r"(?is)\bORDER\s+BY\b.*$", s)
            order_fetch = ""
            core = s
            if m:
                order_fetch = m.group(0)
                core = s[: m.start()].rstrip()
            else:
                # Try only FETCH without ORDER BY
                m2 = re.search(r"(?is)\bFETCH\s+FIRST\b.*$", s)
                if m2:
                    order_fetch = m2.group(0)
                    core = s[: m2.start()].rstrip()
            # Avoid double-wrapping
            if core.lower().startswith("select * from ("):
                return sql

            # Extract ORDER BY part and optional FETCH part
            orders_part = ""
            fetch_part = ""
            if order_fetch:
                mo = re.match(r"(?is)\s*ORDER\s+BY\s+(?P<orders>.*?)(?P<fetch>\s+FETCH\s+FIRST\b.*)?\s*$", order_fetch)
                if mo:
                    orders_part = (mo.group('orders') or '').strip()
                    fetch_part = (mo.group('fetch') or '').strip()
                else:
                    # only FETCH present
                    fetch_part = order_fetch.strip() if order_fetch.strip().upper().startswith("FETCH ") else ""

            # Helper to split by commas outside parentheses/quotes
            def _split_commas(text: str) -> list[str]:
                items: list[str] = []
                buf: list[str] = []
                depth = 0
                in_q = False
                i = 0
                while i < len(text):
                    ch = text[i]
                    if in_q:
                        if ch == "'":
                            if i + 1 < len(text) and text[i + 1] == "'":
                                buf.append("''")
                                i += 2
                                continue
                            in_q = False
                        buf.append(ch)
                        i += 1
                        continue
                    if ch == "'":
                        in_q = True
                        buf.append(ch)
                        i += 1
                        continue
                    if ch == '(':
                        depth += 1
                    elif ch == ')' and depth > 0:
                        depth -= 1
                    if ch == ',' and depth == 0:
                        items.append(''.join(buf).strip())
                        buf = []
                        i += 1
                        continue
                    buf.append(ch)
                    i += 1
                if buf:
                    items.append(''.join(buf).strip())
                return [it for it in items if it]

            # Extract SELECT list and the rest of the core (FROM ...)
            msel = re.match(r"(?is)\s*select\s+(?P<select>.+?)\s+from\s+(?P<rest>.+)$", core)
            if not msel:
                # Fallback to previous simple wrap
                wrapped = f"SELECT * FROM ( {core} ) t"
                if order_fetch:
                    wrapped = f"{wrapped} {order_fetch}"
                return wrapped

            select_list = msel.group('select').strip()
            rest = msel.group('rest').strip()

            # Collect aliases defined in the select list (case-insensitive, without quotes)
            def _extract_aliases(sel: str) -> set[str]:
                aliases: set[str] = set()
                try:
                    items = _split_commas(sel)
                    for it in items:
                        it_stripped = it.strip()
                        # Try explicit AS alias first
                        m_as = re.match(r'(?is)^(.+?)\s+AS\s+("?[A-Za-z0-9_]+"?)\s*$', it_stripped)
                        if m_as:
                            al = m_as.group(2)
                            aliases.add(al.strip('"').upper())
                            continue
                        # Try trailing alias without AS (expression followed by alias token)
                        m_tr = re.match(r'(?is)^(.+?)\s+("[^"]+"|[A-Za-z0-9_]+)\s*$', it_stripped)
                        if m_tr:
                            al = m_tr.group(2)
                            # Heuristic: ensure it doesn't look like function/expr continuation
                            aliases.add(al.strip('"').upper())
                except Exception:
                    return set()
                return aliases

            select_aliases = _extract_aliases(select_list)

            # Normalize select items to ensure each has an alias, and build outer projection
            def _split_select_items(sel: str) -> list[tuple[str, str]]:
                # returns list of (expr_text, alias_token) where alias_token is quoted/unquoted as in SQL
                items = _split_commas(sel)
                result: list[tuple[str, str]] = []
                used: set[str] = set(a.upper() for a in select_aliases)
                gen_idx = 1
                for it in items:
                    it_stripped = it.strip()
                    m_as = re.match(r'(?is)^(.+?)\s+AS\s+("?[A-Za-z0-9_]+"?)\s*$', it_stripped)
                    if m_as:
                        expr_text = m_as.group(1).strip()
                        al = m_as.group(2)
                        result.append((expr_text, al))
                        used.add(al.strip('"').upper())
                        continue
                    m_tr = re.match(r'(?is)^(.+?)\s+("[^"]+"|[A-Za-z0-9_]+)\s*$', it_stripped)
                    if m_tr:
                        expr_text = m_tr.group(1).strip()
                        al = m_tr.group(2)
                        result.append((expr_text, al))
                        used.add(al.strip('"').upper())
                        continue
                    # No alias present: generate one
                    alias_base = "__SEL_COL"
                    gen_al = f'{alias_base}{gen_idx}'
                    while gen_al.upper() in used:
                        gen_idx += 1
                        gen_al = f'{alias_base}{gen_idx}'
                    used.add(gen_al.upper())
                    result.append((it_stripped, f'"{gen_al}"'))
                    gen_idx += 1
                return result

            select_items = _split_select_items(select_list)
            # Rebuild select_list to ensure all items have explicit aliases
            normalized_select_list = ", ".join([f"{expr} AS {alias}" for expr, alias in select_items])
            # Outer projection must reference only the aliases (not base expressions)
            outer_projection = ", ".join([alias for _, alias in select_items])

            # Build additional inner select items for ORDER BY expressions
            additional: list[str] = []
            rebuilt_orders: list[str] = []
            if orders_part:
                order_items = _split_commas(orders_part)
                used_aliases: set[str] = set()
                base_alias = "__ORDER_KEY"
                for idx, item in enumerate(order_items, start=1):
                    # Preserve direction/NULLS modifiers
                    msuf = re.search(r"(?is)\s+(ASC|DESC)\b(?:\s+NULLS\s+(FIRST|LAST))?\s*$", item)
                    suffix = ""
                    expr = item
                    if msuf:
                        suffix = item[msuf.start():].strip()
                        expr = item[:msuf.start()].strip()
                    # If expr is already a select alias, use it directly to avoid invalid self-reference
                    expr_token = expr.strip().strip('"')
                    if expr_token.upper() in select_aliases and re.match(r'(?is)^[A-Za-z0-9_]+$|^"[^"]+"$', expr.strip()):
                        rebuilt_orders.append(f"{expr}{(' ' + suffix) if suffix else ''}")
                        continue
                    alias = f"{base_alias}{idx}"
                    # Ensure uniqueness and avoid clashing with existing select aliases
                    while alias in used_aliases or re.search(rf"(?i)\b{re.escape(alias)}\b", normalized_select_list):
                        idx += 1
                        alias = f"{base_alias}{idx}"
                    used_aliases.add(alias)
                    alias_quoted = f'"{alias}"'
                    additional.append(f"{expr} AS {alias_quoted}")
                    rebuilt_orders.append(f"{alias_quoted}{(' ' + suffix) if suffix else ''}")

            # Build inner and outer queries preserving original projection
            inner_select = normalized_select_list if not additional else f"{normalized_select_list}, " + ", ".join(additional)
            inner_core = f"SELECT {inner_select} FROM {rest}"
            outer_select = f"SELECT {outer_projection} FROM ( {inner_core} ) t"
            if rebuilt_orders:
                outer = f"{outer_select} ORDER BY {', '.join(rebuilt_orders)}"
            else:
                outer = outer_select
            if fetch_part:
                outer = f"{outer} {fetch_part}"
            return outer
        except Exception:
            return sql


    def _force_disambiguate(self, sql: str) -> str:
        """Best-effort fix for ORA-00918 by qualifying bare identifiers using join ON hints.

        Heuristic:
        - Find ON predicates of the form "alias1"."COL" = "alias2"."COL".
        - For any COL found this way, if we later see an unqualified "COL" token
          (not already part of alias qualification), qualify it with the left alias.
        - Only operate on top-level query text; keep changes conservative using word boundaries
          and skip inside quoted alias-qualified patterns.
        """
        try:
            # Collect ambiguous columns and a preferred alias from ON predicates
            pairs = re.findall(r'"([A-Za-z0-9_]+)"\."([A-Za-z0-9_]+)"\s*=\s*"([A-Za-z0-9_]+)"\."\2"', sql)
            # pairs -> list of (alias_left, COL, alias_right)
            preferred: dict[str, str] = {}
            for alias_left, col, alias_right in pairs:
                # Use the left alias as the default qualifier for this column name
                preferred[col] = alias_left

            # Replace bare occurrences of these columns with preferred qualifier
            def qualify_match_quoted(m: re.Match) -> str:
                col = m.group(1)
                alias = preferred.get(col)
                if not alias:
                    return m.group(0)
                return f'"{alias}"."{col}"'

            def qualify_match_unquoted(m: re.Match) -> str:
                col = m.group(1)
                alias = preferred.get(col.upper()) or preferred.get(col)
                if not alias:
                    return m.group(0)
                return f'"{alias}"."{col.upper()}"'

            for col, alias in preferred.items():
                # Quoted bare token e.g., "COL" not already qualified
                pat_q = rf'(?is)(?<!\.)\b"{re.escape(col)}"\b'
                sql = re.sub(pat_q, qualify_match_quoted, sql)
                # Unquoted bare token e.g., COL not already qualified
                pat_u = rf'(?<!\.)\b{re.escape(col)}\b'
                sql = re.sub(pat_u, qualify_match_unquoted, sql)
        except Exception:
            # best-effort only
            return sql
        return sql

    def _qualify_bare_columns_with_schema(self, sql: str, schema_map: dict | None) -> str:
        """Qualify bare column tokens using schema information and join ON hints.

        - Builds alias -> table mapping from FROM/JOIN clauses.
        - Uses schema_map (flat or nested) to know which columns belong to which table.
        - If a bare column belongs to exactly one joined table, qualify with that alias.
        - If column appears in ON a.col = b.col, prefer the left alias for qualification.
        - Skips if schema_map is empty or no aliases found.
        """
        try:
            if not schema_map:
                return sql

            # Helper to fetch list of columns for (schema, table) or table key
            def get_cols(smap: dict, schema: str | None, table: str) -> list[str]:
                # Support nested {SCHEMA: {TABLE: [COLS]}} and flat {TABLE: [COLS]}
                if schema and isinstance(smap.get(schema), dict):
                    cols = smap.get(schema, {}).get(table)
                    if isinstance(cols, list):
                        return [c.upper() for c in cols]
                cols = smap.get(table)
                if isinstance(cols, list):
                    return [c.upper() for c in cols]
                return []

            # Extract alias -> (schema, table)
            alias_map: dict[str, tuple[str | None, str]] = {}
            # Quoted with alias: FROM "SCH"."TBL" "a" / JOIN ... "b"
            for m in re.finditer(r'(?is)\b(?:FROM|JOIN)\s+(?:"(?P<sch>[A-Za-z0-9_]+)"\s*\.\s*)?"(?P<tbl>[A-Za-z0-9_]+)"\s+(?:AS\s+)?"(?P<alias>[A-Za-z0-9_]+)"', sql):
                sch = m.group('sch').upper() if m.group('sch') else None
                tbl = m.group('tbl').upper()
                al = m.group('alias').upper()
                alias_map[al] = (sch, tbl)
            # Unquoted alias variant: FROM SCH.TBL a
            for m in re.finditer(r'(?is)\b(?:FROM|JOIN)\s+(?:(?P<sch2>[A-Za-z0-9_]+)\s*\.\s*)?(?P<tbl2>[A-Za-z0-9_]+)\s+(?:AS\s+)?(?P<alias2>[A-Za-z0-9_]+)\b', sql):
                sch = m.group('sch2').upper() if m.group('sch2') else None
                tbl = m.group('tbl2').upper()
                al = m.group('alias2').upper()
                alias_map.setdefault(al, (sch, tbl))

            if not alias_map:
                return sql

            # Determine leftmost FROM alias (dict preserves insertion order)
            leftmost_alias = next(iter(alias_map.keys())) if alias_map else None

            # Collect aliases referenced in SELECT list to guide disambiguation
            aliases_in_select: set[str] = set()
            try:
                msel = re.search(r'(?is)^\s*select\s+(?P<sel>.*?)\bfrom\b', sql)
                if msel:
                    sel = msel.group('sel')
                    for mm in re.finditer(r'"(?P<a>[A-Za-z0-9_]+)"\s*\.\s*"[A-Za-z0-9_]+"', sel):
                        aliases_in_select.add(mm.group('a').upper())
                    for mm in re.finditer(r'\b(?P<a2>[A-Za-z0-9_]+)\s*\.\s*[A-Za-z0-9_]+\b', sel):
                        aliases_in_select.add(mm.group('a2').upper())
            except Exception:
                pass

            # Build column -> set(aliases) mapping from schema
            col_to_aliases: dict[str, set[str]] = {}
            for al, (sch, tbl) in alias_map.items():
                cols = get_cols(schema_map, sch, tbl)
                for c in cols:
                    col_to_aliases.setdefault(c, set()).add(al)

            if not col_to_aliases:
                return sql

            # Prefer left alias in ON a."COL" = b."COL"
            preferred: dict[str, str] = {}
            for alias_left, col, alias_right in re.findall(r'"([A-Za-z0-9_]+)"\."([A-Za-z0-9_]+)"\s*=\s*"([A-Za-z0-9_]+)"\."\2"', sql):
                preferred[col.upper()] = alias_left.upper()

            # Replacement functions
            def qualify_q(m: re.Match) -> str:
                col = m.group(1)
                col_u = col.upper()
                # If already qualified (negative lookbehind ensures no dot), still double-check
                if col_u not in col_to_aliases:
                    return m.group(0)
                # Choose alias: preferred > single-owner > skip
                alias = preferred.get(col_u)
                if not alias:
                    owners = col_to_aliases.get(col_u, set())
                    if len(owners) == 1:
                        alias = next(iter(owners))
                    elif len(owners) > 1:
                        sel_owners = [a for a in owners if a in aliases_in_select]
                        if len(sel_owners) == 1:
                            alias = sel_owners[0]
                        elif leftmost_alias:
                            alias = leftmost_alias
                if not alias:
                    return m.group(0)
                return f'"{alias}"."{col}"'

            def qualify_u(m: re.Match) -> str:
                col = m.group(1)
                col_u = col.upper()
                if col_u not in col_to_aliases:
                    return m.group(0)
                alias = preferred.get(col_u)
                if not alias:
                    owners = col_to_aliases.get(col_u, set())
                    if len(owners) == 1:
                        alias = next(iter(owners))
                    elif len(owners) > 1:
                        sel_owners = [a for a in owners if a in aliases_in_select]
                        if len(sel_owners) == 1:
                            alias = sel_owners[0]
                        elif leftmost_alias:
                            alias = leftmost_alias
                if not alias:
                    return m.group(0)
                return f'"{alias}"."{col_u}"'

            out = sql
            # Qualify quoted bare tokens: "COL"
            out = re.sub(r'(?is)(?<!\.)\b"([A-Za-z0-9_]+)"\b', qualify_q, out)
            # Qualify unquoted bare tokens: COL
            out = re.sub(r'(?<!\.)\b([A-Za-z0-9_]+)\b', qualify_u, out)
            return out
        except Exception:
            return sql

    def _normalize_oracle_builtins(self, sql: str) -> str:
        """Normalize common Oracle built-ins accidentally quoted or treated as identifiers.

        Currently handles:
        - "SYSDATE" -> SYSDATE
        - Avoids qualifying SYSDATE as a column
        """
        try:
            # Unquote SYSDATE in various quoting/spacing forms (case-insensitive)
            sql = re.sub(r'(?i)"\s*SYSDATE\s*"', 'SYSDATE', sql)
            # Remove accidental alias qualification like alias."SYSDATE" or alias.SYSDATE
            sql = re.sub(r'(?i)\b"?[A-Za-z0-9_]+"?\s*\.\s*"?SYSDATE"?', 'SYSDATE', sql)
            # Normalize any remaining different-case occurrences to SYSDATE
            sql = re.sub(r'(?i)\bSYSDATE\b', 'SYSDATE', sql)
        except Exception:
            return sql
        return sql

    def _rewrite_oracle_tochar_weekday(self, sql: str) -> str:
        s = sql
        out: list[str] = []
        i = 0
        n = len(s)
        key = "to_char("
        while i < n:
            idx = s.lower().find(key, i)
            if idx == -1:
                out.append(s[i:])
                break
            out.append(s[i:idx])
            j = idx + len(key)
            depth = 1
            in_q = False
            while j < n:
                ch = s[j]
                if in_q:
                    if ch == "'":
                        if j + 1 < n and s[j + 1] == "'":
                            j += 2
                            continue
                        else:
                            in_q = False
                            j += 1
                            continue
                    else:
                        j += 1
                        continue
                else:
                    if ch == "'":
                        in_q = True
                        j += 1
                        continue
                    if ch == '(':
                        depth += 1
                    elif ch == ')':
                        depth -= 1
                        if depth == 0:
                            j += 1
                            break
                    j += 1
            call = s[idx:j]
            inner = call[len("to_char(") : -1]
            # split args by commas not inside quotes/parentheses
            parts: list[str] = []
            buf: list[str] = []
            depth2 = 0
            in_q2 = False
            k = 0
            m = len(inner)
            while k < m:
                ch2 = inner[k]
                if in_q2:
                    if ch2 == "'":
                        if k + 1 < m and inner[k + 1] == "'":
                            buf.append("''")
                            k += 2
                            continue
                        else:
                            buf.append(ch2)
                            in_q2 = False
                            k += 1
                            continue
                    else:
                        buf.append(ch2)
                        k += 1
                        continue
                else:
                    if ch2 == "'":
                        in_q2 = True
                        buf.append(ch2)
                        k += 1
                        continue
                    if ch2 == '(':
                        depth2 += 1
                    elif ch2 == ')' and depth2 > 0:
                        depth2 -= 1
                    if ch2 == ',' and depth2 == 0:
                        parts.append(''.join(buf).strip())
                        buf = []
                        k += 1
                        continue
                    buf.append(ch2)
                    k += 1
            parts.append(''.join(buf).strip())
            repl = None
            if len(parts) >= 2:
                second = parts[1].strip().strip().upper()
                if second == "'D'":
                    first = parts[0].strip()
                    first_u = first.upper()
                    if not re.search(r"(?is)\bCAST\s*\(.*\bAS\s+DATE\b", first_u):
                        date_expr = f"CAST({first} AS DATE)"
                    else:
                        date_expr = first
                    repl = (
                        "(CASE TO_CHAR("
                        + f"{date_expr}, 'DY', 'NLS_DATE_LANGUAGE=AMERICAN') "
                        + "WHEN 'MON' THEN '1' "
                        + "WHEN 'TUE' THEN '2' "
                        + "WHEN 'WED' THEN '3' "
                        + "WHEN 'THU' THEN '4' "
                        + "WHEN 'FRI' THEN '5' "
                        + "WHEN 'SAT' THEN '6' "
                        + "WHEN 'SUN' THEN '7' END)"
                    )
            if repl is None:
                out.append(call)
            else:
                out.append(repl)
            i = j
        return ''.join(out)

    @tracer.start_as_current_span("rewrite", kind=trace.SpanKind.INTERNAL)
    async def rewrite(self, sql: str, skip_transpile: bool = False) -> str:
        # LOG 1: Input SQL from LLM
        logger.info("=" * 80)
        logger.info("REWRITE STAGE 1 - INPUT SQL FROM LLM:")
        logger.info(sql)
        logger.info("=" * 80)

        # Global passthrough: allow disabling all rewriting via env/config
        try:
            cfg = get_config()
        except Exception:
            cfg = None
        passthrough_env = str(os.getenv("rewriter_passthrough", "")).lower() in ("1", "true", "yes", "on")
        passthrough_cfg = bool(getattr(cfg, "rewrite_passthrough", False)) if cfg else False
        if passthrough_env or passthrough_cfg:
            try:
                logger.info("Rewriter passthrough enabled; returning SQL as-is")
            except Exception:
                pass
            return sql

        manifest_str = (
            self._extract_manifest(self.manifest_str, sql) or self.manifest_str
        )
        # Manifest logging disabled - binary data takes up too much space
        # logger.debug("Extracted manifest: {}", manifest_str)

        # Phase 1: Force MDL bypass for Oracle (or when env flag is set), else use heuristic bypass
        cfg = get_config()
        env_bypass = getattr(cfg, "rewrite_bypass_mdl", False)
        oracle_bypass = self.data_source == DataSource.oracle
        effective_bypass = bool(env_bypass or oracle_bypass)
        if effective_bypass:
            planned_sql = sql
            logger.info(
                "Bypassing wren-engine (forced). env_bypass={}, oracle_bypass={}, data_source={}",
                env_bypass,
                oracle_bypass,
                self.data_source,
            )
        elif self._should_bypass_engine(sql):
            planned_sql = sql
            logger.info("Bypassing wren-engine (simple qualified query passthrough)")
        else:
            # LOG 2: Planned SQL from WREN Engine
            planned_sql = await self._rewriter.rewrite(manifest_str, sql)
        logger.info("=" * 80)
        logger.info("REWRITE STAGE 2 - PLANNED SQL FROM WREN ENGINE:")
        logger.info(planned_sql)
        logger.info("=" * 80)

        # Log transpile decision
        logger.info("TRANSPILE DECISION: skip_transpile={}, data_source={}", skip_transpile, self.data_source)

        # If skip_transpile is True, or there is no data_source, bypass sqlglot transpilation
        will_transpile = not (skip_transpile or not self.data_source)
        logger.info("WILL TRANSPILE: {}", will_transpile)

        # Choose manifest for maps: when bypassing, use the full manifest (extraction may miss compact names)
        manifest_for_maps = self.manifest_str if effective_bypass else manifest_str

        # Build an alias map from MDL and apply to planned SQL BEFORE transpilation
        try:
            alias_map = self._build_alias_map(manifest_for_maps)
            logger.info("Alias map size: {}", len(alias_map) if alias_map else 0)
        except Exception as e:
            alias_map = {}
            logger.warning("failed to build alias map from manifest: {}", e)

        planned_after_alias = planned_sql
        try:
            tmp = self._apply_alias_map(planned_sql, alias_map)
            if tmp != planned_sql:
                logger.info("Applied MDL alias mapping to planned SQL")
                logger.info("Before alias map:\n{}", planned_sql)
                logger.info("After  alias map:\n{}", tmp)
            planned_after_alias = tmp
        except Exception as e:
            logger.warning("failed to apply alias map: {}", e)

        try:
            if self.data_source == DataSource.oracle:
                tmp2 = self._rewrite_oracle_tochar_weekday(planned_after_alias)
                if tmp2 != planned_after_alias:
                    logger.info("Rewrote Oracle TO_CHAR('D') weekday to deterministic form")
                    logger.info("Before weekday rewrite:\n{}", planned_after_alias)
                    logger.info("After  weekday rewrite:\n{}", tmp2)
                planned_after_alias = tmp2
        except Exception as e:
            logger.warning("weekday rewrite failed: {}", e)

        # Build a schema mapping from the selected manifest for reliable qualification
        schema_map = None
        try:
            schema_map = self._sanitize_schema_map(self._build_sqlglot_schema(manifest_for_maps))
        except Exception as e:
            logger.warning("failed to build sqlglot schema from manifest: {}", e)

        dialect_sql = (
            planned_after_alias
            if skip_transpile or not self.data_source
            else self._transpile(planned_after_alias, schema=schema_map)
        )
        # Even when skipping transpile, apply Oracle-specific normalization to the final SQL
        try:
            if self.data_source == DataSource.oracle:
                before_norm = dialect_sql
                dialect_sql = self._convert_limit_to_fetch_first(dialect_sql)
                # _force_disambiguate: only run on queries that have JOINs (where ON-based
                # ambiguity can arise). Skip for simple single-table queries — less noise.
                if re.search(r"(?i)\bJOIN\b.*\bON\b", dialect_sql):
                    dialect_sql = self._force_disambiguate(dialect_sql)
                # _qualify_bare_columns_with_schema: disabled — LLM-generated Oracle SQL is
                # already column-qualified; this pass can double-qualify and break aliases.
                # _convert_on_equi_join_to_using: disabled — USING() conversion is unreliable
                # when join columns appear elsewhere in the query (substring check mismatches).
                dialect_sql = self._strip_as_in_table_aliases(dialect_sql)
                dialect_sql = self._normalize_oracle_builtins(dialect_sql)
                # _wrap_group_by_with_outer_order: disabled — Oracle 12c+ supports ORDER BY
                # directly after GROUP BY; this wrapping breaks window functions.
                if dialect_sql != before_norm:
                    logger.info("Applied Oracle normalization on final SQL (post-transpile or bypass)")
                    logger.info("Before normalize:\n{}", before_norm)
                    logger.info("After  normalize:\n{}", dialect_sql)
        except Exception as e:
            logger.warning("oracle normalization pass failed: {}", e)
        # Attempt to de-duplicate schema prefixes like SCHEMA.SCHEMA_TABLE universally (safe no-op otherwise)
        try:
            before_fix = dialect_sql
            # Log potential matches before applying fix for better observability
            self._log_oracle_schema_prefix_matches(before_fix)
            dialect_sql = self._dedupe_oracle_schema_prefix(dialect_sql)
            if before_fix != dialect_sql:
                logger.info("Applied schema-prefix dedupe on table identifiers")
                logger.info("Before dedupe:\n{}", before_fix)
                logger.info("After dedupe:\n{}", dialect_sql)
        except Exception as e:
            logger.warning("schema prefix dedupe failed: {}", e)

        # LOG 3: Final SQL going to database
        logger.info("=" * 80)
        logger.info("REWRITE STAGE 3 - FINAL SQL TO DATABASE:")
        logger.info(dialect_sql)
        logger.info("=" * 80)

        return dialect_sql

    def _should_bypass_engine(self, sql: str) -> bool:
        """Return True if we can safely skip wren-engine planning.

        Heuristics (conservative):
        - Single SELECT (no WITH/CTE)
        - Has FROM with quoted identifiers and explicit table aliases
        - All column references appear qualified with an alias (e.g., "t"."COL")
        - No model function calls or templated tokens
        """
        s = sql.strip()
        # No CTE/with
        if re.search(r"(?is)^\s*with\b", s):
            return False
        # Must contain FROM
        if " from " not in s.lower():
            return False
        # Require at least one FROM/JOIN that uses a schema-qualified table: "SCHEMA"."TABLE" AS "x"
        # Anchor to FROM/JOIN to avoid matching alias.column patterns.
        if not re.search(r"(?is)\b(from|join)\s+\"[A-Za-z0-9_]+\"\s*\.\s*\"[A-Za-z0-9_]+\"(\s+(AS\s+)?\"[A-Za-z0-9_]+\")?", s):
            return False
        # Allow passthrough even if some bare column tokens exist; sqlglot transpile will qualify them.
        return True

    def _sanitize_schema_map(self, schema_map: dict[str, list[str]] | None) -> dict[str, list[str]]:
        """Ensure schema map has flat, non-empty string keys and list[str] values."""
        result: dict[str, list[str]] = {}
        if not schema_map:
            return result
        for k, v in schema_map.items():
            if not k or not isinstance(k, str):
                continue
            cols: list[str] = []
            if isinstance(v, (list, tuple, set)):
                for c in v:
                    if isinstance(c, str) and c:
                        cols.append(c)
            if cols:
                result[k] = sorted(set(cols))
        return result

    def _build_sqlglot_schema(self, manifest_b64: str) -> dict:
        """Build a sqlglot schema mapping from the current manifest.

        Returns either a flat mapping {TABLE: [COLS]} or a nested mapping
        {SCHEMA: {TABLE: [COLS]}} depending on whether names include a dot.
        Names are uppercased to match Oracle identifiers in generated SQL.
        """
        if not manifest_b64:
            return {}
        data = json.loads(base64.b64decode(manifest_b64).decode("utf-8"))
        flat_schema: dict[str, set[str]] = {}
        # Manifest structures may vary; support common shapes
        models = []
        if isinstance(data, dict):
            if "models" in data and isinstance(data["models"], list):
                models = data["models"]
            elif "Relations" in data and isinstance(data["Relations"], list):
                models = data["Relations"]
        for m in models:
            try:
                name = m.get("name") or m.get("table") or m.get("relationName")
                cols = m.get("columns") or m.get("Columns") or []
                if not name or not isinstance(cols, list):
                    continue
                tname = str(name).upper()
                if tname not in flat_schema:
                    flat_schema[tname] = set()
                for c in cols:
                    if isinstance(c, dict):
                        colname = c.get("name") or c.get("column")
                        if colname:
                            flat_schema[tname].add(str(colname).upper())
                    elif isinstance(c, str):
                        flat_schema[tname].add(c.upper())
            except Exception:
                continue
        # Decide nesting: if any table contains a dot, use nested {SCHEMA: {TABLE: [...]}}
        has_dot = any("." in t for t in flat_schema.keys())
        if not has_dot:
            return {t: sorted(list(cols)) for t, cols in flat_schema.items()}
        nested: dict[str, dict[str, list[str]]] = {}
        for t, cols in flat_schema.items():
            if "." in t:
                schema_name, table_name = t.split(".", 1)
                if schema_name and table_name:
                    nested.setdefault(schema_name, {})[table_name] = sorted(list(cols))
        return nested

    def _build_alias_map(self, manifest_b64: str) -> dict[str, tuple[str, str]]:
        """Return a mapping of compact alias (SCHEMA_TABLE) -> (SCHEMA, TABLE) from MDL manifest.

        We derive aliases from model names that include a dot (SCHEMA.TABLE). The compact alias is
        constructed as f"{SCHEMA}_{TABLE}" uppercased to match LLM patterns. Returns an empty dict if
        manifest is unavailable or does not include such info.
        """
        if not manifest_b64:
            return {}
        data = json.loads(base64.b64decode(manifest_b64).decode("utf-8"))
        aliases: dict[str, tuple[str, str]] = {}
        models = []
        if isinstance(data, dict):
            if "models" in data and isinstance(data["models"], list):
                models = data["models"]
            elif "Relations" in data and isinstance(data["Relations"], list):
                models = data["Relations"]
        for m in models:
            try:
                # Prefer explicit schema in name if present
                name = m.get("name") or m.get("table") or m.get("relationName")
                sch = None
                tbl = None
                if isinstance(name, str) and "." in name:
                    schema_name, table_name = name.split(".", 1)
                    sch = str(schema_name).upper()
                    tbl = str(table_name).upper()
                # Fallback: use tableReference.schema/table (per mdl.schema.json)
                if (not sch or not tbl) and isinstance(m.get("tableReference"), dict):
                    tr = m["tableReference"]
                    tr_schema = tr.get("schema") or tr.get("Schema")
                    tr_table = tr.get("table") or tr.get("Table")
                    if tr_table:
                        tbl = str(tr_table).upper()
                        if tr_schema:
                            sch = str(tr_schema).upper()
                        else:
                            # If schema missing, also derive from top-level manifest.schema when available
                            top_schema = None
                            if isinstance(data, dict):
                                top_schema = data.get("schema") or data.get("Schema")
                            if top_schema:
                                sch = str(top_schema).upper()
                if sch and tbl:
                    compact = f"{sch}_{tbl}"
                    aliases[compact] = (sch, tbl)
            except Exception:
                continue
        return aliases

    def _apply_alias_map(self, sql: str, alias_map: dict[str, tuple[str, str]]) -> str:
        """Rewrite occurrences of SCHEMA.SCHEMA_TABLE -> SCHEMA.TABLE based on MDL alias map.

        Handles quoted and unquoted variants, and preserves original quoting style found in SQL.
        """
        if not alias_map:
            return sql
        out = sql
        for compact, (sch, tbl) in alias_map.items():
            # Build regexes for the four quoting variants
            # "SCH"."SCH_TBL"
            pat1 = re.compile(rf'"{re.escape(sch)}"\."{re.escape(compact)}"')
            # SCH.SCH_TBL (case-insensitive)
            pat2 = re.compile(rf'\b{re.escape(sch)}\.{re.escape(compact)}\b', flags=re.IGNORECASE)
            # "SCH".SCH_TBL
            pat3 = re.compile(rf'"{re.escape(sch)}"\.{re.escape(compact)}\b', flags=re.IGNORECASE)
            # SCH."SCH_TBL"
            pat4 = re.compile(rf'\b{re.escape(sch)}\."{re.escape(compact)}"', flags=re.IGNORECASE)
            # Standalone compact identifier (quoted): "SCH_TBL"
            pat5 = re.compile(rf'"{re.escape(compact)}"')
            # Standalone compact identifier (unquoted), ensure not part of a qualified name (no preceding dot)
            pat6 = re.compile(rf'(?<!\.)\b{re.escape(compact)}\b', flags=re.IGNORECASE)

            before = out
            out = pat1.sub(f'"{sch}"."{tbl}"', out)
            out = pat2.sub(lambda m: f'{m.group(0).split(".")[0]}.{tbl}', out)
            out = pat3.sub(lambda m: f'"{sch}".{tbl}', out)
            out = pat4.sub(lambda m: f'{sch}."{tbl}"', out)
            out = pat5.sub(f'"{sch}"."{tbl}"', out)
            out = pat6.sub(lambda m: f'{sch}.{tbl}', out)
            if out != before:
                try:
                    logger.info('Alias map applied: {} -> "{}"."{}"', compact, sch, tbl)
                except Exception:
                    pass
        # Generic fallback: map any standalone SCH_TBL to SCH.TABLE if SCH is a known schema
        try:
            if alias_map:
                known_schemas = {sch for (sch, _tbl) in alias_map.values()}
                # Quoted standalone: "SCH_TBL"
                def repl_q(m: re.Match) -> str:
                    token = m.group(1)
                    parts = token.split("_", 1)
                    if len(parts) != 2:
                        return m.group(0)
                    sch, tbl = parts[0].upper(), parts[1].upper()
                    if sch in known_schemas:
                        try:
                            logger.info('Alias generic applied: {} -> "{}"."{}"', token, sch, tbl)
                        except Exception:
                            pass
                        return f'"{sch}"."{tbl}"'
                    return m.group(0)
                out_new = re.sub(r'"([A-Za-z0-9_]+_[A-Za-z0-9_]+)"', repl_q, out)

                # Unquoted standalone (ensure not already qualified)
                def repl_u(m: re.Match) -> str:
                    token = m.group(1)
                    parts = token.split("_", 1)
                    if len(parts) != 2:
                        return m.group(0)
                    sch, tbl = parts[0].upper(), parts[1].upper()
                    if sch in known_schemas:
                        try:
                            logger.info('Alias generic applied: {} -> {}.{}', token, sch, tbl)
                        except Exception:
                            pass
                        return f'{sch}.{tbl}'
                    return m.group(0)
                out_new2 = re.sub(r'(?<!\.)\b([A-Za-z0-9_]+_[A-Za-z0-9_]+)\b', repl_u, out_new)
                out = out_new2
        except Exception:
            return out
        return out

    def _dedupe_oracle_schema_prefix(self, sql: str) -> str:
        """Fix patterns like "SCHEMA"."SCHEMA_TABLE" -> "SCHEMA"."TABLE".

        Unconditionally removes a single leading "<SCHEMA>_" from the table part when schema matches.
        Repeats until no change to handle accidental multi-prefixing.
        Only operates on quoted identifiers to avoid false positives.
        """
        # Remove one or more duplicated '<SCHEMA>_' prefixes in the table token, covering quoting variants
        quoted_pat = re.compile(r'"([A-Za-z0-9_]+)"\."(?:\1_)+([A-Za-z0-9_]+)"')                    # "SCH"."SCH_TBL"
        unquoted_pat = re.compile(r'\b([A-Za-z0-9_]+)\.(?:\1_)+([A-Za-z0-9_]+)\b', flags=re.IGNORECASE)  # SCH.SCH_TBL
        mixed_qs_uq = re.compile(r'"([A-Za-z0-9_]+)"\.(?:\1_)+([A-Za-z0-9_]+)\b', flags=re.IGNORECASE)   # "SCH".SCH_TBL
        mixed_us_qq = re.compile(r'\b([A-Za-z0-9_]+)\."(?:\1_)+([A-Za-z0-9_]+)"', flags=re.IGNORECASE)   # SCH."SCH_TBL"
        changed = True
        out = sql
        while changed:
            changed = False
            # quoted replacements
            def repl_q(m: re.Match) -> str:
                nonlocal changed
                changed = True
                sch = m.group(1)
                rest = m.group(2)
                return f'"{sch}"."{rest}"'
            out_new = quoted_pat.sub(repl_q, out)

            # unquoted replacements (preserve original case as captured)
            def repl_u(m: re.Match) -> str:
                nonlocal changed
                changed = True
                sch = m.group(1)
                rest = m.group(2)
                return f'{sch}.{rest}'
            out_new2 = unquoted_pat.sub(repl_u, out_new)

            # mixed quoted schema + unquoted table
            def repl_m1(m: re.Match) -> str:
                nonlocal changed
                changed = True
                sch = m.group(1)
                rest = m.group(2)
                return f'"{sch}".{rest}'
            out_new3 = mixed_qs_uq.sub(repl_m1, out_new2)

            # mixed unquoted schema + quoted table
            def repl_m2(m: re.Match) -> str:
                nonlocal changed
                changed = True
                sch = m.group(1)
                rest = m.group(2)
                return f'{sch}."{rest}"'
            out_new4 = mixed_us_qq.sub(repl_m2, out_new3)

            if out_new4 != out:
                out = out_new4
            else:
                break
        return out

    def _log_oracle_schema_prefix_matches(self, sql: str) -> None:
        """Log occurrences of duplicated schema prefixes for diagnostics."""
        try:
            patterns = [
                re.compile(r'"([A-Za-z0-9_]+)"\."(?:\1_)+([A-Za-z0-9_]+)"'),
                re.compile(r'\b([A-Za-z0-9_]+)\.(?:\1_)+([A-Za-z0-9_]+)\b', flags=re.IGNORECASE),
                re.compile(r'"([A-Za-z0-9_]+)"\.(?:\1_)+([A-Za-z0-9_]+)\b', flags=re.IGNORECASE),
                re.compile(r'\b([A-Za-z0-9_]+)\."(?:\1_)+([A-Za-z0-9_]+)"', flags=re.IGNORECASE),
            ]
            total = 0
            for pat in patterns:
                for m in pat.finditer(sql):
                    total += 1
                    sch = m.group(1)
                    rest = m.group(2)
                    logger.info('Candidate fix: schema={}, table_with_dup={} -> fixed_table={}', sch, f'{sch}_{rest}', rest)
            if total:
                logger.info("Found {} duplicated schema prefix match(es) in SQL", total)
            else:
                logger.info("No duplicated schema prefix patterns found in SQL for Oracle dedupe")
        except Exception as e:
            logger.warning("Failed to log Oracle schema-prefix matches: {}", e)

    @tracer.start_as_current_span("extract_manifest", kind=trace.SpanKind.INTERNAL)
    def _extract_manifest(self, manifest_str: str, sql: str) -> str:
        try:
            extractor = get_manifest_extractor(manifest_str)
            tables = extractor.resolve_used_table_names(sql)
            manifest = extractor.extract_by(tables)
            return to_json_base64(manifest)
        except Exception as e:
            self._rewriter.handle_extract_exception(e)

    @classmethod
    def _get_read_dialect(cls, experiment) -> str | None:
        return None if experiment else "trino"

    @classmethod
    def _get_write_dialect(cls, data_source: DataSource) -> str:
        if data_source == DataSource.canner:
            return "trino"
        elif data_source in {
            DataSource.local_file,
            DataSource.s3_file,
            DataSource.minio_file,
            DataSource.gcs_file,
        }:
            return "duckdb"
        return data_source.name


class ExternalEngineRewriter:
    def __init__(self, java_engine_connector: JavaEngineConnector):
        self.java_engine_connector = java_engine_connector

    @tracer.start_as_current_span("external_rewrite", kind=trace.SpanKind.CLIENT)
    async def rewrite(self, manifest_str: str, sql: str) -> str:
        try:
            return await self.java_engine_connector.dry_plan(manifest_str, sql)
        except httpx.ConnectError as e:
            raise WrenEngineError(f"Can not connect to Java Engine: {e}")
        except httpx.TimeoutException as e:
            raise WrenEngineError(f"Timeout when connecting to Java Engine: {e}")
        except httpx.HTTPStatusError as e:
            raise RewriteError(e.response.text)

    @staticmethod
    def handle_extract_exception(e: Exception):
        logger.warning("Error when extracting manifest: {}", e)


class EmbeddedEngineRewriter:
    def __init__(self, function_path: str):
        self.function_path = function_path

    @tracer.start_as_current_span("embedded_rewrite", kind=trace.SpanKind.INTERNAL)
    async def rewrite(self, manifest_str: str, sql: str) -> str:
        try:
            session_context = get_session_context(manifest_str, self.function_path)
            return await to_thread.run_sync(session_context.transform_sql, sql)
        except Exception as e:
            raise RewriteError(str(e))

    @staticmethod
    def handle_extract_exception(e: Exception):
        raise RewriteError(str(e))


class RewriteError(UnprocessableEntityError):
    def __init__(self, message: str):
        super().__init__(message)


class WrenEngineError(InternalServerError):
    def __init__(self, message: str):
        super().__init__(message)
