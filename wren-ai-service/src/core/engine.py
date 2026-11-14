import logging
import os
import re
from abc import ABCMeta, abstractmethod
from typing import Any, Dict, Optional, Tuple

import aiohttp
import sqlglot
from pydantic import BaseModel

logger = logging.getLogger("wren-ai-service")


class EngineConfig(BaseModel):
    provider: str = "wren_ui"
    config: dict = {}


class Engine(metaclass=ABCMeta):
    @abstractmethod
    async def execute_sql(
        self,
        sql: str,
        session: aiohttp.ClientSession,
        dry_run: bool = True,
        **kwargs,
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        ...


def clean_generation_result(result: str) -> str:
    def _normalize_whitespace(s: str) -> str:
        return re.sub(r"\s+", " ", s).strip()

    return (
        _normalize_whitespace(result)
        .replace("```sql", "")
        .replace("```json", "")
        .replace('"""', "")
        .replace("'''", "")
        .replace("```", "")
        .replace(";", "")
    )


def remove_limit_statement(sql: str) -> str:
    # Remove the outer row cap: a trailing LIMIT [n|:p|?|$1] [OFFSET m|:p|?|$1]
    # at the very end of the statement (the caller applies its own row limit).
    # Examples handled:
    #   ... ORDER BY x LIMIT 500
    #   ... LIMIT :n OFFSET :m
    #   ... LIMIT ? OFFSET ?
    #   ... LIMIT $1
    # KDAPT: only the trailing, top-level LIMIT is removed. A LIMIT inside a CTE
    # or subquery is part of the query's meaning ("the first 13 forecast weeks",
    # "top 5 per group") and stripping it silently changed answers. A trailing
    # LIMIT cannot be inside parentheses, since a ")" would follow it.
    # We intentionally do not try to rewrite FETCH FIRST here.
    placeholder = r"(?:\d+|:[a-zA-Z_][a-zA-Z0-9_]*|\?|\$\d+)"
    limit_pattern = rf"(?is)\s*\blimit\s+{placeholder}(?:\s+offset\s+{placeholder})?\s*;?\s*$"
    modified_sql = re.sub(limit_pattern, "", sql)
    # Clean up redundant spaces that may result from removal
    modified_sql = re.sub(r"\s+", " ", modified_sql).strip()
    return modified_sql


_FETCH_FIRST_RE = re.compile(
    r"(?is)\bfetch\s+(?:first|next)\s+(\d+|:[a-zA-Z_][a-zA-Z0-9_]*|\?|\$\d+)\s+rows?\s+only\b"
)

# wren-engine's Trino fork only knows IntervalField {YEAR, MONTH, DAY, HOUR, MINUTE, SECOND}.
# QUARTER and WEEK are valid Trino in upstream but rejected here, so map them down
# to MONTH * 3 and DAY * 7 respectively.
_INTERVAL_QUARTER_RE = re.compile(r"(?i)INTERVAL\s+'(\d+)'\s+QUARTER\b")
_INTERVAL_WEEK_RE = re.compile(r"(?i)INTERVAL\s+'(\d+)'\s+WEEK\b")


def _split_top_level_commas(s: str) -> list[str]:
    """Split a SQL argument list on top-level commas, respecting parens and quoted strings."""
    parts: list[str] = []
    depth = 0
    last = 0
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c == "'":
            i += 1
            while i < n and s[i] != "'":
                i += 2 if s[i] == "\\" else 1
            i += 1
        elif c == "(":
            depth += 1
            i += 1
        elif c == ")":
            depth -= 1
            i += 1
        elif c == "," and depth == 0:
            parts.append(s[last:i])
            last = i + 1
            i += 1
        else:
            i += 1
    parts.append(s[last:])
    return parts


# Pre-sqlglot: rename TO_CHAR to a sentinel so sqlglot's pg->trino transpile
# leaves the function and its format string alone. sqlglot otherwise rewrites
# TO_CHAR -> DATE_FORMAT and translates the Postgres letter codes
# ('YYYY-MM-DD', 'FMDay') into Trino strftime codes ('%Y-%m-%d', 'FM%uay'),
# which then get mangled by wren-engine's v3 rewriter or Postgres execution.
_TO_CHAR_PROTECT_RE = re.compile(r"(?i)\bTO_CHAR\s*\(")


def _protect_to_char(sql: str) -> str:
    return _TO_CHAR_PROTECT_RE.sub("__KDAPT_TOCHAR__(", sql)


_PROTECTED_TOCHAR_RE = re.compile(r"\b__KDAPT_TOCHAR__\s*\(")


def _restore_protected_to_char(sql: str) -> str:
    """Walk each __KDAPT_TOCHAR__(<expr>, '<format>') call. If the format mask
    looks numeric (contains 0 or 9) replace the whole call with
    CAST(<expr> AS VARCHAR) -- wren-engine's rewriter corrupts numeric format
    masks. Otherwise restore the original TO_CHAR.
    """
    out: list[str] = []
    i = 0
    n = len(sql)
    while i < n:
        m = _PROTECTED_TOCHAR_RE.search(sql, i)
        if not m:
            out.append(sql[i:])
            break
        out.append(sql[i:m.start()])
        paren_start = m.end() - 1  # position of '('
        depth = 1
        k = paren_start + 1
        while k < n and depth > 0:
            c = sql[k]
            if c == "'":
                k += 1
                while k < n and sql[k] != "'":
                    k += 2 if sql[k] == "\\" else 1
                k += 1
            elif c == "(":
                depth += 1
                k += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
                k += 1
            else:
                k += 1
        if depth != 0:
            # Malformed -- restore as TO_CHAR and move on.
            out.append("TO_CHAR" + sql[m.end() - 1:])
            break
        args_str = sql[paren_start + 1:k]
        args = _split_top_level_commas(args_str)
        replaced = False
        if len(args) == 2:
            expr = args[0].strip()
            fmt = args[1].strip()
            fmt_match = re.match(r"^'([^']*)'$", fmt)
            if fmt_match and re.search(r"[09]", fmt_match.group(1)):
                out.append(f"CAST({expr} AS VARCHAR)")
                replaced = True
        if not replaced:
            out.append("TO_CHAR" + sql[paren_start:k + 1])
        i = k + 1
    return "".join(out)


def _rewrite_engine_quirks(sql: str) -> str:
    """Apply small textual rewrites to make sqlglot's Trino output digestible
    by wren-engine's stripped-down Trino fork."""
    sql = _FETCH_FIRST_RE.sub(lambda m: f"LIMIT {m.group(1)}", sql)
    sql = _INTERVAL_QUARTER_RE.sub(lambda m: f"INTERVAL '{int(m.group(1)) * 3}' MONTH", sql)
    sql = _INTERVAL_WEEK_RE.sub(lambda m: f"INTERVAL '{int(m.group(1)) * 7}' DAY", sql)
    sql = _restore_protected_to_char(sql)
    return sql


def add_quotes(sql: str) -> Tuple[str, str]:
    """Quote identifiers and translate the LLM's PostgreSQL output to Trino,
    which is the dialect wren-engine's SQL frontend parses.

    Set SKIP_TRANSPILE=true to bypass entirely and ship the LLM SQL as-is
    (only useful when the prompts already emit Trino-compatible SQL, e.g.
    legacy Oracle setups).
    """
    skip_env = os.getenv("SKIP_TRANSPILE", "false").strip().lower()
    if skip_env in ("1", "true", "yes", "on"):
        logger.info("SKIP_TRANSPILE is enabled; bypassing sqlglot.transpile and returning SQL as-is")
        return sql, ""

    read_dialect = os.getenv("SQL_TRANSPILE_READ", "postgres").strip().lower() or None
    write_dialect = os.getenv("SQL_TRANSPILE_WRITE", "trino").strip().lower() or None

    # Hide TO_CHAR from sqlglot so its pg->trino translation doesn't mangle the
    # format mask. We restore it (or rewrite numeric ones to CAST AS VARCHAR)
    # in _rewrite_engine_quirks.
    sql = _protect_to_char(sql)

    try:
        quoted_sql = sqlglot.transpile(
            sql,
            read=read_dialect,
            write=write_dialect,
            identify=True,
            error_level=sqlglot.ErrorLevel.RAISE,
            unsupported_level=sqlglot.ErrorLevel.RAISE,
        )[0]
    except Exception as e:
        logger.exception(f"Error in sqlglot.transpile to {sql}: {e}")

        return "", str(e)

    quoted_sql = _rewrite_engine_quirks(quoted_sql)
    return quoted_sql, ""
