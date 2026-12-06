package com.nasr.config;

import com.nasr.model.*;
import com.nasr.repository.*;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.CommandLineRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.context.annotation.Profile;

import java.time.DayOfWeek;
import java.time.LocalTime;
import java.util.List;

@Component
@Profile("!cloud & !test")
@RequiredArgsConstructor
@Slf4j
public class DataInitializer implements CommandLineRunner {

    private final UserRepository userRepository;
    private final CourseRepository courseRepository;
    private final SectionRepository sectionRepository;
    private final PasswordEncoder passwordEncoder;

    @Override
    public void run(String... args) {
        if (userRepository.count() > 0) {
            log.info("Database already initialized, skipping seed data");
            return;
        }

        log.info("Initializing seed data...");

        // Create users
        User student1 = userRepository.save(User.builder()
                .name("John Student")
                .email("student@test.com")
                .password(passwordEncoder.encode("password123"))
                .role(UserRole.STUDENT)
                .build());

        User student2 = userRepository.save(User.builder()
                .name("Jane Student")
                .email("jane@test.com")
                .password(passwordEncoder.encode("password123"))
                .role(UserRole.STUDENT)
                .build());

        User registrar = userRepository.save(User.builder()
                .name("Admin Registrar")
                .email("registrar@test.com")
                .password(passwordEncoder.encode("password123"))
                .role(UserRole.REGISTRAR)
                .build());

        log.info("Created users: student@test.com, jane@test.com, registrar@test.com (password: password123)");

        // Create courses
        Course cs101 = courseRepository.save(Course.builder()
                .code("CS101")
                .title("Introduction to Computer Science")
                .credits(3)
                .capacity(30)
                .build());

        Course cs201 = courseRepository.save(Course.builder()
                .code("CS201")
                .title("Data Structures")
                .credits(3)
                .capacity(25)
                .prerequisites(List.of(cs101))
                .build());

        Course cs301 = courseRepository.save(Course.builder()
                .code("CS301")
                .title("Algorithms")
                .credits(3)
                .capacity(25)
                .prerequisites(List.of(cs201))
                .build());

        Course math101 = courseRepository.save(Course.builder()
                .code("MATH101")
                .title("Calculus I")
                .credits(4)
                .capacity(35)
                .build());

        Course math201 = courseRepository.save(Course.builder()
                .code("MATH201")
                .title("Linear Algebra")
                .credits(3)
                .capacity(30)
                .prerequisites(List.of(math101))
                .build());

        Course eng101 = courseRepository.save(Course.builder()
                .code("ENG101")
                .title("English Composition")
                .credits(3)
                .capacity(30)
                .build());

        log.info("Created courses: CS101, CS201, CS301, MATH101, MATH201, ENG101");

        // Create sections for Spring 2026
        createSection(cs101, "Spring 2026", DayOfWeek.MONDAY, LocalTime.of(9, 0), LocalTime.of(10, 30));
        createSection(cs101, "Spring 2026", DayOfWeek.WEDNESDAY, LocalTime.of(9, 0), LocalTime.of(10, 30));

        createSection(cs201, "Spring 2026", DayOfWeek.TUESDAY, LocalTime.of(11, 0), LocalTime.of(12, 30));
        createSection(cs201, "Spring 2026", DayOfWeek.THURSDAY, LocalTime.of(11, 0), LocalTime.of(12, 30));

        createSection(cs301, "Spring 2026", DayOfWeek.MONDAY, LocalTime.of(14, 0), LocalTime.of(15, 30));
        createSection(cs301, "Spring 2026", DayOfWeek.WEDNESDAY, LocalTime.of(14, 0), LocalTime.of(15, 30));

        createSection(math101, "Spring 2026", DayOfWeek.TUESDAY, LocalTime.of(8, 0), LocalTime.of(9, 30));
        createSection(math101, "Spring 2026", DayOfWeek.THURSDAY, LocalTime.of(8, 0), LocalTime.of(9, 30));
        createSection(math101, "Spring 2026", DayOfWeek.FRIDAY, LocalTime.of(8, 0), LocalTime.of(9, 30));

        createSection(math201, "Spring 2026", DayOfWeek.MONDAY, LocalTime.of(11, 0), LocalTime.of(12, 30));
        createSection(math201, "Spring 2026", DayOfWeek.WEDNESDAY, LocalTime.of(11, 0), LocalTime.of(12, 30));

        createSection(eng101, "Spring 2026", DayOfWeek.TUESDAY, LocalTime.of(13, 0), LocalTime.of(14, 30));
        createSection(eng101, "Spring 2026", DayOfWeek.THURSDAY, LocalTime.of(13, 0), LocalTime.of(14, 30));

        // Create sections for Fall 2025
        createSection(cs101, "Fall 2025", DayOfWeek.MONDAY, LocalTime.of(10, 0), LocalTime.of(11, 30));
        createSection(cs101, "Fall 2025", DayOfWeek.WEDNESDAY, LocalTime.of(10, 0), LocalTime.of(11, 30));

        createSection(math101, "Fall 2025", DayOfWeek.TUESDAY, LocalTime.of(9, 0), LocalTime.of(10, 30));
        createSection(math101, "Fall 2025", DayOfWeek.THURSDAY, LocalTime.of(9, 0), LocalTime.of(10, 30));
        createSection(math101, "Fall 2025", DayOfWeek.FRIDAY, LocalTime.of(9, 0), LocalTime.of(10, 30));

        log.info("Seed data initialization complete!");
    }

    private void createSection(Course course, String term, DayOfWeek day, LocalTime start, LocalTime end) {
        sectionRepository.save(Section.builder()
                .course(course)
                .term(term)
                .seatsAvailable(course.getCapacity())
                .dayOfWeek(day)
                .startTime(start)
                .endTime(end)
                .build());
    }
}
