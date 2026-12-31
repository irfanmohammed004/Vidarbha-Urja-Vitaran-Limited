-- Holds daily complaint volumes and restoration metrics. Grain: one row per calendar date and subdivision.
CREATE TABLE IF NOT EXISTS daily_complaints (
    date_key DATE NOT NULL,
    subdivision_id INTEGER NOT NULL,
    PRIMARY KEY (date_key, subdivision_id)
);
