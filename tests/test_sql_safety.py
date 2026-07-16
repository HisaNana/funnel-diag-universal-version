import pytest

from funnel_diag.safety import SqlSafetyError, extract_placeholders, validate_placeholders, validate_readonly_select


def test_accept_select_and_with_select():
    validate_readonly_select("SELECT COUNT(*) AS value FROM events WHERE dt BETWEEN :start_date AND :end_date")
    validate_readonly_select("WITH x AS (SELECT 1 AS value) SELECT value FROM x")


def test_reject_write_statements():
    for sql in [
        "DELETE FROM events",
        "UPDATE events SET x = 1",
        "DROP TABLE events",
        "SELECT 1 AS value; DELETE FROM events",
    ]:
        with pytest.raises(SqlSafetyError):
            validate_readonly_select(sql)


def test_placeholder_validation():
    sql = "SELECT COUNT(*) AS value FROM events WHERE dt BETWEEN :start_date AND :end_date AND channel = :channel"
    assert extract_placeholders(sql) == {"start_date", "end_date", "channel"}
    validate_placeholders(sql, {"start_date", "end_date", "channel"})
    with pytest.raises(SqlSafetyError, match="unknown placeholders"):
        validate_placeholders(sql, {"start_date", "end_date"})
