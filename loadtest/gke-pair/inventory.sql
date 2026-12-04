-- Flyway callback in each isolated experiment schema, including audit restarts.
DO $$
DECLARE summary json;
BEGIN
    WITH inventory AS (
        SELECT s.id, s.seats_available,
               CASE WHEN c.code='IE306' AND s.section_number=1 THEN 0 ELSE c.capacity END AS initial,
               count(r.id) AS confirmed
        FROM sections s JOIN courses c ON c.id=s.course_id
        LEFT JOIN registrations r ON r.section_id=s.id AND r.status='CONFIRMED'
        WHERE s.term='Fall 2026' GROUP BY c.id,s.id
    )
    SELECT json_build_object(
        'schema', current_schema(), 'sections', count(*), 'initial_seats', sum(initial),
        'seats_left', sum(seats_available), 'confirmed', sum(confirmed),
        'inconsistent_sections', count(*) FILTER (WHERE seats_available<0 OR seats_available+confirmed<>initial),
        'students_with_seat', (SELECT count(DISTINCT student_id) FROM registrations WHERE status='CONFIRMED'),
        'committed_batches', (SELECT count(*) FROM add_submission),
        'outbox_pending', (SELECT count(*) FROM receipt_outbox)
    ) INTO summary FROM inventory;
    RAISE WARNING 'BENCH_INVENTORY %', summary;
END $$;
