"""Week 2 - Load and Check the Data (VUVL)

Reads the supplied monthly docket CSV files from a ZIP archive without editing
raw source files. Rows that fail the implemented checks are written to rejects.csv
with a reason_code and source_file_name. All source rows are accounted for.

Usage:
    python load_and_check_data_week2.py "path/to/VUVL_dockets_Nov25_Oct26.zip"
    python load_and_check_data_week2.py "path/to/VUVL_dockets_Nov25_Oct26.zip" output

IMPORTANT:
- Check the reason-code names against your team's docs/design.md before PR.
- Duplicate DOCKET_NO values are NOT rejected here: the project BRD explains
  that a docket can be logged through multiple channels. Keep source rows
  traceable; deduplication belongs to the agreed curated-data rule.
- Keep raw CSVs and output CSVs containing personal data out of Git.
"""
from pathlib import Path
from zipfile import ZipFile
import sys
import pandas as pd

# Reason-code names used for the basic Week 2 validation rules.
# Confirm naming against the exact list in docs/design.md.
RC_MISSING_DOCKET_NO = "MISSING_DOCKET_NO"
RC_MISSING_LOGGED_AT = "MISSING_LOGGED_AT"
RC_INVALID_LOGGED_AT = "INVALID_LOGGED_AT"
RC_INVALID_CLOSED_AT = "INVALID_CLOSED_AT"
RC_CLOSED_BEFORE_LOGGED = "CLOSED_BEFORE_LOGGED"
RC_MISSING_NATURE = "MISSING_NATURE"
RC_MISSING_SUBDIVISION = "MISSING_SUBDIVISION"
RC_MISSING_STATUS = "MISSING_STATUS"

REQUIRED_COLUMNS = [
    "DOCKET_NO", "LOGGED_AT", "CLOSED_AT", "NATURE", "SUBDIVISION",
    "STATUS", "MODE", "CONSUMER_NAME", "CONTACT", "FEEDER", "CONS_CAT",
]


def is_blank(series: pd.Series) -> pd.Series:
    """Return True for null or whitespace-only values."""
    return series.isna() | series.astype("string").str.strip().eq("")


def parse_datetime(series: pd.Series) -> pd.Series:
    """Parse mixed source date formats for validation only; retain raw strings."""
    return pd.to_datetime(series, dayfirst=True, errors="coerce", format="mixed")


def validate_rows(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (accepted_rows, rejected_rows), preserving every original field."""
    raw = frame.copy(deep=True)
    reasons = pd.Series("", index=raw.index, dtype="string")

    def add_reason(mask: pd.Series, code: str) -> None:
        mask = mask.fillna(False)
        existing = reasons.loc[mask]
        reasons.loc[mask] = existing.where(existing.eq(""), existing + "|") + code

    add_reason(is_blank(raw["DOCKET_NO"]), RC_MISSING_DOCKET_NO)

    logged_blank = is_blank(raw["LOGGED_AT"])
    add_reason(logged_blank, RC_MISSING_LOGGED_AT)
    logged_parsed = parse_datetime(raw["LOGGED_AT"])
    add_reason((~logged_blank) & logged_parsed.isna(), RC_INVALID_LOGGED_AT)

    closed_blank = is_blank(raw["CLOSED_AT"])
    closed_parsed = parse_datetime(raw["CLOSED_AT"])
    add_reason((~closed_blank) & closed_parsed.isna(), RC_INVALID_CLOSED_AT)

    # A blank CLOSED_AT is valid for an open/pending docket.
    closed_before_logged = (
        (~closed_blank) & (~logged_blank) & closed_parsed.notna()
        & logged_parsed.notna() & (closed_parsed < logged_parsed)
    )
    add_reason(closed_before_logged, RC_CLOSED_BEFORE_LOGGED)

    add_reason(is_blank(raw["NATURE"]), RC_MISSING_NATURE)
    add_reason(is_blank(raw["SUBDIVISION"]), RC_MISSING_SUBDIVISION)
    add_reason(is_blank(raw["STATUS"]), RC_MISSING_STATUS)

    rejected_mask = reasons.ne("")
    accepted = raw.loc[~rejected_mask].copy()
    rejected = raw.loc[rejected_mask].copy()
    rejected["reason_code"] = reasons.loc[rejected_mask]

    return accepted, rejected


def run_known_bad_row_test() -> None:
    """Small acceptance test: an empty LOGGED_AT must be rejected with a code."""
    test_row = pd.DataFrame([{
        "DOCKET_NO": "WEEK2_TEST_001",
        "LOGGED_AT": "",
        "CLOSED_AT": "",
        "NATURE": "NO SUPPLY",
        "SUBDIVISION": "HINGNA",
        "STATUS": "OPEN",
        "MODE": "CALL CENTRE",
        "CONSUMER_NAME": "TEST PERSON",
        "CONTACT": "0000000000",
        "FEEDER": "",
        "CONS_CAT": "RES",
        "source_file_name": "week2_test_empty_date.csv",
        "source_row_number": 2,
    }])
    accepted, rejected = validate_rows(test_row)
    assert len(accepted) == 0, "Known bad test row should not be accepted"
    assert len(rejected) == 1, "Known bad test row should be set aside"
    assert RC_MISSING_LOGGED_AT in rejected.iloc[0]["reason_code"]
    assert rejected.iloc[0]["source_file_name"] == "week2_test_empty_date.csv"
    print("Known bad row test (empty LOGGED_AT): PASSED")


def main(zip_path: str, output_dir: str = "output") -> None:
    zip_path = Path(zip_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    file_frames: list[pd.DataFrame] = []
    per_file_rows: list[dict] = []

    with ZipFile(zip_path) as archive:
        csv_names = sorted(
            name for name in archive.namelist()
            if name.lower().endswith(".csv")
            and "targets" not in Path(name).name.lower()
        )
        if not csv_names:
            raise ValueError("No monthly docket CSV files were found in the ZIP.")

        for internal_name in csv_names:
            with archive.open(internal_name) as stream:
                month_df = pd.read_csv(stream, dtype="string", keep_default_na=True)

            missing_columns = [column for column in REQUIRED_COLUMNS if column not in month_df.columns]
            if missing_columns:
                raise ValueError(f"{internal_name} is missing required columns: {missing_columns}")

            # Traceability metadata; original CSV fields remain unchanged.
            month_df["source_file_name"] = Path(internal_name).name
            month_df["source_row_number"] = range(2, len(month_df) + 2)  # header is row 1
            accepted, rejected = validate_rows(month_df)

            read_count = len(month_df)
            loaded_count = len(accepted)
            set_aside_count = len(rejected)
            assert read_count == loaded_count + set_aside_count, (
                f"Row count mismatch for {internal_name}: {read_count} != "
                f"{loaded_count} + {set_aside_count}"
            )

            file_frames.append(month_df)
            per_file_rows.append({
                "source_file_name": Path(internal_name).name,
                "rows_read": read_count,
                "rows_loaded": loaded_count,
                "rows_set_aside": set_aside_count,
                "count_check": "PASSED",
            })

    raw = pd.concat(file_frames, ignore_index=True)
    loaded, rejects = validate_rows(raw)

    rows_read = len(raw)
    rows_loaded = len(loaded)
    rows_set_aside = len(rejects)
    assert rows_read == rows_loaded + rows_set_aside, (
        f"Total row count mismatch: {rows_read} != {rows_loaded} + {rows_set_aside}"
    )

    # Local outputs only. These CSVs include personal data and should not be committed.
    loaded.to_csv(output_dir / "loaded_data.csv", index=False)
    rejects.to_csv(output_dir / "rejects.csv", index=False)
    pd.DataFrame(per_file_rows).to_csv(output_dir / "per_file_load_log.csv", index=False)

    reason_counts = (
        rejects["reason_code"].value_counts(dropna=False).rename_axis("reason_code")
        .reset_index(name="row_count")
    )
    reason_counts.to_csv(output_dir / "rejects_by_reason.csv", index=False)

    summary = pd.DataFrame([{
        "rows_read": rows_read,
        "rows_loaded": rows_loaded,
        "rows_set_aside": rows_set_aside,
        "count_check": "PASSED",
    }])
    summary.to_csv(output_dir / "validation_summary.csv", index=False)

    run_known_bad_row_test()
    print(f"Rows read:       {rows_read}")
    print(f"Rows loaded:     {rows_loaded}")
    print(f"Rows set aside:  {rows_set_aside}")
    print(f"Count check:     {rows_read} = {rows_loaded} + {rows_set_aside}  PASSED")
    print(f"Output folder:   {output_dir.resolve()}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: python load_and_check_data_week2.py "<path-to-docket-zip>" [output-folder]')
        raise SystemExit(2)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "output")
