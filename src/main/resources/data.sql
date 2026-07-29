-- Seed data for Course Registration System

-- Users (passwords are BCrypt encoded 'password123')
INSERT INTO users (name, email, password, role) VALUES
('John Student', 'student@test.com', '$2a$10$N9qo8uLOickgx2ZMRZoMye/U.N4.5F.HQW5R.HGmh3GJLd.0M4G8W', 'STUDENT'),
('Jane Student', 'jane@test.com', '$2a$10$N9qo8uLOickgx2ZMRZoMye/U.N4.5F.HQW5R.HGmh3GJLd.0M4G8W', 'STUDENT'),
('Admin Registrar', 'registrar@test.com', '$2a$10$N9qo8uLOickgx2ZMRZoMye/U.N4.5F.HQW5R.HGmh3GJLd.0M4G8W', 'REGISTRAR');

-- Courses
INSERT INTO courses (code, title, credits, capacity) VALUES
('CS101', 'Introduction to Computer Science', 3, 30),
('CS201', 'Data Structures', 3, 25),
('CS301', 'Algorithms', 3, 25),
('MATH101', 'Calculus I', 4, 35),
('MATH201', 'Linear Algebra', 3, 30),
('ENG101', 'English Composition', 3, 30);

-- Course Prerequisites
INSERT INTO course_prerequisites (course_id, prerequisite_id) VALUES
(2, 1),  -- CS201 requires CS101
(3, 2);  -- CS301 requires CS201

-- Sections for Spring 2026
INSERT INTO sections (course_id, term, seats_available, day_of_week, start_time, end_time) VALUES
(1, 'Spring 2026', 30, 'MONDAY', '09:00:00', '10:30:00'),
(1, 'Spring 2026', 30, 'WEDNESDAY', '09:00:00', '10:30:00'),
(2, 'Spring 2026', 25, 'TUESDAY', '11:00:00', '12:30:00'),
(2, 'Spring 2026', 25, 'THURSDAY', '11:00:00', '12:30:00'),
(3, 'Spring 2026', 25, 'MONDAY', '14:00:00', '15:30:00'),
(3, 'Spring 2026', 25, 'WEDNESDAY', '14:00:00', '15:30:00'),
(4, 'Spring 2026', 35, 'TUESDAY', '08:00:00', '09:30:00'),
(4, 'Spring 2026', 35, 'THURSDAY', '08:00:00', '09:30:00'),
(4, 'Spring 2026', 35, 'FRIDAY', '08:00:00', '09:30:00'),
(5, 'Spring 2026', 30, 'MONDAY', '11:00:00', '12:30:00'),
(5, 'Spring 2026', 30, 'WEDNESDAY', '11:00:00', '12:30:00'),
(6, 'Spring 2026', 30, 'TUESDAY', '13:00:00', '14:30:00'),
(6, 'Spring 2026', 30, 'THURSDAY', '13:00:00', '14:30:00');

-- Sections for Fall 2025
INSERT INTO sections (course_id, term, seats_available, day_of_week, start_time, end_time) VALUES
(1, 'Fall 2025', 30, 'MONDAY', '10:00:00', '11:30:00'),
(1, 'Fall 2025', 30, 'WEDNESDAY', '10:00:00', '11:30:00'),
(4, 'Fall 2025', 35, 'TUESDAY', '09:00:00', '10:30:00'),
(4, 'Fall 2025', 35, 'THURSDAY', '09:00:00', '10:30:00'),
(4, 'Fall 2025', 35, 'FRIDAY', '09:00:00', '10:30:00');
