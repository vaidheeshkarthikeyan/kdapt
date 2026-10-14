import ibis

from app.model import OracleConnectionInfo
from app.model.data_source import DataSource
from app.model.metadata.dto import (
    Column,
    Constraint,
    ConstraintType,
    RustWrenEngineColumnType,
    Table,
    TableProperties,
)
from app.model.metadata.metadata import Metadata


class OracleMetadata(Metadata):
    def __init__(self, connection_info: OracleConnectionInfo):
        super().__init__(connection_info)
        self.connection = DataSource.oracle.get_connection(connection_info)

    def get_table_list(self) -> list[Table]:
        # Determine current Oracle schema/owner (defaults to logged-in USER)
        owner_schema = self._get_current_owner()

        sql = f"""
            SELECT
                t.owner AS TABLE_CATALOG,
                t.owner AS TABLE_SCHEMA,
                t.table_name AS TABLE_NAME,
                c.column_name AS COLUMN_NAME,
                c.data_type AS DATA_TYPE,
                c.nullable AS IS_NULLABLE,
                c.column_id AS ORDINAL_POSITION,
                tc.comments AS TABLE_COMMENT,
                cc.comments AS COLUMN_COMMENT
            FROM
                all_tables t
            JOIN
                all_tab_columns c
                ON t.owner = c.owner
                AND t.table_name = c.table_name
            LEFT JOIN
                all_tab_comments tc
                ON tc.owner = t.owner
                AND tc.table_name = t.table_name
            LEFT JOIN
                all_col_comments cc
                ON cc.owner = c.owner
                AND cc.table_name = c.table_name
                AND cc.column_name = c.column_name
            WHERE
                t.owner = '{owner_schema}'
            ORDER BY
                t.table_name, c.column_id
        """
        #  Provide the pre-build schema explicitly with uppercase column names
        #  To avoid potential ibis get schema error:
        #  Solve oracledb DatabaseError: ORA-00942: table or view not found
        schema = ibis.schema(
            {
                "TABLE_CATALOG": "string",
                "TABLE_SCHEMA": "string",
                "TABLE_NAME": "string",
                "COLUMN_NAME": "string",
                "DATA_TYPE": "string",
                "IS_NULLABLE": "string",
                "ORDINAL_POSITION": "int64",
                "TABLE_COMMENT": "string",
                "COLUMN_COMMENT": "string",
            }
        )
        response = (
            self.connection.sql(sql, schema=schema)
            .to_pandas()
            .to_dict(orient="records")
        )

        unique_tables = {}
        for row in response:
            # Use uppercase keys that match the provided schema.
            schema_table = self._format_compact_table_name(
                row["TABLE_SCHEMA"], row["TABLE_NAME"]
            )
            if schema_table not in unique_tables:
                unique_tables[schema_table] = Table(
                    name=schema_table,
                    description=row["TABLE_COMMENT"],
                    columns=[],
                    properties=TableProperties(
                        schema=row["TABLE_SCHEMA"],
                        catalog="",  # Oracle doesn't use catalogs.
                        table=row["TABLE_NAME"],
                    ),
                    primaryKey="",
                )

            unique_tables[schema_table].columns.append(
                Column(
                    name=row["COLUMN_NAME"],
                    type=self._transform_column_type(row["DATA_TYPE"]),
                    notNull=row["IS_NULLABLE"] == "N",
                    description=row["COLUMN_COMMENT"],
                    properties=None,
                )
            )

        return list(unique_tables.values())

    def get_constraints(self) -> list[Constraint]:
        # Scope constraint discovery to the current owner to avoid DBA privileges
        owner_schema = self._get_current_owner()

        schema = ibis.schema(
            {
                "TABLE_SCHEMA": "string",
                "TABLE_NAME": "string",
                "COLUMN_NAME": "string",
                "REFERENCED_TABLE_SCHEMA": "string",
                "REFERENCED_TABLE_NAME": "string",
                "REFERENCED_COLUMN_NAME": "string",
            }
        )

        sql = f"""
            SELECT 
                a.owner AS TABLE_SCHEMA,
                a.table_name AS TABLE_NAME,
                a.column_name AS COLUMN_NAME,
                a_pk.owner AS REFERENCED_TABLE_SCHEMA,
                a_pk.table_name AS REFERENCED_TABLE_NAME,
                a_pk.column_name AS REFERENCED_COLUMN_NAME
            FROM 
                all_cons_columns a
            JOIN 
                all_constraints c 
                ON a.owner = c.owner
                AND a.constraint_name = c.constraint_name
            JOIN 
                all_constraints c_pk 
                ON c.r_owner = c_pk.owner
                AND c.r_constraint_name = c_pk.constraint_name
            JOIN 
                all_cons_columns a_pk
                ON c_pk.owner = a_pk.owner
                AND c_pk.constraint_name = a_pk.constraint_name
            WHERE 
                c.constraint_type = 'R'
                AND a.owner = '{owner_schema}'
            ORDER BY 
                a.owner,
                a.table_name,
                a.column_name
        """
        res = (
            self.connection.sql(sql, schema=schema)
            .to_pandas()
            .to_dict(orient="records")
        )

        constraints = []
        for row in res:
            constraints.append(
                Constraint(
                    constraintName=self._format_constraint_name(
                        row["TABLE_NAME"],
                        row["COLUMN_NAME"],
                        row["REFERENCED_TABLE_NAME"],
                        row["REFERENCED_COLUMN_NAME"],
                    ),
                    constraintTable=self._format_compact_table_name(
                        row["TABLE_SCHEMA"], row["TABLE_NAME"]
                    ),
                    constraintColumn=row["COLUMN_NAME"],
                    constraintedTable=self._format_compact_table_name(
                        row["REFERENCED_TABLE_SCHEMA"], row["REFERENCED_TABLE_NAME"]
                    ),
                    constraintedColumn=row["REFERENCED_COLUMN_NAME"],
                    constraintType=ConstraintType.FOREIGN_KEY,
                )
            )
        return constraints

    def get_version(self) -> str:
        # Try several system views in order of likelihood to be accessible.
        # Many Oracle users lack SELECT on V$INSTANCE or V$VERSION, so we
        # fall back gracefully rather than crashing the metadata init.
        queries = [
            ("SELECT version FROM v$instance", ibis.schema({"VERSION": "string"})),
            (
                "SELECT banner FROM v$version WHERE rownum = 1",
                ibis.schema({"BANNER": "string"}),
            ),
            (
                "SELECT version_full FROM product_component_version WHERE rownum = 1",
                ibis.schema({"VERSION_FULL": "string"}),
            ),
        ]
        for sql, schema in queries:
            try:
                result = (
                    self.connection.sql(sql, schema=schema).to_pandas().iloc[0, 0]
                )
                if result:
                    return str(result)
            except Exception:
                continue
        return "Oracle (version unknown)"

    def _format_compact_table_name(self, schema: str, table: str):
        return f"{schema}.{table}"

    def _format_constraint_name(
        self, table_name, column_name, referenced_table_name, referenced_column_name
    ):
        return f"{table_name}_{column_name}_{referenced_table_name}_{referenced_column_name}"

    def _transform_column_type(self, data_type):
        switcher = {
            "CHAR": RustWrenEngineColumnType.CHAR,
            "NCHAR": RustWrenEngineColumnType.CHAR,
            "VARCHAR2": RustWrenEngineColumnType.VARCHAR,
            "NVARCHAR2": RustWrenEngineColumnType.VARCHAR,
            "CLOB": RustWrenEngineColumnType.TEXT,
            "NCLOB": RustWrenEngineColumnType.TEXT,
            "NUMBER": RustWrenEngineColumnType.DECIMAL,
            "FLOAT": RustWrenEngineColumnType.FLOAT8,
            "BINARY_FLOAT": RustWrenEngineColumnType.FLOAT8,
            "BINARY_DOUBLE": RustWrenEngineColumnType.DOUBLE,
            "DATE": RustWrenEngineColumnType.TIMESTAMP,  # Oracle DATE includes time.
            "TIMESTAMP": RustWrenEngineColumnType.TIMESTAMP,
            "TIMESTAMP WITH TIME ZONE": RustWrenEngineColumnType.TIMESTAMPTZ,
            "TIMESTAMP WITH LOCAL TIME ZONE": RustWrenEngineColumnType.TIMESTAMPTZ,
            "INTERVAL YEAR TO MONTH": RustWrenEngineColumnType.INTERVAL,
            "INTERVAL DAY TO SECOND": RustWrenEngineColumnType.INTERVAL,
            "BLOB": RustWrenEngineColumnType.BYTEA,
            "BFILE": RustWrenEngineColumnType.BYTEA,
            "RAW": RustWrenEngineColumnType.BYTEA,
            "LONG RAW": RustWrenEngineColumnType.BYTEA,
            "ROWID": RustWrenEngineColumnType.CHAR,
            "UROWID": RustWrenEngineColumnType.CHAR,
            "JSON": RustWrenEngineColumnType.JSON,
            "OSON": RustWrenEngineColumnType.JSON,
            "VARCHAR2 WITH JSON": RustWrenEngineColumnType.JSON,
            "BLOB WITH JSON": RustWrenEngineColumnType.JSON,
            "CLOB WITH JSON": RustWrenEngineColumnType.JSON,
        }
        return switcher.get(data_type.upper(), RustWrenEngineColumnType.UNKNOWN)

    def _get_current_owner(self) -> str:
        """Return the current Oracle schema/owner (typically the logged-in USER) in uppercase."""
        schema = ibis.schema({"USERNAME": "string"})
        try:
            owner = (
                self.connection.sql("SELECT USER AS USERNAME FROM dual", schema=schema)
                .to_pandas()
                .iloc[0, 0]
            )
            return (owner or "").upper()
        except Exception:
            # Fallback to uppercase of provided user in connection info if available
            # Note: Metadata base class stores connection_info
            try:
                from app.model import OracleConnectionInfo  # local import to avoid cycles

                if isinstance(self.connection_info, OracleConnectionInfo):  # type: ignore[attr-defined]
                    return self.connection_info.user.get_secret_value().upper()  # type: ignore[union-attr]
            except Exception:
                pass
            return ""  # no owner scoping (not recommended)
