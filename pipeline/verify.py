import sys
import duckdb


def summary(db):
    con = duckdb.connect(db, read_only=True)
    one = lambda q: con.execute(q).fetchone()[0]
    s = {
        "files in run_log": one("SELECT COUNT(DISTINCT file_name) FROM run_log"),
        "files logged more than once": one(
            "SELECT COUNT(*) FROM (SELECT file_name FROM run_log GROUP BY file_name HAVING COUNT(*) > 1)"
        ),
        "rows read (total)": one("SELECT SUM(rows_read) FROM run_log"),
        "rows in monthly_data": one("SELECT COUNT(*) FROM monthly_data"),
        "rows in rejected_rows": one("SELECT COUNT(*) FROM rejected_rows"),
        "duplicate DOCKET_NO in monthly_data": one(
            "SELECT COUNT(*) FROM (SELECT DOCKET_NO FROM monthly_data GROUP BY DOCKET_NO HAVING COUNT(*) > 1)"
        ),
    }
    print(f"\n== {db} ==")
    for k, v in s.items():
        print(f"{k}: {v}")
    print("read = loaded + set aside:", s["rows read (total)"] == s["rows in monthly_data"] + s["rows in rejected_rows"])
    print(con.execute("SELECT SOURCE_FILE, COUNT(*) AS rows FROM monthly_data GROUP BY 1 ORDER BY 1").df().to_string())
    con.close()
    return s


results = [summary(db) for db in sys.argv[1:]]

if len(results) == 2:
    same = (
        results[0]["rows in monthly_data"] == results[1]["rows in monthly_data"]
        and results[0]["rows in rejected_rows"] == results[1]["rows in rejected_rows"]
    )
    print("\nForward and reverse give the same final row counts:", same)