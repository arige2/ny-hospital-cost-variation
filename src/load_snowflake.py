"""Load bronze Parquet files into Snowflake RAW.SPARCS_DISCHARGES_2023 with a stage + COPY INTO."""
import os
from pathlib import Path

import pyarrow.parquet as pq
import snowflake.connector
from dotenv import load_dotenv

BRONZE_DIR = Path("data/bronze/sparcs_2023")
TABLE = "RAW.SPARCS_DISCHARGES_2023"
STAGE = "RAW.SPARCS_STAGE"


def connect():
    """Open a Snowflake connection as the robot user, using the private key file."""
    load_dotenv()
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        role=os.environ["SNOWFLAKE_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
    )


def main() -> None:
    files = sorted(BRONZE_DIR.glob("part-*.parquet"))
    if not files:
        raise SystemExit(f"No Parquet files in {BRONZE_DIR}. Run src/ingest_sparcs.py first.")
    columns = pq.read_schema(files[0]).names
    column_sql = ",\n  ".join(f"{name} VARCHAR" for name in columns)
    pattern = (BRONZE_DIR.resolve() / "part-*.parquet").as_posix()

    with connect() as conn, conn.cursor() as cur:
        cur.execute("CREATE SCHEMA IF NOT EXISTS RAW")
        cur.execute(f"CREATE TABLE IF NOT EXISTS {TABLE} (\n  {column_sql},\n  _source_file VARCHAR\n)")
        cur.execute(f"CREATE STAGE IF NOT EXISTS {STAGE} FILE_FORMAT = (TYPE = PARQUET)")

        cur.execute(f"PUT 'file://{pattern}' @{STAGE} AUTO_COMPRESS = FALSE OVERWRITE = FALSE PARALLEL = 4")
        print(f"PUT checked {len(cur.fetchall())} files")

        cur.execute(f"""
            COPY INTO {TABLE}
            FROM @{STAGE}
            FILE_FORMAT = (TYPE = PARQUET)
            MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
            INCLUDE_METADATA = (_source_file = METADATA$FILENAME)
            PATTERN = '.*part-.*[.]parquet'
            ON_ERROR = ABORT_STATEMENT
        """)
        for row in cur.fetchall():
            print("COPY:", row[:4])

        cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT _source_file) FROM {TABLE}")
        rows, file_count = cur.fetchone()
        print(f"{TABLE}: {rows:,} rows from {file_count} files")


if __name__ == "__main__":
    main()
