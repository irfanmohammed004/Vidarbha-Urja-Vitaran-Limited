import os
import sys
from datetime import datetime
import duckdb
import pandas as pd


def load_month(path, db_path="pipeline.duckdb"):
    file_name = os.path.basename(path)

    df = pd.read_csv(path, dtype=str)
    rows_read = len(df)

    reason = pd.Series("", index=df.index)

    missing_id = df["DOCKET_NO"].isna() | (df["DOCKET_NO"].str.strip() == "")
    reason[missing_id & (reason == "")] = "missing DOCKET_NO"

    logged = pd.to_datetime(df["LOGGED_AT"], format="mixed", dayfirst=True, errors="coerce")
    reason[logged.isna() & (reason == "")] = "missing or unreadable LOGGED_AT"

    dup = df["DOCKET_NO"].duplicated(keep="first")
    reason[dup & (reason == "")] = "duplicate DOCKET_NO"

    good = df[reason == ""].copy()
    bad = df[reason != ""].copy()
    bad["REJECT_REASON"] = reason[reason != ""]
    good["SOURCE_FILE"] = file_name
    bad["SOURCE_FILE"] = file_name

    con = duckdb.connect(db_path)
    con.register("good_df", good)
    con.register("bad_df", bad)

    con.execute("CREATE TABLE IF NOT EXISTS monthly_data AS SELECT * FROM good_df WHERE 1=0")
    con.execute("CREATE TABLE IF NOT EXISTS rejected_rows AS SELECT * FROM bad_df WHERE 1=0")
    con.execute("""
        CREATE TABLE IF NOT EXISTS run_log (
            file_name VARCHAR,
            run_at TIMESTAMP,
            rows_read INTEGER,
            rows_loaded INTEGER,
            rows_set_aside INTEGER
        )
    """)

    # Clear any earlier load of this same file, so a reload replaces it
    con.execute("DELETE FROM monthly_data WHERE SOURCE_FILE = ?", [file_name])
    con.execute("DELETE FROM rejected_rows WHERE SOURCE_FILE = ?", [file_name])
    con.execute("DELETE FROM run_log WHERE file_name = ?", [file_name])

    con.execute("INSERT INTO monthly_data SELECT * FROM good_df")
    con.execute("INSERT INTO rejected_rows SELECT * FROM bad_df")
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