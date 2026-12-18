import duckdb
con = duckdb.connect("pipeline.duckdb")
print(con.execute("SELECT * FROM run_log").df().to_string())
print(con.execute(
    "SELECT rows_read = rows_loaded + rows_set_aside AS adds_up FROM run_log"
).df().to_string())
print(con.execute("SELECT COUNT(*) AS in_monthly_data FROM monthly_data").df().to_string())
print(con.execute("SELECT COUNT(*) AS in_rejected_rows FROM rejected_rows").df().to_string())