-- Preserve Cricsheet shortened-over notation such as 9.2 in innings records.

ALTER TABLE innings
    ALTER COLUMN scheduled_overs TYPE NUMERIC(4, 1)
    USING scheduled_overs::NUMERIC(4, 1);
