import pytest

from ask import check_sql


def test_allows_simple_select_and_adds_limit():
    assert check_sql("SELECT 1").endswith("LIMIT 50")


def test_keeps_existing_limit():
    assert check_sql("SELECT 1 LIMIT 5") == "SELECT 1 LIMIT 5"


def test_strips_trailing_semicolon():
    assert ";" not in check_sql("SELECT 1;")


@pytest.mark.parametrize("bad_sql", [
    "DELETE FROM MARTS.FCT_DISCHARGE",
    "DROP TABLE MARTS.DIM_HOSPITAL",
    "SELECT 1; DROP TABLE MARTS.DIM_HOSPITAL",
    "WITH x AS (SELECT 1) UPDATE MARTS.DIM_PAYER SET primary_payer = 'x'",
    "GRANT ROLE SYSADMIN TO USER P4_AI_READER",
])
def test_blocks_dangerous_sql(bad_sql):
    with pytest.raises(ValueError):
        check_sql(bad_sql)
