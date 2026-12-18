import os
import sys
from datetime import datetime
import duckdb
import pandas as pd

path = sys.argv[1]

# Read everything as text so nothing gets changed (phone numbers, IDs)
df = pd.read_csv(path, dtype=str)
rows_read = len(df)

# Work out ONE reason per bad row (blank = good row)
reason = pd.Series("", index=df.index)

missing_id = df["DOCKET_NO"].isna() | (df["DOCKET_NO"].str.strip() == "")
reason[missing_id & (reason == "")] = "missing DOCKET_NO"

logged = pd.to_datetime(df["LOGGED_AT"], format="mixed", dayfirst=True, errors="coerce")
bad_date = logged.isna()
reason[bad_date & (reason == "")] = "missing or unreadable LOGGED_AT"

dup = df["DOCKET_NO"].duplicated(keep="first")
reason[dup & (reason == "")] = "duplicate DOCKET_NO"

# Split into good and bad
good = df[reason == ""]
bad = df[reason != ""].copy()
bad["REJECT_REASON"] = reason[reason != ""]

# Load into DuckDB
con = duckdb.connect("pipeline.duckdb")

con.execute("CREATE TABLE IF NOT EXISTS monthly_data AS SELECT * FROM good WHERE 1=0")
con.execute("CREATE TABLE IF NOT EXISTS rejected_rows AS SELECT * FROM bad WHERE 1=0")
con.execute("""
    CREATE TABLE IF NOT EXISTS run_log (
        file_name VARCHAR,
        run_at TIMESTAMP,
        rows_read INTEGER,
        rows_loaded INTEGER,
        rows_set_aside INTEGER
    )
""")

con.execute("INSERT INTO monthly_data SELECT * FROM good")
con.execute("INSERT INTO rejected_rows SELECT * FROM bad")
con.execute(
    "INSERT INTO run_log VALUES (?, ?, ?, ?, ?)",
    [os.path.basename(path), datetime.now(), rows_read, len(good), len(bad)],
)

print("Set aside by reason:")
print(bad["REJECT_REASON"].value_counts().to_string() if len(bad) else "none")
assert rows_read == len(good) + len(bad), "Rows went missing!"
print(f"Read {rows_read}, loaded {len(good)}, set aside {len(bad)}")