-- One row represents one calendar date.

CREATE TABLE IF NOT EXISTS dim_calendar (
    calendar_date DATE PRIMARY KEY,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_start DATE NOT NULL,
    day_of_week VARCHAR NOT NULL
);