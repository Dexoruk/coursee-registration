-- The database itself keeps seats and registrations consistent,
-- in addition to the row locks the application takes.

-- A section can never be oversold.
ALTER TABLE sections
    ADD CONSTRAINT sections_seats_not_negative CHECK (seats_available >= 0);

-- A student holds at most one active registration per section.
CREATE UNIQUE INDEX registrations_one_active_per_section
    ON registrations (student_id, section_id)
    WHERE status IN ('CONFIRMED', 'WAITLISTED');
