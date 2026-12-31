-- Stores the allowed restoration time for each complaint category and area type.

CREATE TABLE IF NOT EXISTS restoration_standards (
    nature_id INTEGER NOT NULL,
    area_type VARCHAR NOT NULL,
    allowed_hours INTEGER NOT NULL,
    PRIMARY KEY (nature_id, area_type)
);