import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
from load_month import load_month

# Tiny sample file: 2 good rows, 1 repeated DOCKET_NO, 1 unreadable date
SAMPLE = """DOCKET_NO,LOGGED_AT,CLOSED_AT,NATURE,SUBDIVISION,STATUS,MODE,CONSUMER_NAME,CONTACT,FEEDER,CONS_CAT
VU1,18-11-2025 17:41,20-11-2025 01:51,LINE SNAPPED,A,CLOSED,PHONE,Ramesh P.,9164789407,,COM
VU2,03/11/25 08:15 AM,03/11/25 12:48 PM,NO SUPPLY,A,CLOSED,PHONE,Lata S.,9493667696,F-HIN-04,RES
VU2,03/11/25 08:15 AM,03/11/25 12:48 PM,NO SUPPLY,A,CLOSED,PHONE,Lata S.,9493667696,F-HIN-04,RES
VU3,not a date,,METER,A,OPEN,PHONE,Meena D.,9573974894,,COM
"""


def table_counts(db_path):
    con = duckdb.connect(str(db_path))
    counts = {
        t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        for t in ("monthly_data", "rejected_rows", "run_log")
    }
    con.close()
    return counts


def test_loading_same_month_twice_keeps_row_counts(tmp_path):
    csv_file = tmp_path / "sample_2025_11.csv"
    csv_file.write_text(SAMPLE)
    db_file = tmp_path / "test.duckdb"

    load_month(str(csv_file), str(db_file))
    first = table_counts(db_file)
    print("After first load: ", first)

    load_month(str(csv_file), str(db_file))
    second = table_counts(db_file)
    print("After second load:", second)

    assert first == second
    assert first == {"monthly_data": 2, "rejected_rows": 2, "run_log": 1}