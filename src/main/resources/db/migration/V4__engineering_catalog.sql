-- Real course codes and titles. Sections, schedules and quotas are experiment fixtures.
INSERT INTO courses(code,title,credits,capacity) VALUES
('CMPE150', 'Introduction to Computing', 3, 35),
('CMPE160', 'Introduction to Object-Oriented Programming', 4, 35),
('CMPE220', 'Discrete Computational Structures', 3, 35),
('CMPE250', 'Data Structures and Algorithms', 4, 35),
('CMPE343', 'Introduction to Probability and Statistics for Computer Engineers', 3, 35),
('EE210', 'Introduction to Electrical Engineering', 3, 35),
('EE212', 'Introduction to Electronic Engineering', 3, 35),
('EE214', 'Probability for EE', 3, 35),
('EE241', 'Computer Tools for EE', 2, 35),
('EE244', 'Digital Systems Design', 3, 35),
('IE201', 'Intermediate Programming', 3, 35),
('IE202', 'Operations Research I', 4, 35),
('IE255', 'Probability for Industrial Engineers', 3, 35),
('IE256', 'Statistics for Industrial Engineers', 3, 35),
('IE306', 'Systems Simulation', 4, 35),
('CE101', 'Introduction to Civil Engineering', 3, 35),
('CE111', 'Visual Technologies in Civil Engineering', 3, 35),
('CE202', 'Introduction to Probability and Statistics for Civil Engineers', 3, 35),
('CE211', 'Materials Science', 4, 35),
('CE212', 'Engineering Materials', 3, 35),
('CHE110', 'Introduction to Chemical and Biosystems Engineering', 3, 35),
('CHE201', 'Physicochemical Systems I', 3, 35),
('CHE211', 'Mass and Energy Balances', 4, 35),
('CHE222', 'Introduction to Biosystems', 3, 35),
('CHE232', 'Fluid Mechanics', 3, 35),
('ME120', 'Introduction to Mechanical Engineering', 3, 35),
('ME242', 'Dynamics', 3, 35),
('ME244', 'Mechanics of Materials', 4, 35),
('ME263', 'Thermodynamics I', 3, 35),
('ME303', 'Computer Applications in Mechanical Engineering', 3, 35);

INSERT INTO sections(course_id,term,section_number,seats_available,consent_required,day_of_week,start_time,end_time)
SELECT c.id, 'Fall 2026', n.idx,
       CASE WHEN c.code = 'IE306' AND n.idx = 1 THEN 0 ELSE c.capacity END,
       (c.code = 'CMPE343' AND n.idx = 1) OR n.idx = 40,
       CASE WHEN c.code IN ('CMPE150','EE210','IE201','CE101','CHE110','ME120') THEN 'MONDAY'
            WHEN c.code IN ('CMPE160','EE212','IE202','CE111','CHE201','ME242') THEN 'TUESDAY'
            WHEN c.code IN ('CMPE220','EE214','IE255','CE202','CHE211','ME244') THEN 'WEDNESDAY'
            WHEN c.code IN ('CMPE250','EE241','IE256','CE211','CHE222','ME263') THEN 'THURSDAY'
            WHEN c.code IN ('CMPE343','EE244','IE306','CE212','CHE232','ME303') THEN 'FRIDAY' END,
       TIME '09:00', TIME '09:50'
FROM courses c CROSS JOIN (VALUES (1),(2),(3),(4),(5),(6),(7),(8),(9),(10),(11),(12),(13),(14),(15),(16),(17),(18),(19),(20),(21),(22),(23),(24),(25),(26),(27),(28),(29),(30),(31),(32),(33),(34),(35),(36),(37),(38),(39),(40)) AS n(idx)
WHERE c.code IN ('CMPE150','EE210','IE201','CE101','CHE110','ME120','CMPE160','EE212','IE202','CE111','CHE201','ME242','CMPE220','EE214','IE255','CE202','CHE211','ME244','CMPE250','EE241','IE256','CE211','CHE222','ME263','CMPE343','EE244','IE306','CE212','CHE232','ME303');
