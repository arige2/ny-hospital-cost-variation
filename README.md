# NY Hospital Cost Variation (SPARCS 2023)

![CI](https://github.com/arige2/ny-hospital-cost-variation/actions/workflows/ci.yml/badge.svg)

**Question for the NY State Department of Health:** for the same diagnosis and the same severity, which New York hospitals spend much more (or much less) than the statewide average, and where is the cost spread widest?

An end-to-end data engineering project on **2,125,754 inpatient discharges** from New York's public SPARCS 2023 dataset:
REST API ➜ Parquet ➜ **Snowflake** ➜ **dbt** star schema ➜ **Power BI** report, orchestrated by **Airflow**, tested in **GitHub Actions**, with a local **AI text-to-SQL** assistant.

![Power BI report](docs/images/powerbi_report.png)

## Architecture

```
health.data.ny.gov (Socrata API, 46xm-urtu)
        │  src/ingest_sparcs.py   paged 50k rows, retries, resumable
        ▼
data/bronze/*.parquet  (43 files, all columns kept as text)
        │  src/load_snowflake.py  PUT to internal stage + COPY INTO (idempotent)
        ▼
Snowflake  NY_HEALTH.RAW.SPARCS_DISCHARGES_2023
        │  dbt (staging view ➜ star schema ➜ marts, 10 models, PASS=35)
        ▼
NY_HEALTH.MARTS  fct_discharge + 5 dims + 3 marts
        │  src/export_marts.py    read-only user ➜ CSV
        ▼
docs/data/*.csv ➜ Power BI (web) report
        ▲
Airflow DAG: ingest_sparcs ➜ load_snowflake ➜ dbt_build ➜ export_marts (weekly)
AI: src/ask.py  question ➜ local LLM (Ollama) ➜ guarded SQL ➜ read-only Snowflake user
```

![Airflow DAG](docs/images/airflow_dag.png)

## Data model (dbt)

| Layer | Models |
|---|---|
| Staging | `stg_sparcs__discharges`: types, money text ➜ numbers, `120+` stays flagged, null payer ➜ `Unknown` |
| Star schema | `fct_discharge` (1 row per stay) + `dim_hospital`, `dim_diagnosis`, `dim_severity`, `dim_payer`, `dim_patient_group` (md5 surrogate keys) |
| Marts | `mart_hospital_cost_index`, `mart_drg_cost_spread`, `mart_county_payer_summary` |

**Cost index** = a hospital's actual costs ÷ the costs it *would* have had if every stay cost the statewide average for its diagnosis (APR-DRG) and severity. 1.0 = average; 2.0 = twice as costly for the same case mix. Hospitals need at least 500 stays to be ranked.

Tests: unique / not_null keys, relationships from the fact to every dimension, accepted values, and a custom test that the fact table has exactly as many rows as the raw table. `dbt build`: **PASS=35, ERROR=0**.

## Findings (2023)

- **179 hospitals** ranked, covering 2,118,765 stays.
- Highest cost index: University Hospital of Brooklyn **2.32**, Kings County Hospital Center **2.26**, HealthAlliance Mary's Avenue (Ulster) **2.16**, Metropolitan **2.09**, BronxCare **2.09**.
- Lowest: Nicholas H. Noyes (Livingston) **0.20**, Memorial Hospital of Allegany **0.28**, St. James (Steuben) **0.29**.
- By region: New York City **1.23** vs Capital/Adirondack **0.59**. Much of this gap is likely wages and building costs, not only efficiency.
- Widest spread for the same diagnosis and severity: neonate birth weight, severity 2, where the 90th-percentile stay costs **26.1×** the 10th (1,001 stays).
- Medicaid was the primary payer for **30.5%** of stays.

> **Caveat:** SPARCS costs are *estimated* from hospital cost reports (charges × cost-to-charge ratios). The index points to hospitals worth a closer look; it is not proof of waste. It is not adjusted for regional wages or teaching status.

## AI assistant (local, $0)

`src/ask.py` turns a plain-English question into Snowflake SQL with **Ollama qwen2.5-coder:3b** running on the laptop:
schema menu + real column values for grounding + rules + 4 worked examples ➜ SQL guard (SELECT only, blocks DDL/DML, adds LIMIT 50) ➜ runs as `P4_AI_READER`, a key-pair user that can only SELECT from MARTS ➜ one self-correction retry.

```
python src/ask.py "Which 5 hospitals in Kings County have the highest cost index?"
```
Tests: 8 guardrail unit tests + 8 "golden questions" compared against hand-written SQL (**16 passed** locally; the golden tests skip in CI because they need Snowflake and Ollama).

*Why not Snowflake Cortex?* `AI_COMPLETE` is not available on Snowflake trial accounts, so the model runs locally instead.

## Run it

```bash
python3.10 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # fill in Snowflake account + key paths
python src/ingest_sparcs.py     # ~2.1M rows ➜ data/bronze
python src/load_snowflake.py    # stage + COPY into RAW
set -a; source .env; set +a
cd dbt && dbt build --profiles-dir . && cd ..
PYTHONPATH=src python src/export_marts.py
```
Airflow (separate venv, Airflow 2.10.5): `AIRFLOW__CORE__DAGS_FOLDER=$PWD/dags airflow standalone`. One full run takes about 40 seconds once the data is downloaded.

## Engineering notes

- **Idempotent:** ingest skips pages already saved, COPY skips files already loaded, dbt rebuilds, and the export sorts rows so a rerun writes identical files.
- **Security:** key-pair service users (no passwords), secrets only in `.env` (gitignored), a separate read-only user for AI and exports, and a resource monitor capping warehouse credits.
- **CI** (GitHub Actions): guardrail tests, `dbt parse` with placeholder settings (no Snowflake login), and a DAG compile check.
- **Cost:** $0. Snowflake trial, Power BI trial, local LLM.
- **Next improvements:** a least-privilege pipeline role instead of SYSADMIN, wage-adjusted expected costs, Power BI reading Snowflake directly (needs Fabric capacity), and a dbt Snowflake integration job in CI.

## Data source

New York State Department of Health, *Hospital Inpatient Discharges (SPARCS De-Identified): 2023*, [health.data.ny.gov](https://health.data.ny.gov/d/46xm-urtu). Public, de-identified data.
