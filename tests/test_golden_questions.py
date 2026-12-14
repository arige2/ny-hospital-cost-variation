import os
from pathlib import Path

import pytest

from ask import connect_reader, run_question

pytestmark = pytest.mark.skipif(
    not Path(os.getenv("SNOWFLAKE_READER_KEY_PATH", "")).is_file(),
    reason="needs the Snowflake reader key and a local Ollama model",
)

CASES = [
    ("Which 5 hospitals in Kings County have the highest cost index?",
     "SELECT facility_name FROM MARTS.MART_HOSPITAL_COST_INDEX WHERE hospital_county = 'Kings' "
     "ORDER BY cost_index DESC LIMIT 5", "set"),
    ("What percentage of stays were paid by Medicaid?",
     "SELECT 100 * COUNT_IF(p.primary_payer = 'Medicaid') / COUNT(*) FROM MARTS.FCT_DISCHARGE f "
     "JOIN MARTS.DIM_PAYER p ON f.payer_key = p.payer_key", "number"),
    ("Which 5 diagnoses have the highest median cost at severity 4?",
     "SELECT d.drg_description FROM MARTS.FCT_DISCHARGE f JOIN MARTS.DIM_DIAGNOSIS d ON f.drg_code = d.drg_code "
     "WHERE f.severity_code = 4 GROUP BY d.drg_description HAVING COUNT(*) >= 100 "
     "ORDER BY MEDIAN(f.total_costs_usd) DESC LIMIT 5", "set"),
    ("How many hospital stays are in the data?",
     "SELECT COUNT(*) FROM MARTS.FCT_DISCHARGE", "number"),
    ("What is the average length of stay in days across all stays?",
     "SELECT AVG(length_of_stay_days) FROM MARTS.FCT_DISCHARGE", "number"),
    ("Which hospital had the most stays?",
     "SELECT h.facility_name FROM MARTS.FCT_DISCHARGE f JOIN MARTS.DIM_HOSPITAL h ON f.hospital_key = h.hospital_key "
     "GROUP BY h.facility_name ORDER BY COUNT(*) DESC LIMIT 1", "set"),
    ("What percentage of stays came through the emergency room?",
     "SELECT 100 * COUNT_IF(came_through_er) / COUNT(*) FROM MARTS.FCT_DISCHARGE", "number"),
    ("Which 3 counties have the highest total hospital cost?",
     "SELECT h.hospital_county FROM MARTS.FCT_DISCHARGE f JOIN MARTS.DIM_HOSPITAL h ON f.hospital_key = h.hospital_key "
     "GROUP BY h.hospital_county ORDER BY SUM(f.total_costs_usd) DESC LIMIT 3", "set"),
]


def answer_key(sql):
    with connect_reader() as conn, conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetch_pandas_all()


@pytest.mark.parametrize("question,truth_sql,mode", CASES, ids=[c[0][:45] for c in CASES])
def test_golden_question(question, truth_sql, mode):
    model_sql, got = run_question(question)
    expected = answer_key(truth_sql)
    assert not got.empty, f"Model returned no rows. SQL was:\n{model_sql}"
    if mode == "set":
        wanted = set(expected.iloc[:, 0])
        assert any(set(got[col]) == wanted for col in got.columns), f"Wrong items. SQL was:\n{model_sql}"
    else:
        wanted = float(expected.iloc[0, 0])
        values = [float(v) for v in got.iloc[0] if isinstance(v, (int, float)) or str(v).replace(".", "", 1).isdigit()]
        assert any(v == pytest.approx(wanted, abs=0.1) for v in values), f"Wrong number. SQL was:\n{model_sql}"
