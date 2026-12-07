# agent-skill-sql-guard

A portable agent skill for linting SQL files for the queries that
hurt: SELECT star, DELETE and UPDATE without WHERE, SELECT without
LIMIT, DROP without IF EXISTS, and INSERT without a column list. It
works in Claude Code, Codex, and Gemini CLI as a skill, and in
ChatGPT or Gemini chat as a pasted playbook.

The most expensive SQL mistakes are the ones that look harmless: a
DELETE that touches every row, a SELECT that reads the whole table,
a DROP that fails loudly or drops the wrong thing.

## Install

```bash
git clone https://github.com/Gamttae/agent-skill-sql-guard.git
```

Then copy the directory into your agent's skills folder (same `SKILL.md`
format works in all of them):

| Tool | Skills folder |
| --- | --- |
| Claude Code | `~/.claude/skills/sql-guard` |
| Codex | `~/.codex/skills/sql-guard` |
| Gemini CLI | `~/.gemini/skills/sql-guard` |
| ChatGPT / Gemini chat | paste `SKILL.md` into a Custom GPT's or Gem's instructions, or attach it and say "follow this skill" |

`SKILL.md` at the repo root is the skill; `scripts/` holds its tool.

## Use the script directly

No Claude needed — the script is plain Python 3.9+, zero dependencies.

```bash
python scripts/sql_guard.py query.sql
python scripts/sql_guard.py query.sql --format json
```

It prints one line per finding (`SG002 [error] line 4: ...`) and a
summary. Exit codes: `0` clean, `2` findings, `1` usage error.

## The five query questions

The linter catches what is missing. These catch what is wrong —
answer each in one line before running the query:

1. Which rows does this touch, and how many?
2. What happens if it runs twice?
3. Is there a WHERE, and is it the right one?
4. What is the rollback?
5. Did you test it on a copy first?

If any answer is "I don't know", the query is not ready.

## Development

Tests need pytest (`pip install pytest`); `python -m unittest` finds
0 tests because the suite is plain test functions, not unittest.TestCase classes.

```bash
python -m pytest          # 26 tests
```

## License

MIT
