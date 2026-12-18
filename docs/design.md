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

## 5.1 load_runs
One row per file load attempt.
| Column | Purpose |
|---|---|
| `load_run_id` | Unique ID for the load attempt |
| `source_file` | Input file name |
| `source_month` | Month represented by the file |
| `started_at` | Load start time |
| `finished_at` | Load end time |
| `rows_read` | Source rows read |
| `rows_loaded` | Source rows accepted |
| `rows_set_aside` | Source rows set aside |
| `run_status` | Whether the load succeeded or failed |

## 5.2. staged_dockets
One row per source row, retaining non-personal source values and its processing outcome.
| Column | Purpose |
|---|---|
| `source_row_id` | Unique ID for this source row |
| `load_run_id` | Load attempt that read it |
| `source_row_number` | Row number in the source file |
| `docket_no` | Source docket number |
| `logged_at_raw` | Original logged-time text |
| `closed_at_raw` | Original closed-time text |
| `nature_raw` | Original complaint category |
| `subdivision_raw` | Original subdivision |
| `status_raw` | Original status |
| `mode_raw` | Original channel |
| `feeder_raw` | Original feeder code |
| `consumer_category_raw` | Original consumer category |
| `disposition` | `LOADED` or `SET_ASIDE` |
| `reason_code` | Why the row was set aside, if applicable |
| `correction_note` | Brief description of any applied correction |

## 5.3. fact_dockets
One row per canonical docket used for analysis.
| Column | Purpose |
|---|---|
| `docket_id` | Unique ID for the canonical docket |
| `docket_no` | Docket number |
| `nature_id` | Link to `dim_nature` |
| `subdivision_id` | Link to `dim_subdivision` |
| `logged_at` | Parsed opening time |
| `closed_at` | Parsed closing time, if available |
| `restoration_at` | Restoration time according to the approved rule |
| `status` | Normalized status |
| `feeder_code` | Feeder code, if available |
| `consumer_category` | Consumer category, if available |
| `is_in_scope` | Whether it counts in the project’s measures |
| `is_planned_shutdown` | Whether it matches a planned shutdown |
| `event_id` | Related feeder event, if assigned |

## 5.4. dim_nature
One row per approved complaint category.
| Column | Purpose |
|---|---|
| `nature_id` | Category key |
| `canonical_nature` | Standard category name |
| `is_in_scope` | Whether the category is included in measures |

## 5.5. dim_subdivision
One row per subdivision, plus an Unallocated entry.
| Column | Purpose |
|---|---|
| `subdivision_id` | Subdivision key |
| `subdivision_name` | Standard subdivision name |
| `area_type` | Approved urban, rural, or mixed classification |

## 5.6. dim_calendar
One row per date.
| Column | Purpose |
|---|---|
| `calendar_date` | Date key |
| `year` | Calendar year |
| `month` | Month number |
| `month_start` | First date of the month |
| `day_of_week` | Weekday name |

## 5.7. restoration_standards
One row per complaint category and area type.
| Column | Purpose |
|---|---|
| `nature_id` | Complaint category |
| `area_type` | Urban or rural |
| `allowed_hours` | Time allowed for restoration |

## 5.8. planned_shutdowns
One row per planned shutdown interval and feeder.
| Column | Purpose |
|---|---|
| `shutdown_id` | Shutdown key |
| `feeder_code` | Feeder affected |
| `shutdown_start` | Shutdown start time |
| `shutdown_end` | Shutdown end time |

## 5.9. feeder_events
One row per grouped feeder fault event.
| Column | Purpose |
|---|---|
| `event_id` | Event key |
| `feeder_code` | Feeder associated with the event |
| `subdivision_id` | Subdivision, if known |
| `first_docket_at` | Time of the event’s first docket |
| `restored_at` | Event restoration time under the approved rule |
| `docket_count` | Number of linked dockets |

## 5.10. daily_docket_status
One row per date, complaint category, and subdivision.
| Column | Purpose |
|---|---|
| `calendar_date` | Date represented |
| `nature_id` | Complaint category |
| `subdivision_id` | Subdivision |
| `opened_count` | Dockets opened that day |
| `closed_count` | Dockets closed that day |
| `open_at_day_end_count` | Dockets still open at day end |
| `open_age_hours` | Age of open dockets, or an agreed summary of their ages |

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
