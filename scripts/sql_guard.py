"""Lint SQL files for the queries that hurt.

Splits the file into statements on semicolons, respecting single-quoted
strings, double-quoted and backtick identifiers, and -- / /* */ comments,
then checks each statement for: SELECT *, DELETE/UPDATE without WHERE,
SELECT without LIMIT, DROP without IF EXISTS, and INSERT without an
explicit column list. Each finding carries a rule id (SG001-SG006), a
severity, and a line number.

Exit codes: 0 = clean, 2 = findings, 1 = usage error.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

SELECT_STAR_RE = re.compile(r"\bSELECT\s+\*", re.IGNORECASE)
WHERE_RE = re.compile(r"\bWHERE\b", re.IGNORECASE)
LIMIT_RE = re.compile(r"\bLIMIT\b", re.IGNORECASE)
IF_EXISTS_RE = re.compile(r"\bIF\s+EXISTS\b", re.IGNORECASE)
DELETE_RE = re.compile(r"^\s*DELETE\b", re.IGNORECASE)
UPDATE_RE = re.compile(r"^\s*UPDATE\b", re.IGNORECASE)
SELECT_RE = re.compile(r"^\s*SELECT\b", re.IGNORECASE)
DROP_RE = re.compile(r"^\s*DROP\s+(TABLE|DATABASE)\b", re.IGNORECASE)
INSERT_RE = re.compile(
    r"^\s*INSERT\s+INTO\s+(?:\"[^\"]*\"|`[^`]*`|\[[^\]]*\]|\S+)\s*", re.IGNORECASE
)


def clean_sql(text: str) -> str:
    """Blank out comments and quoted contents, keeping newlines and quotes.

    The returned text keeps the same length and the same newlines as the
    input, so a position in the cleaned text is a position in the file.
    Semicolons inside strings and comments disappear with their contents,
    so splitting the cleaned text on ';' is safe.
    """
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        two = text[i : i + 2]
        if two == "--" and (i + 2 >= n or text[i + 2] in " \t\r\n"):
            # Line comment: blank to the end of the line.
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
        elif two == "/*":
            # Block comment: blank everything except newlines.
            out.append(" ")
            out.append(" ")
            i += 2
            while i < n and text[i : i + 2] != "*/":
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            if i < n:
                out.append(" ")
                out.append(" ")
                i += 2
        elif ch in ("'", '"', "`"):
            # Quoted string or identifier: keep the quotes, blank the rest.
            quote = ch
            out.append(quote)
            i += 1
            while i < n:
                if text[i] == quote:
                    if i + 1 < n and text[i + 1] == quote:
                        out.append(" ")
                        out.append(" ")
                        i += 2
                        continue
                    out.append(quote)
                    i += 1
                    break
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def split_statements(text: str) -> list[tuple[int, str]]:
    """Split cleaned SQL into (line, statement) pairs.

    The line is the 1-based line where the statement starts in the file.
    """
    cleaned = clean_sql(text)
    statements: list[tuple[int, str]] = []
    start = 0
    for index, ch in enumerate(cleaned):
        if ch != ";":
            continue
        chunk = cleaned[start:index]
        stripped = chunk.lstrip()
        if stripped:
            first = start + (len(chunk) - len(stripped))
            line = cleaned[:first].count("\n") + 1
            statements.append((line, chunk))
        start = index + 1
    tail = cleaned[start:]
    stripped = tail.lstrip()
    if stripped:
        first = start + (len(tail) - len(stripped))
        line = cleaned[:first].count("\n") + 1
        statements.append((line, tail))
    return statements


def check_statement(line: int, statement: str) -> list[dict]:
    findings: list[dict] = []

    if SELECT_RE.match(statement):
        if SELECT_STAR_RE.search(statement):
            findings.append(
                {
                    "id": "SG001",
                    "severity": "warn",
                    "line": line,
                    "message": "SELECT *: list the columns instead.",
                }
            )
        if not WHERE_RE.search(statement) and not LIMIT_RE.search(statement):
            findings.append(
                {
                    "id": "SG004",
                    "severity": "warn",
                    "line": line,
                    "message": "SELECT without WHERE and without LIMIT: it reads the whole table.",
                }
            )

    if DELETE_RE.match(statement) and not WHERE_RE.search(statement):
        findings.append(
            {
                "id": "SG002",
                "severity": "error",
                "line": line,
                "message": "DELETE without WHERE: it deletes every row.",
            }
        )

    if UPDATE_RE.match(statement) and not WHERE_RE.search(statement):
        findings.append(
            {
                "id": "SG003",
                "severity": "error",
                "line": line,
                "message": "UPDATE without WHERE: it rewrites every row.",
            }
        )

    if DROP_RE.match(statement) and not IF_EXISTS_RE.search(statement):
        findings.append(
            {
                "id": "SG005",
                "severity": "error",
                "line": line,
                "message": "DROP without IF EXISTS: it fails loudly or drops the wrong thing.",
            }
        )

    match = INSERT_RE.match(statement)
    if match and not statement[match.end() :].lstrip().startswith("("):
        findings.append(
            {
                "id": "SG006",
                "severity": "warn",
                "line": line,
                "message": "INSERT without an explicit column list: it breaks when the table changes.",
            }
        )

    return findings


def check_sql(text: str) -> list[dict]:
    findings: list[dict] = []
    for line, statement in split_statements(text):
        findings.extend(check_statement(line, statement))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sql-guard",
        description="Lint SQL files for unbounded writes, SELECT star and unguarded DROP.",
    )
    parser.add_argument("sql", help="path to the SQL file")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    args = parser.parse_args(argv)

    path = pathlib.Path(args.sql)
    if not path.is_file():
        print(f"sql-guard: not a file: {args.sql}", file=sys.stderr)
        return 1
    findings = check_sql(path.read_text(errors="ignore"))

    if args.format == "json":
        print(json.dumps(findings, indent=2))
    else:
        for finding in findings:
            print(f"{finding['id']} [{finding['severity']}] line {finding['line']}: {finding['message']}")
        if findings:
            errors = sum(1 for f in findings if f["severity"] == "error")
            print(f"{len(findings)} finding(s), {errors} error(s)")
        else:
            print("SQL is clean.")
    return 2 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
