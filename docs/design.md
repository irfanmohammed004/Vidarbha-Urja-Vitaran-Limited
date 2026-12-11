# CivicPulse Service Analytics Platform — Design

**Status:** Draft for team and client review  
**Project:** Vidarbha Urja Vitaran Limited (VUVL), Release 1.0  
**Purpose:** Propose the DuckDB tables, columns, data checks, and reason codes for the service analytics pipeline.

<!-- verify: Add the document owner, version, and review date agreed by the team. -->

## 1. Purpose and scope

This design describes how the team proposes to load and organize VUVL's docket data so restoration performance can be measured by subdivision and urban/rural area, both by docket and by feeder event.

Release 1.0 covers twelve months of docket files, November 2025 through October 2026. The BRD reports 36,518 rows across those files. Each source row must be accounted for as loaded or set aside, and a load must be safe to repeat without creating duplicates or losing corrections.

The release includes data checks, feeder events, restoration standards, daily measures, a dashboard, a monthly Standards of Performance statement, and a findings report.

The release excludes forecasting, network/outage-management data that is not in the supplied files, compensation amounts, billing complaints, and new-connection complaints. Billing and new-connection dockets may be present in the files, so they must be identified and kept out of measures.

<!-- verify: Confirm that the team's agreed scope still matches BRD v1.0 and any later client answers. -->

## 2. Design principles

- Keep the supplied raw files unchanged. Apply parsing, normalization, and other corrections through documented rules in code.
- Preserve source-row traceability so a reviewer can investigate a loaded or set-aside row.
- Account for source rows with `rows_read = rows_loaded + rows_set_aside`. These are source-row counts, not counts of unique dockets.
- A valid complaint recorded through multiple channels represents one docket in the curated data, while all source rows remain traceable.
- Keep names and phone numbers out of curated tables, rejects, logs, dashboard outputs, reports, screenshots, and the GitHub repository. Keep raw client files out of version control.
- Define each measure once and use the same definition for the dashboard and statement.
- Use DuckDB over Parquet. The BRD permits either Polars or pandas, and either Pandera or Great Expectations; final library choices are not settled here.

<!-- verify: Confirm the exact raw-data storage location and access controls with the team. It must not be committed to GitHub. -->

## 3. Source dataset

```text
DOCKET_NO
LOGGED_AT
CLOSED_AT
NATURE
SUBDIVISION
STATUS
MODE
CONSUMER_NAME
CONTACT
FEEDER
CONS_CAT
```

## 4. Proposed data flow

```text
Monthly source files
        |
        v
raw_dockets
        |
        v
row_dispositions -----> rejected_rows
        |                row_corrections
        v
fact_dockets ---------> fact_feeder_events
        |                       |
        +-----------------------+
                    |
                    v
          daily_docket_status
                    |
                    v
       shared reporting views
          /             \
   dashboard       monthly statement
```
## 5. Required Tables:

A simple 10-table design can cover the BRD’s requirements:

| Table | Purpose |
|---|---|
| `load_runs` | Record each file load, including rows read, loaded, and set aside, plus duration. |
| `staged_dockets` | Keep one record per source row, its file and row number, its disposition, any reason code, and correction note. Exclude consumer names and phone numbers; keep those only in the protected raw files. |
| `fact_dockets` | Store the cleaned, deduplicated dockets used for measures. |
| `dim_nature` | Map complaint categories to standard names and mark out-of-scope categories. |
| `dim_subdivision` | Map subdivision names and their approved urban/rural classification, including `Unallocated`. |
| `dim_calendar` | Support daily and monthly reporting. |
| `restoration_standards` | Store allowed restoration hours by complaint category and area type. |
| `planned_shutdowns` | Store shutdown intervals so matching dockets can be excluded from performance figures. |
| `feeder_events` | Group related no-supply dockets into feeder fault events. |
| `daily_docket_status` | Store daily opened, closed, and still-open counts, plus backlog age. |

## 6. Row-check reason codes
A reason code explains why a source row was set aside. The codes below are proposals; confirm required fields, allowed values, and check order before implementation.

| Proposed code | One-line meaning |
|---|---|
| `MISSING_REQUIRED_FIELD` | A field required to identify or process a docket is blank. The exact required-field list must be agreed. |
| `INVALID_LOGGED_AT` | `LOGGED_AT` cannot be parsed using the approved timestamp formats. |
| `INVALID_CLOSED_AT` | A nonblank `CLOSED_AT` cannot be parsed using the approved timestamp formats. A blank value may be valid for an open docket. |
| `CLOSED_BEFORE_OPENED` | Parsed `CLOSED_AT` is earlier than parsed `LOGGED_AT`. |
| `CLOSED_WITHOUT_CLOSED_AT` | The normalized status says the docket is closed, but `CLOSED_AT` is blank. |
| `UNKNOWN_NATURE` | `NATURE` cannot be mapped to an approved complaint category. |
| `UNKNOWN_STATUS` | `STATUS` cannot be mapped to an approved status. |
| `UNMAPPED_SUBDIVISION` | A nonblank `SUBDIVISION` cannot be mapped to an approved subdivision. A blank value maps to `Unallocated` under the BRD. |
| `NON_DOCKET_TEST_ROW` | The row is marked `TEST` and is not a docket under the BRD. |
