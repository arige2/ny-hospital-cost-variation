"""Export the finished MARTS tables from Snowflake to Excel (local) and CSV (published in docs/data for Power BI web)."""
from pathlib import Path

import pandas as pd

from ask import connect_reader

XLSX_FILE = Path("data/exports/ny_hospital_marts.xlsx")
CSV_DIR = Path("docs/data")
TABLES = ["MART_HOSPITAL_COST_INDEX", "MART_DRG_COST_SPREAD", "MART_COUNTY_PAYER_SUMMARY"]


def main() -> None:
    XLSX_FILE.parent.mkdir(parents=True, exist_ok=True)
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    with connect_reader() as conn, conn.cursor() as cur, pd.ExcelWriter(XLSX_FILE) as writer:
        for table in TABLES:
            cur.execute(f"select * from MARTS.{table}")
            df = cur.fetch_pandas_all()
            df.columns = [c.lower() for c in df.columns]
            df = df.sort_values(list(df.columns)).reset_index(drop=True)
            name = table.removeprefix("MART_").lower()
            df.to_excel(writer, sheet_name=name, index=False)
            df.to_csv(CSV_DIR / f"{name}.csv", index=False)
            print(f"{table}: {len(df):,} rows -> {CSV_DIR / (name + '.csv')}")


if __name__ == "__main__":
    main()
