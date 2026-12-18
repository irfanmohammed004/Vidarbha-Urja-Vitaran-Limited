from pathlib import Path
import duckdb
import pandas as pd

PII_COLS = {"CONSUMER_NAME", "CONTACT", "consumer_name", "contact"}

REJECT_COLS = [
    "source_file",
    "source_row_number",
    "reason_code",
    "DOCKET_NO",
    "LOGGED_AT",
    "CLOSED_AT",
    "NATURE",
    "SUBDIVISION",
    "STATUS",
    "MODE",
    "FEEDER",
    "CONS_CAT",
]


def drop_pii(df: pd.DataFrame) -> pd.DataFrame:
    return df.drop(columns=[c for c in df.columns if c in PII_COLS], errors="ignore")


def validate_rows(df: pd.DataFrame, source_file: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    clean_df = drop_pii(df.copy())
    if "source_row_number" not in clean_df.columns:
        clean_df["source_row_number"] = range(1, len(clean_df) + 1)

    loaded_rows, reject_rows = [], []

    for _, row in clean_df.iterrows():
        docket = str(row.get("DOCKET_NO", "") or "").strip()
        logged_raw = str(row.get("LOGGED_AT", "") or "").strip()
        closed_raw = str(row.get("CLOSED_AT", "") or "").strip()
        status_raw = str(row.get("STATUS", "") or "").strip().upper()
        nature_raw = str(row.get("NATURE", "") or "").strip()

        reason = None
        if nature_raw.upper() == "TEST" or status_raw == "TEST":
            reason = "NON_DOCKET_TEST_ROW"
        elif not docket or not status_raw:
            reason = "MISSING_REQUIRED_FIELD"
        elif not logged_raw:
            reason = "INVALID_LOGGED_AT"
        else:
            logged_dt = pd.to_datetime(logged_raw, errors="coerce")
            if pd.isna(logged_dt):
                reason = "INVALID_LOGGED_AT"
            elif closed_raw:
                closed_dt = pd.to_datetime(closed_raw, errors="coerce")
                if pd.isna(closed_dt):
                    reason = "INVALID_CLOSED_AT"
                elif closed_dt < logged_dt:
                    reason = "CLOSED_BEFORE_OPENED"
            elif status_raw in {"CLOSED", "RESOLVED"}:
                reason = "CLOSED_WITHOUT_CLOSED_AT"

        if reason is not None:
            rec = {col: row.get(col, None) for col in REJECT_COLS}
            rec["source_file"] = source_file
            rec["reason_code"] = reason
            reject_rows.append(rec)
        else:
            rec = row.to_dict()
            rec["source_file"] = source_file
            loaded_rows.append(rec)

    loaded_df = pd.DataFrame(loaded_rows)
    rejects_df = pd.DataFrame(reject_rows, columns=REJECT_COLS)
    return loaded_df, rejects_df


def save_to_duckdb(db_path: Path, source_file: str, loaded: pd.DataFrame, rejects: pd.DataFrame) -> None:
    loaded_clean = drop_pii(loaded.copy())
    loaded_clean["source_file"] = source_file

    rejects_clean = drop_pii(rejects.copy())
    rejects_clean["source_file"] = source_file
    rejects_clean = rejects_clean.reindex(columns=REJECT_COLS)

    con = duckdb.connect(str(db_path))
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS loaded (
                source_file VARCHAR,
                source_row_number BIGINT,
                DOCKET_NO VARCHAR,
                LOGGED_AT VARCHAR,
                CLOSED_AT VARCHAR,
                NATURE VARCHAR,
                SUBDIVISION VARCHAR,
                STATUS VARCHAR,
                MODE VARCHAR,
                FEEDER VARCHAR,
                CONS_CAT VARCHAR
            );
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS rejects (
                source_file VARCHAR,
                source_row_number BIGINT,
                reason_code VARCHAR,
                DOCKET_NO VARCHAR,
                LOGGED_AT VARCHAR,
                CLOSED_AT VARCHAR,
                NATURE VARCHAR,
                SUBDIVISION VARCHAR,
                STATUS VARCHAR,
                MODE VARCHAR,
                FEEDER VARCHAR,
                CONS_CAT VARCHAR
            );
        """)
        con.execute("DELETE FROM loaded WHERE source_file = ?", [source_file])
        con.execute("DELETE FROM rejects WHERE source_file = ?", [source_file])

        con.register("loaded_tmp", loaded_clean)
        con.register("rejects_tmp", rejects_clean)
        con.execute("INSERT INTO loaded BY NAME SELECT * FROM loaded_tmp")
        con.execute("INSERT INTO rejects BY NAME SELECT * FROM rejects_tmp")
    finally:
        con.close()


def run_known_bad_row_test(db_path: Path) -> None:
    test_file = "test_known_bad_row.csv"
    sample = pd.DataFrame([{
        "DOCKET_NO": "TEST-BAD-001",
        "LOGGED_AT": "",
        "CLOSED_AT": "",
        "NATURE": "No Supply",
        "SUBDIVISION": "Nagpur-1",
        "STATUS": "OPEN",
        "MODE": "IVRS",
        "CONSUMER_NAME": "Should Not Be Stored",
        "CONTACT": "9999999999",
        "FEEDER": "F-01",
        "CONS_CAT": "LT",
    }])

    loaded, rejects = validate_rows(sample, test_file)
    save_to_duckdb(db_path, test_file, loaded, rejects)

    con = duckdb.connect(str(db_path))
    try:
        rej = con.execute(
            "SELECT reason_code FROM rejects WHERE source_file = ? AND DOCKET_NO = ?",
            [test_file, "TEST-BAD-001"],
        ).fetchall()
        ld = con.execute(
            "SELECT COUNT(*) FROM loaded WHERE source_file = ? AND DOCKET_NO = ?",
            [test_file, "TEST-BAD-001"],
        ).fetchone()[0]
    finally:
        con.close()

    assert len(rej) == 1 and rej[0][0] == "INVALID_LOGGED_AT", f"Unexpected rejects: {rej}"
    assert ld == 0, f"Bad row leaked into loaded: {ld}"
    print("Known bad row test PASSED: TEST-BAD-001 -> INVALID_LOGGED_AT")


def run_sql_checks(db_path: Path, raw_counts: dict[str, int], known_bad_docket: str = "TEST-BAD-001") -> None:
    con = duckdb.connect(str(db_path))
    try:
        missing_meta = con.execute("""
            SELECT COUNT(*)
            FROM rejects
            WHERE reason_code IS NULL OR TRIM(reason_code) = ''
               OR source_file IS NULL OR TRIM(source_file) = ''
        """).fetchone()[0]
        print(f"SQL Check 1 (missing reason_code/source_file): {missing_meta}")
        assert missing_meta == 0

        bad_rows = con.execute("""
            SELECT source_file, source_row_number, DOCKET_NO, reason_code
            FROM rejects
            WHERE DOCKET_NO = ?
        """, [known_bad_docket]).fetchall()
        print(f"SQL Check 2 (known bad row): {bad_rows}")
        assert len(bad_rows) >= 1

        totals = con.execute("""
            SELECT source_file, SUM(cnt) AS loaded_plus_rejects
            FROM (
                SELECT source_file, COUNT(*) AS cnt FROM loaded GROUP BY source_file
                UNION ALL
                SELECT source_file, COUNT(*) AS cnt FROM rejects GROUP BY source_file
            )
            GROUP BY source_file
            ORDER BY source_file
        """).fetchall()
        print("SQL Check 3 (loaded + rejects per file):")
        for src, total in totals:
            raw = raw_counts.get(src)
            print(f"  {src}: {total}" + (f" (raw={raw})" if raw is not None else ""))
            if raw is not None:
                assert total == raw, f"Mismatch for {src}: {total} != {raw}"
    finally:
        con.close()


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    output_dir = base_dir / "local_outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    db_path = output_dir / "civicpulse.duckdb"

    # Point this to your monthly CSV files (excluding the script's own output CSVs)
    input_files = [
        p for p in sorted(base_dir.glob("*.csv"))
        if p.name not in {"loaded_data.csv", "rejects.csv", "per_file_load_log.csv", "rejects_by_reason.csv", "validation_summary.csv"}
    ]

    raw_counts: dict[str, int] = {}
    all_loaded, all_rejects, per_file_rows = [], [], []

    for f in input_files:
        raw_df = pd.read_csv(f, dtype=str).fillna("")
        raw_counts[f.name] = len(raw_df)

        loaded, rejects = validate_rows(raw_df, f.name)
        save_to_duckdb(db_path, f.name, loaded, rejects)

        all_loaded.append(loaded)
        all_rejects.append(rejects)
        per_file_rows.append({
            "source_file": f.name,
            "rows_read": len(raw_df),
            "rows_loaded": len(loaded),
            "rows_set_aside": len(rejects),
        })

    if input_files:
        loaded_all = drop_pii(pd.concat(all_loaded, ignore_index=True))
        rejects_all = drop_pii(pd.concat(all_rejects, ignore_index=True))
        loaded_all.to_csv(output_dir / "loaded_data.csv", index=False)
        rejects_all.to_csv(output_dir / "rejects.csv", index=False)
        pd.DataFrame(per_file_rows).to_csv(output_dir / "per_file_load_log.csv", index=False)

    run_known_bad_row_test(db_path)
    raw_counts["test_known_bad_row.csv"] = 1
    run_sql_checks(db_path, raw_counts)


if __name__ == "__main__":
    main()