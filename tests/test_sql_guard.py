"""Tests for sql-guard: every rule, strings/comments, splitting, CLI."""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from sql_guard import check_sql, clean_sql, split_statements  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def ids(findings):
    return sorted(f["id"] for f in findings)


def test_select_star_flagged():
    assert "SG001" in ids(check_sql("SELECT * FROM users;"))


def test_select_star_in_string_not_flagged():
    findings = check_sql("SELECT '*' FROM users WHERE id = 1;")
    assert "SG001" not in ids(findings)


def test_select_with_where_clean():
    assert check_sql("SELECT id FROM users WHERE active = 1;") == []


def test_select_with_limit_clean():
    assert check_sql("SELECT id FROM users LIMIT 10;") == []


def test_select_without_where_or_limit_flagged():
    findings = check_sql("SELECT id FROM users;")
    assert ids(findings) == ["SG004"]


def test_select_star_also_gets_sg004():
    findings = check_sql("SELECT * FROM users;")
    assert ids(findings) == ["SG001", "SG004"]


def test_delete_without_where_is_error():
    findings = check_sql("DELETE FROM users;")
    assert ids(findings) == ["SG002"]
    assert findings[0]["severity"] == "error"


def test_delete_with_where_clean():
    assert check_sql("DELETE FROM users WHERE id = 1;") == []


def test_update_without_where_is_error():
    findings = check_sql("UPDATE users SET active = 0;")
    assert ids(findings) == ["SG003"]
    assert findings[0]["severity"] == "error"


def test_update_with_where_clean():
    assert check_sql("UPDATE users SET active = 0 WHERE id = 2;") == []


def test_drop_table_without_if_exists():
    findings = check_sql("DROP TABLE users;")
    assert ids(findings) == ["SG005"]
    assert findings[0]["severity"] == "error"


def test_drop_table_if_exists_clean():
    assert check_sql("DROP TABLE IF EXISTS users;") == []


def test_drop_database_without_if_exists():
    assert "SG005" in ids(check_sql("DROP DATABASE mydb;"))


def test_insert_without_column_list():
    findings = check_sql("INSERT INTO users VALUES (1, 'a');")
    assert ids(findings) == ["SG006"]


def test_insert_with_column_list_clean():
    assert check_sql("INSERT INTO users (id, name) VALUES (1, 'a');") == []


def test_insert_select_without_column_list():
    assert "SG006" in ids(check_sql("INSERT INTO users SELECT * FROM tmp;"))


def test_semicolon_inside_string_does_not_split():
    statements = split_statements("INSERT INTO t (a) VALUES ('x;y');\nSELECT id FROM t LIMIT 1;")
    assert len(statements) == 2
    assert check_sql("INSERT INTO t (a) VALUES ('x;y');\nSELECT id FROM t LIMIT 1;") == []


def test_keywords_in_line_comment_not_flagged():
    assert check_sql("-- DELETE FROM users;\nSELECT id FROM users WHERE id = 1;") == []


def test_keywords_in_block_comment_not_flagged():
    assert check_sql("/* SELECT * FROM t */\nSELECT id FROM t LIMIT 1;") == []


def test_line_numbers_follow_statement_start(tmp_path):
    sql = "SELECT id FROM users WHERE id = 1;\n\n\nDELETE FROM users;\n"
    findings = check_sql(sql)
    assert len(findings) == 1
    assert findings[0]["id"] == "SG002"
    assert findings[0]["line"] == 4


def test_keywords_case_insensitive():
    assert "SG002" in ids(check_sql("delete from users;"))
    assert "SG001" in ids(check_sql("select * from users limit 1;"))


def test_clean_sql_keeps_newlines():
    cleaned = clean_sql("SELECT 1; -- comment\nSELECT 2;")
    assert cleaned.count("\n") == 1


def test_cli_clean_exits_zero(tmp_path):
    sql = tmp_path / "q.sql"
    sql.write_text("SELECT id FROM users WHERE id = 1;")
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "sql_guard.py"), str(sql)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "SQL is clean." in result.stdout


def test_cli_findings_exit_two(tmp_path):
    sql = tmp_path / "q.sql"
    sql.write_text("DELETE FROM users;")
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "sql_guard.py"), str(sql)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "SG002" in result.stdout


def test_cli_json_output(tmp_path):
    sql = tmp_path / "q.sql"
    sql.write_text("DROP TABLE users;")
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "sql_guard.py"), str(sql), "--format", "json"],
        capture_output=True,
        text=True,
    )
    data = json.loads(result.stdout)
    assert [f["id"] for f in data] == ["SG005"]


def test_cli_missing_file_exits_one(tmp_path):
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "sql_guard.py"), str(tmp_path / "nope.sql")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
