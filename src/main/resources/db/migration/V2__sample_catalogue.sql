INSERT INTO courses (code, title, credits, capacity) VALUES
    ('CS101', 'Introduction to Computer Science', 3, 30),
    ('CS201', 'Data Structures', 3, 25),
    ('MATH101', 'Calculus I', 4, 35),
    ('ENG101', 'English Composition', 3, 30),
    ('DEMO100', 'Concurrency Demo', 1, 1);

INSERT INTO course_prerequisites (course_id, prerequisite_id)
SELECT advanced.id, intro.id FROM courses advanced CROSS JOIN courses intro
WHERE advanced.code = 'CS201' AND intro.code = 'CS101';

INSERT INTO sections (course_id, term, seats_available, day_of_week, start_time, end_time)
SELECT id, 'Spring 2026', capacity, 'MONDAY', TIME '09:00', TIME '10:30'
FROM courses;

-- Isolated sections for the benchmark. Each simulated student holds at most one seat.
INSERT INTO courses (code, title, credits, capacity)
SELECT 'BENCH' || n, 'Synthetic benchmark course ' || n, 3, 35
FROM generate_series(1, 32) AS n;

INSERT INTO sections (course_id, term, seats_available, day_of_week, start_time, end_time)
SELECT id, 'Benchmark', capacity, 'TUESDAY', TIME '11:00', TIME '12:30'
FROM courses WHERE code LIKE 'BENCH%';
