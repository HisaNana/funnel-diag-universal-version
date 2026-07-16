"""Conservative SQL safety checks for user-authored query templates."""

from __future__ import annotations

import re


class SqlSafetyError(ValueError):
    """Raised when a SQL template is outside the supported read-only subset."""


_WRITE_OR_CONTROL_KEYWORDS = {
    "alter",
    "call",
    "copy",
    "create",
    "delete",
    "drop",
    "execute",
    "grant",
    "insert",
    "load",
    "merge",
    "revoke",
    "truncate",
    "update",
}


_PLACEHOLDER_RE = re.compile(r":([A-Za-z_][A-Za-z0-9_]*)")


def validate_readonly_select(sql: str) -> None:
    cleaned = _strip_comments_and_strings(sql).strip().lower()
    if not cleaned:
        raise SqlSafetyError("SQL template must not be empty")
    if ";" in cleaned.rstrip(";"):
        raise SqlSafetyError("SQL template must contain a single statement")
    cleaned = cleaned.rstrip(";").strip()
    if not (cleaned.startswith("select") or cleaned.startswith("with")):
        raise SqlSafetyError("SQL template must be a SELECT statement")

    tokens = set(re.findall(r"\b[a-z_]+\b", cleaned))
    unsafe = tokens.intersection(_WRITE_OR_CONTROL_KEYWORDS)
    if unsafe:
        raise SqlSafetyError(f"SQL template contains unsupported keyword: {sorted(unsafe)[0]}")


def extract_placeholders(sql: str) -> set[str]:
    return set(_PLACEHOLDER_RE.findall(_strip_comments_and_strings(sql)))


def validate_placeholders(sql: str, allowed: set[str]) -> None:
    found = extract_placeholders(sql)
    unknown = found - allowed
    if unknown:
        raise SqlSafetyError(f"SQL template contains unknown placeholders: {', '.join(sorted(unknown))}")


def _strip_comments_and_strings(sql: str) -> str:
    result: list[str] = []
    i = 0
    in_single = False
    in_double = False
    while i < len(sql):
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < len(sql) else ""

        if not in_single and not in_double and ch == "-" and nxt == "-":
            while i < len(sql) and sql[i] != "\n":
                i += 1
            result.append(" ")
            continue
        if not in_single and not in_double and ch == "/" and nxt == "*":
            i += 2
            while i + 1 < len(sql) and not (sql[i] == "*" and sql[i + 1] == "/"):
                i += 1
            i += 2
            result.append(" ")
            continue

        if ch == "'" and not in_double:
            in_single = not in_single
            result.append(" ")
            i += 1
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            result.append(" ")
            i += 1
            continue

        result.append(" " if in_single or in_double else ch)
        i += 1
    return "".join(result)
