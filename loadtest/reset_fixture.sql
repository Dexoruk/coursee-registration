-- psql -v fixture_prefix=YOUR_PREFIX -f loadtest/reset_fixture.sql
-- Run between experiments, after the workers and receipt publisher have drained.
\set ON_ERROR_STOP on
BEGIN;
CREATE TEMP TABLE fixture_students ON COMMIT DROP AS
SELECT id FROM users
WHERE split_part(email,'@',2) = 'opening.invalid'
  AND split_part(email,'@',1) ~ ('^' || :'fixture_prefix' || '[0-9]+$')
  AND :'fixture_prefix' ~ '^[a-zA-Z][a-zA-Z0-9_-]*$';
LOCK TABLE registrations, sections, add_submission IN SHARE ROW EXCLUSIVE MODE;
UPDATE sections s SET seats_available = s.seats_available + freed.n, version = version + 1
FROM (SELECT r.section_id, count(*) AS n FROM registrations r
      JOIN fixture_students f ON f.id=r.student_id WHERE r.status='CONFIRMED'
      GROUP BY r.section_id) freed WHERE s.id=freed.section_id;
DELETE FROM receipt_outbox WHERE registration_id IN (
    SELECT r.id FROM registrations r JOIN fixture_students f ON f.id=r.student_id);
DELETE FROM registrations WHERE student_id IN (SELECT id FROM fixture_students);
DELETE FROM add_submission WHERE split_part(id,':',1) IN (SELECT id::text FROM fixture_students);
COMMIT;
