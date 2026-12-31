-- One row represents one subdivision.

CREATE TABLE IF NOT EXISTS dim_subdivision (
    subdivision_id INTEGER PRIMARY KEY,
    subdivision_name VARCHAR NOT NULL,
    area_type VARCHAR NOT NULL
);