import os
import sys
from datetime import datetime
import duckdb
import pandas as pd


def load_month(path, db_path="pipeline.duckdb"):
    file_name = os.path.basename(path)

    df = pd.read_csv(path, dtype=str)
    rows_read = len(df)

    # One reason per bad row (blank = good row)
    reason = pd.Series("", index=df.index)

    missing_id = df["DOCKET_NO"].isna() | (df["DOCKET_NO"].str.strip() == "")
    reason[missing_id & (reason == "")] = "missing DOCKET_NO"

    logged = pd.to_datetime(df["LOGGED_AT"], format="mixed", dayfirst=True, errors="coerce")
    reason[logged.isna() & (reason == "")] = "missing or unreadable LOGGED_AT"

    dup_in_file = df["DOCKET_NO"].duplicated(keep="first")
    reason[dup_in_file & (reason == "")] = "duplicate DOCKET_NO"

    con = duckdb.connect(db_path)

    # Create tables (only the first time) with the right columns
    base = df.assign(SOURCE_FILE=file_name)
    con.register("base_df", base)
    con.register("base_bad_df", base.assign(REJECT_REASON=""))
    con.execute("CREATE TABLE IF NOT EXISTS monthly_data AS SELECT * FROM base_df WHERE 1=0")
    con.execute("CREATE TABLE IF NOT EXISTS rejected_rows AS SELECT * FROM base_bad_df WHERE 1=0")
    con.execute("""
        CREATE TABLE IF NOT EXISTS run_log (
            file_name VARCHAR,
            run_at TIMESTAMP,
            rows_read INTEGER,
            rows_loaded INTEGER,
            rows_set_aside INTEGER
        )
    """)

    # Reloading the same file replaces its earlier load
    con.execute("DELETE FROM monthly_data WHERE SOURCE_FILE = ?", [file_name])
    con.execute("DELETE FROM rejected_rows WHERE SOURCE_FILE = ?", [file_name])
    con.execute("DELETE FROM run_log WHERE file_name = ?", [file_name])

    # A DOCKET_NO already loaded from ANOTHER file is a duplicate too
    existing = {r[0] for r in con.execute("SELECT DOCKET_NO FROM monthly_data").fetchall()}
    seen_elsewhere = df["DOCKET_NO"].isin(existing)
    reason[seen_elsewhere & (reason == "")] = "duplicate DOCKET_NO (already loaded from another file)"

    good = df[reason == ""].copy()
    bad = df[reason != ""].copy()
    bad["REJECT_REASON"] = reason[reason != ""]
    good["SOURCE_FILE"] = file_name
    bad["SOURCE_FILE"] = file_name

    con.register("good_df", good)
    con.register("bad_df", bad)
    con.execute("INSERT INTO monthly_data BY NAME SELECT * FROM good_df")
    con.execute("INSERT INTO rejected_rows BY NAME SELECT * FROM bad_df")
    con.execute(
        "INSERT INTO run_log VALUES (?, ?, ?, ?, ?)",
        [file_name, datetime.now(), rows_read, len(good), len(bad)],
    )
    con.close()

    assert rows_read == len(good) + len(bad), "Rows went missing!"
    return {"read": rows_read, "loaded": len(good), "set_aside": len(bad)}


if __name__ == "__main__":
    result = load_month(sys.argv[1])
    print(f"Read {result['read']}, loaded {result['loaded']}, set aside {result['set_aside']}")