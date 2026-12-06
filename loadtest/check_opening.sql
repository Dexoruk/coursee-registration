-- Engineering seed credits, outcomes and physical seat inventory.
SELECT c.code, s.section_number, s.seats_available, count(r.id) AS confirmed
FROM sections s JOIN courses c ON c.id=s.course_id
LEFT JOIN registrations r ON r.section_id=s.id AND r.status='CONFIRMED'
WHERE s.term='Fall 2026' AND c.code='ME120' AND s.section_number=39
GROUP BY c.code,s.id;
WITH inventory AS (
    SELECT s.id,c.code,s.section_number,s.seats_available,
           CASE WHEN c.code='IE306' AND s.section_number=1 THEN 0 ELSE c.capacity END AS initial,
           count(r.id) AS confirmed
    FROM sections s JOIN courses c ON c.id=s.course_id
    LEFT JOIN registrations r ON r.section_id=s.id AND r.status='CONFIRMED'
    WHERE s.term='Fall 2026' GROUP BY c.id,s.id
)
SELECT count(*) AS inconsistent_sections FROM inventory
WHERE seats_available < 0 OR seats_available + confirmed <> initial;
SELECT result->>'status' AS outcome, count(*)
FROM add_submission a CROSS JOIN LATERAL jsonb_array_elements(a.results::jsonb) result
GROUP BY outcome ORDER BY outcome;
