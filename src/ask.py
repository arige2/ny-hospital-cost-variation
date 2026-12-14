"""Ask a plain-English question about NY hospital costs.
A local LLM (Ollama) writes SQL; Snowflake runs it as a read-only user."""
import os
import re
import sys

import requests
import snowflake.connector
from dotenv import load_dotenv

load_dotenv()
OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:3b")
MAX_ROWS = 50

SCHEMA = """Snowflake database NY_HEALTH, schema MARTS. 2023 New York State inpatient hospital stays.
MARTS.FCT_DISCHARGE (one row per stay): discharge_id, hospital_key, drg_code, severity_code (number 1-4),
  payer_key, patient_group_key, type_of_admission, patient_disposition, came_through_er (boolean),
  length_of_stay_days, is_length_of_stay_capped (boolean), total_charges_usd, total_costs_usd
MARTS.DIM_HOSPITAL: hospital_key, facility_id, facility_name, hospital_county, hospital_service_area
MARTS.DIM_DIAGNOSIS: drg_code, drg_description, mdc_code, mdc_description, medical_or_surgical
MARTS.DIM_SEVERITY: severity_code, severity_label ('Minor','Moderate','Major','Extreme')
MARTS.DIM_PAYER: payer_key, primary_payer
MARTS.DIM_PATIENT_GROUP: patient_group_key, age_group, gender, race, ethnicity
MARTS.MART_HOSPITAL_COST_INDEX (one row per hospital with 500+ stays): facility_id, facility_name, hospital_county,
  hospital_service_area, stays, actual_cost_usd, expected_cost_usd,
  cost_index (1.00 = typical NY cost for the same diagnosis and severity mix)
MARTS.MART_DRG_COST_SPREAD (one row per diagnosis + severity with 100+ stays): drg_code, drg_description,
  severity_code, stays, hospitals, cost_p10, cost_median, cost_p90, spread_ratio_p90_p10"""

RULES = """Rules:
- Reply with ONE Snowflake SQL SELECT statement only. No explanation, no markdown.
- Use only the tables and columns above, always written as MARTS.<table>.
- Columns ending in _key are scrambled codes. Never compare them to words: join the dimension and filter its label column.
- County names are stored without the word County, e.g. hospital_county = 'Kings'.
- For severity, filter FCT_DISCHARGE.severity_code with a number 1-4.
- "Cost" means total_costs_usd. "Charges" means total_charges_usd.
- For questions about hospital cost index, use MARTS.MART_HOSPITAL_COST_INDEX directly.
- Round money to 0 decimals and percentages or ratios to 2 decimals."""

EXAMPLES = """Examples:
Question: Which 5 hospitals in Bronx county have the lowest cost index?
SQL: SELECT facility_name, hospital_county, stays, cost_index FROM MARTS.MART_HOSPITAL_COST_INDEX WHERE hospital_county = 'Bronx' ORDER BY cost_index ASC LIMIT 5

Question: What share of stays were paid by Medicare?
SQL: SELECT ROUND(100 * COUNT_IF(p.primary_payer = 'Medicare') / COUNT(*), 2) AS medicare_share_pct FROM MARTS.FCT_DISCHARGE f JOIN MARTS.DIM_PAYER p ON f.payer_key = p.payer_key

Question: Which 5 diagnoses have the highest median cost at severity 3?
SQL: SELECT d.drg_description, ROUND(MEDIAN(f.total_costs_usd), 0) AS median_cost_usd, COUNT(*) AS stays FROM MARTS.FCT_DISCHARGE f JOIN MARTS.DIM_DIAGNOSIS d ON f.drg_code = d.drg_code WHERE f.severity_code = 3 GROUP BY d.drg_description HAVING COUNT(*) >= 100 ORDER BY median_cost_usd DESC LIMIT 5

Question: What is the average length of stay for emergency admissions by age group?
SQL: SELECT g.age_group, ROUND(AVG(f.length_of_stay_days), 2) AS avg_stay_days, COUNT(*) AS stays FROM MARTS.FCT_DISCHARGE f JOIN MARTS.DIM_PATIENT_GROUP g ON f.patient_group_key = g.patient_group_key WHERE f.type_of_admission = 'Emergency' GROUP BY g.age_group ORDER BY g.age_group"""

BLOCKED = re.compile(
    r"\b(insert|update|delete|merge|drop|alter|create|truncate|grant|revoke|call|copy|put|use)\b", re.I
)


def connect_reader():
    """Log in to Snowflake as the read-only robot."""
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_READER_USER"],
        private_key_file=os.environ["SNOWFLAKE_READER_KEY_PATH"],
        role=os.environ["SNOWFLAKE_READER_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema="MARTS",
    )


def known_values(cur) -> str:
    """Read real category values from Snowflake so the model doesn't guess spellings."""
    lines = []
    for table, column in [("DIM_PAYER", "primary_payer"), ("DIM_PATIENT_GROUP", "age_group"),
                          ("DIM_HOSPITAL", "hospital_service_area"), ("DIM_HOSPITAL", "hospital_county")]:
        cur.execute(f"select distinct {column} from MARTS.{table} where {column} is not null order by 1")
        values = ", ".join(f"'{row[0]}'" for row in cur.fetchall())
        lines.append(f"{table}.{column} values: {values}")
    return "\n".join(lines)


def build_prompt(question: str, values: str) -> str:
    """Put the menu, real values, rules and examples together with the question."""
    return f"{SCHEMA}\n{values}\n\n{RULES}\n\n{EXAMPLES}\n\nQuestion: {question}\nSQL:"


def ask_model(prompt: str) -> str:
    """Send the prompt to the local model and return its SQL, without markdown fences."""
    resp = requests.post(
        OLLAMA_URL,
        json={"model": MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0}},
        timeout=180,
    )
    resp.raise_for_status()
    text = resp.json()["response"].strip()
    text = re.sub(r"^```(?:sql)?\s*|\s*```$", "", text, flags=re.I).strip()
    return text


def check_sql(sql: str) -> str:
    """Guardrail: allow one read-only SELECT and cap the rows."""
    sql = sql.strip().rstrip(";").strip()
    if not re.match(r"^(select|with)\b", sql, re.I):
        raise ValueError("Only SELECT queries are allowed.")
    if ";" in sql:
        raise ValueError("Only one statement is allowed.")
    if BLOCKED.search(sql):
        raise ValueError("The query contains a blocked keyword.")
    if not re.search(r"\blimit\s+\d+\s*$", sql, re.I):
        sql = f"{sql}\nLIMIT {MAX_ROWS}"
    return sql


def run_question(question: str):
    """Return (sql, dataframe) for a question. Used by the CLI and by the golden tests."""
    with connect_reader() as conn, conn.cursor() as cur:
        prompt = build_prompt(question, known_values(cur))
        sql = check_sql(ask_model(prompt))
        try:
            cur.execute(sql)
        except snowflake.connector.errors.ProgrammingError as err:
            fix = f"{prompt} {sql}\n\nSnowflake error: {err.msg}\nReturn a corrected SQL statement only.\nSQL:"
            sql = check_sql(ask_model(fix))
            cur.execute(sql)
        return sql, cur.fetch_pandas_all()


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or input("Your question: ")
    sql, df = run_question(q)
    print(f"\n-- SQL --\n{sql}\n")
    print(df.to_string(index=False))
