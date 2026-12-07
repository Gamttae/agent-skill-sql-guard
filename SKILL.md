---
name: sql-guard
description: "Lint SQL files for the queries that hurt: SELECT star, DELETE and UPDATE without WHERE, SELECT without LIMIT, DROP without IF EXISTS, and INSERT without a column list. Works in Claude Code, Codex, and Gemini CLI as a skill, and in ChatGPT or Gemini chat as a pasted playbook. Use before running a migration, when a query is slow, before a DELETE or UPDATE on production, or in code review."
---

# SQL guard

The most expensive SQL mistakes are the ones that look harmless:
a DELETE that touches every row, a SELECT that reads the whole
table, a DROP that fails loudly or drops the wrong thing. This skill
catches them before the query runs.

## When to use it

- Before running a migration.
- When a query is slow.
- Before a DELETE or UPDATE on production.
- In code review, on any SQL file.

## How it works

### 1. Run the linter

```bash
python scripts/sql_guard.py query.sql
```

The linter splits the file into statements on semicolons, respecting
single-quoted strings and `--` / `/* */` comments, then checks six
rules:

| Rule | What it catches | Severity |
| --- | --- | --- |
| SG001 | SELECT * -- list the columns instead | warn |
| SG002 | DELETE without WHERE -- deletes every row | error |
| SG003 | UPDATE without WHERE -- rewrites every row | error |
| SG004 | SELECT without WHERE and without LIMIT | warn |
| SG005 | DROP TABLE or DROP DATABASE without IF EXISTS | error |
| SG006 | INSERT without an explicit column list | warn |

Exit codes: `0` clean, `2` findings, `1` usage error.
`--format json` prints the findings as JSON.

### 2. Fix errors first, then warnings

Unbounded writes (SG002, SG003) and unguarded drops (SG005) are
errors because they change data you cannot get back. Fix those
before the warnings: SELECT * (SG001), unfiltered reads (SG004),
and column-less inserts (SG006).

### 3. Run the query on a copy of the data

A lint-clean query is not a proven query. Run it against a copy --
a staging database, a restored backup, a test fixture -- and check
the row count matches what you expect before it touches production.

### 4. Re-lint until clean

```bash
python scripts/sql_guard.py query.sql
```

A query that passes the linter and the copy is boring to run, which
is the point.

## The five query questions

The linter catches what is missing. These questions catch what is
wrong. Answer each in one line before running the query:

1. **Which rows does this touch, and how many?** Say the number,
   not "a few".
2. **What happens if it runs twice?** A query that is safe once
   and dangerous twice needs a guard.
3. **Is there a WHERE, and is it the right one?** Read it out
   loud. The wrong WHERE is worse than no WHERE, because it looks
   deliberate.
4. **What is the rollback?** The exact undo -- a backup, a reverse
   migration, a transaction you can roll back.
5. **Did you test it on a copy first?** If not, the answer to the
   other four is a guess.

If any answer is "I don't know", the query is not ready. Fix the
query, not the database.

## Rules

- Never run DELETE or UPDATE without WHERE. Not on production,
  not "just this once", not on a table you think is small.
- Never SELECT * in production code. List the columns; the table
  will gain one you do not want.
- A destructive statement gets tested on a copy first. Every time.
- DROP always uses IF EXISTS.
- Do not lint a query and call it reviewed. The five questions
  need a human (or the agent) to actually answer them.

## Scripts

- `scripts/sql_guard.py` -- stdlib-only SQL linter, rules
  SG001-SG006, `--format json`, exit `0`/`2`/`1`.

Runs on Python 3.9+ with no dependencies. Tests live in `tests/`
and use pytest.

## Using this skill outside Claude Code

The skill is plain Markdown plus one standalone script, so it works
anywhere:

- **Claude Code:** copy this directory to `~/.claude/skills/sql-guard/`
- **Codex:** copy it to `~/.codex/skills/sql-guard/`
- **Gemini CLI:** copy it to `~/.gemini/skills/sql-guard/`
- **ChatGPT / Gemini chat:** paste this file into a Custom GPT's or a
  Gem's instructions (or attach it and say "follow this skill"), then
  run the script in a terminal.
