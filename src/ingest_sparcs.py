"""Download NY SPARCS 2023 hospital discharges page by page into Parquet (bronze layer)."""
import argparse
import time
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import requests

DATASET_ID = "46xm-urtu"
API_URL = f"https://health.data.ny.gov/resource/{DATASET_ID}.json"
META_URL = f"https://health.data.ny.gov/api/views/{DATASET_ID}.json"
PAGE_SIZE = 50_000
OUT_DIR = Path("data/bronze/sparcs_2023")


def get_columns() -> list[str]:
    """Ask the portal for the official column list, so every page has the same columns."""
    meta = requests.get(META_URL, timeout=60).json()
    return [c["fieldName"] for c in meta["columns"] if not c["fieldName"].startswith(":")]


def fetch_page(offset: int) -> list[dict]:
    """Download one page of rows, retrying up to 5 times if the server hiccups."""
    params = {"$limit": PAGE_SIZE, "$offset": offset, "$order": ":id"}
    for attempt in range(1, 6):
        try:
            resp = requests.get(API_URL, params=params, timeout=180)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as err:
            wait = attempt * 10
            print(f"  attempt {attempt} failed ({err}); retrying in {wait}s")
            time.sleep(wait)
    raise RuntimeError(f"Gave up on offset {offset} after 5 attempts")


def main(max_pages: int | None) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    columns = get_columns()
    print(f"{len(columns)} columns: {columns}")
    page, total = 0, 0
    while max_pages is None or page < max_pages:
        out_file = OUT_DIR / f"part-{page:04d}.parquet"
        if out_file.exists():
            n = pq.ParquetFile(out_file).metadata.num_rows
            print(f"page {page}: already saved ({n:,} rows), skipping")
            total += n
            if n < PAGE_SIZE:
                break
            page += 1
            continue
        rows = fetch_page(page * PAGE_SIZE)
        if not rows:
            break
        df = pd.DataFrame(rows).reindex(columns=columns).astype("string")
        df["_ingested_at"] = pd.Timestamp.now(tz="UTC").isoformat()
        tmp_file = out_file.with_suffix(".tmp")
        df.to_parquet(tmp_file, index=False)
        tmp_file.rename(out_file)
        total += len(df)
        print(f"page {page}: saved {len(df):,} rows (total {total:,})")
        if len(rows) < PAGE_SIZE:
            break
        page += 1
    print(f"Done: {total:,} rows in {OUT_DIR}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-pages", type=int, default=None, help="stop early (for testing)")
    main(parser.parse_args().max_pages)
