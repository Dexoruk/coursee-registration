package com.nasr.service;

import com.nasr.model.*;
import com.nasr.repository.*;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

import java.time.DayOfWeek;
import java.time.LocalTime;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
@ActiveProfiles("test")
@Transactional
class RegistrationServiceTest {

    @Autowired
    private RegistrationService registrationService;

    @Autowired
    private UserRepository userRepository;

    @Autowired
    private CourseRepository courseRepository;

    @Autowired
    private SectionRepository sectionRepository;

    @Autowired
    private RegistrationRepository registrationRepository;

    private User student;
    private Course cs101;
    private Course cs201;
    private Section cs101Section1;

    @BeforeEach
    void setUp() {
        // Create test student
        student = userRepository.save(User.builder()
                .name("Test Student")
                .email("test@test.com")
                .password("$2a$10$dummy") // BCrypt hash for "password"
                .role(UserRole.STUDENT)
                .build());

        // Create CS101 (no prerequisites)
        cs101 = courseRepository.save(Course.builder()
                .code("CS101")
                .title("Introduction to Computer Science")
                .credits(3)
                .capacity(2) // Small capacity for testing
                .build());

        // Create CS201 (prerequisite: CS101)
        cs201 = courseRepository.save(Course.builder()
                .code("CS201")
                .title("Data Structures")
                .credits(3)
                .capacity(2)
                .prerequisites(List.of(cs101))
                .build());

        // Create a section for CS101
        cs101Section1 = sectionRepository.save(Section.builder()
                .course(cs101)
                .term("Spring 2026")
                .seatsAvailable(2)
                .dayOfWeek(DayOfWeek.MONDAY)
                .startTime(LocalTime.of(9, 0))
                .endTime(LocalTime.of(10, 30))
                .build());
    }

    @Test
    void testSuccessfulRegistration() {
        Registration registration = registrationService.registerStudent(student.getId(), cs101Section1.getId());

        assertNotNull(registration);
        assertEquals(RegistrationStatus.CONFIRMED, registration.getStatus());
        assertEquals(student.getId(), registration.getStudent().getId());
        assertEquals(cs101Section1.getId(), registration.getSection().getId());

        // Verify seat was decremented
        Section updatedSection = sectionRepository.findById(cs101Section1.getId()).orElseThrow();
        assertEquals(1, updatedSection.getSeatsAvailable());
    }

    @Test
    void testFullSectionRejectsWithoutSavingRegistration() {
        for (int i = 0; i < cs101.getCapacity(); i++) {
            User other = userRepository.save(User.builder()
                    .name("Other Student " + i)
                    .email("other" + i + "@test.com")
                    .password("unused")
                    .role(UserRole.STUDENT)
                    .build());
            registrationService.registerStudent(other.getId(), cs101Section1.getId());
        }

        assertThrows(SectionFullException.class, () ->
                registrationService.registerStudent(student.getId(), cs101Section1.getId()));
        assertTrue(registrationRepository.findByStudent(student).isEmpty());
        assertEquals(0, sectionRepository.findById(cs101Section1.getId()).orElseThrow().getSeatsAvailable());
    }

    @Test
    void testPrerequisiteNotMet() {
        Section advancedSection = sectionRepository.save(Section.builder()
                .course(cs201)
                .term("Spring 2026")
                .seatsAvailable(2)
                .dayOfWeek(DayOfWeek.MONDAY)
                .startTime(LocalTime.of(11, 0))
                .endTime(LocalTime.of(12, 30))
                .build());

        assertThrows(IllegalStateException.class, () ->
                registrationService.registerStudent(student.getId(), advancedSection.getId()));
    }

    @Test
    void testScheduleConflict() {
        // Another course whose section meets at the same time
        Course cs102 = courseRepository.save(Course.builder()
                .code("CS102")
                .title("Discrete Mathematics")
                .credits(3)
                .capacity(2)
                .build());
        Section cs102Section1 = sectionRepository.save(Section.builder()
                .course(cs102)
                .term("Spring 2026")
                .seatsAvailable(2)
                .dayOfWeek(DayOfWeek.MONDAY) // Same day
                .startTime(LocalTime.of(9, 0)) // Same start time
                .endTime(LocalTime.of(10, 30))
                .build());

        // Register for first section
        registrationService.registerStudent(student.getId(), cs101Section1.getId());

        // Try to register for conflicting section - should fail
        assertThrows(IllegalStateException.class, () -> {
            registrationService.registerStudent(student.getId(), cs102Section1.getId());
        });
    }

    @Test
    void testSecondSectionOfSameCourseRejected() {
        Section cs101Section2 = sectionRepository.save(Section.builder()
                .course(cs101)
                .term("Spring 2026")
                .seatsAvailable(2)
                .dayOfWeek(DayOfWeek.TUESDAY) // No time conflict with section 1
                .startTime(LocalTime.of(13, 0))
                .endTime(LocalTime.of(14, 30))
                .build());

        registrationService.registerStudent(student.getId(), cs101Section1.getId());

        RegistrationEligibilityException rejected = assertThrows(RegistrationEligibilityException.class, () ->
                registrationService.registerStudent(student.getId(), cs101Section2.getId()));
        assertEquals("Already registered or waitlisted for this course", rejected.getMessage());
        assertEquals(1, registrationRepository.findByStudent(student).size());
        assertEquals(2, sectionRepository.findById(cs101Section2.getId()).orElseThrow().getSeatsAvailable());
    }

    @Test
    void testDuplicateRegistration() {
        // Register for section
        registrationService.registerStudent(student.getId(), cs101Section1.getId());

        // Try to register again - should fail
        assertThrows(IllegalStateException.class, () -> {
            registrationService.registerStudent(student.getId(), cs101Section1.getId());
        });
    }

    @Test
    void testGetStudentSchedule() {
        // Register for a section
        registrationService.registerStudent(student.getId(), cs101Section1.getId());

        // Get schedule
        List<Registration> schedule = registrationService.getStudentSchedule(student.getId(), "Spring 2026");

        assertEquals(1, schedule.size());
        assertEquals(RegistrationStatus.CONFIRMED, schedule.get(0).getStatus());
    }

    @Test
    void testDropRegistration() {
        // Register for a section
        Registration registration = registrationService.registerStudent(student.getId(), cs101Section1.getId());

        // Drop it
        registrationService.dropRegistration(registration.getId(), student.getId());

        // Verify dropped
        Registration dropped = registrationRepository.findById(registration.getId()).orElseThrow();
        assertEquals(RegistrationStatus.CANCELLED, dropped.getStatus());
        assertEquals(2, sectionRepository.findById(cs101Section1.getId()).orElseThrow().getSeatsAvailable());
    }
}
