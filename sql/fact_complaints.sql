-- Holds complaint/outage records joined to dimension keys. Grain: one row per complaint ticket.
CREATE TABLE IF NOT EXISTS fact_complaints (
    complaint_id VARCHAR PRIMARY KEY
);
