-- One row represents one approved complaint category.

CREATE TABLE IF NOT EXISTS dim_nature (
    nature_id INTEGER PRIMARY KEY,
    canonical_nature VARCHAR NOT NULL,
    is_in_scope BOOLEAN NOT NULL
);