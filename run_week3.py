from pathlib import Path
import duckdb

DB_PATH = "civicpulse.duckdb"  # Update to match civicpulse phase 1.toml if different
SQL_ORDER = [
    "dim_category.sql",
    "dim_nature.sql",
    "dim_subdivision.sql",
    "dim_calendar.sql",
    "restoration_standards.sql",
    "fact_complaints.sql",
    "daily_complaints.sql",
]

con = duckdb.connect(DB_PATH)
sql_dir = Path("sql")
for name in SQL_ORDER:
    con.execute((sql_dir / name).read_text(encoding="utf-8"))
print("Week 3 SQL executed successfully.")
