package com.nasr.service;

import com.nasr.model.*;
import com.nasr.repository.CourseRepository;
import com.nasr.repository.RegistrationRepository;
import com.nasr.repository.SectionRepository;
import com.nasr.repository.UserRepository;
import com.nasr.event.ReceiptRequested;
import com.nasr.event.RegistrationEvent;
import com.nasr.event.RegistrationEventType;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.List;

@Service
@RequiredArgsConstructor
@Slf4j
public class RegistrationService {

    private final RegistrationRepository registrationRepository;
    private final SectionRepository sectionRepository;
    private final CourseRepository courseRepository;
    private final UserRepository userRepository;
    private final ApplicationEventPublisher eventPublisher;

    /**
     * Registers a student for a section with full concurrency control.
     * Uses pessimistic locking to prevent overbooking.
     *
     * Business rules:
     * 1. Check prerequisites are met
     * 2. Check for schedule conflicts
     * 3. If section has capacity, register as CONFIRMED
     * 4. If section is full, auto waitlist the student
     * 5. On successful registration, check for any waitlisted students to promote
     */
    @Transactional
    public Registration registerStudent(Long studentId, Long sectionId) {
        log.info("Processing registration request: studentId={}, sectionId={}", studentId, sectionId);

        // Load student
        User student = userRepository.findById(studentId)
                .orElseThrow(() -> new IllegalArgumentException("Student not found"));

        // Get section with pessimistic lock to prevent concurrent overbooking
        Section section = sectionRepository.findByIdWithLock(sectionId)
                .orElseThrow(() -> new IllegalArgumentException("Section not found"));

        // 1. Validate prerequisites
        validatePrerequisites(student, section.getCourse());

        // 2. Check for existing registration
        List<RegistrationStatus> existingStatuses = List.of(RegistrationStatus.CONFIRMED, RegistrationStatus.WAITLISTED);
        if (registrationRepository.existsByStudentAndSectionAndStatusIn(student, section, existingStatuses)) {
            throw new IllegalStateException("Already registered or waitlisted for this section");
        }

        // 3. Check for schedule conflicts
        List<Registration> currentSchedule = registrationRepository.findConfirmedByStudentAndTerm(student, section.getTerm());
        checkScheduleConflict(currentSchedule, section);

        // 4. Determine registration status based on capacity
        long currentConfirmedCount = registrationRepository.countConfirmedBySection(section);
        RegistrationStatus status;

        if (currentConfirmedCount < section.getCourse().getCapacity()) {
            // Has capacity - register as CONFIRMED
            status = RegistrationStatus.CONFIRMED;
            // Decrement seats atomically (with lock already held)
            section.setSeatsAvailable(section.getSeatsAvailable() - 1);
            sectionRepository.save(section);
        } else {
            // Section full - auto waitlist
            status = RegistrationStatus.WAITLISTED;
            log.info("Section {} is full, waitlisting student {}", sectionId, studentId);
        }

        // 5. Create registration
        Registration registration = Registration.builder()
                .student(student)
                .section(section)
                .status(status)
                .timestamp(LocalDateTime.now())
                .build();

        registration = registrationRepository.save(registration);

        eventPublisher.publishEvent(new ReceiptRequested(registration.getId(), section.getId(),
                "register", section.getCourse().getCode(), status.name()));

        // 6. Publish event for notifications
        eventPublisher.publishEvent(new RegistrationEvent(this, RegistrationEventType.REGISTRATION_CONFIRMED,
                student, section, status));

        log.info("Registration successful: id={}, status={}", registration.getId(), status);

        // 7. If confirmed, check if we can promote someone from waitlist
        if (status == RegistrationStatus.CONFIRMED) {
            promoteFromWaitlist(section);
        }

        return registration;
    }

    /**
     * Validates that the student has completed all prerequisites for the course.
     */
    private void validatePrerequisites(User student, Course course) {
        List<Course> prerequisites = course.getPrerequisites();
        if (prerequisites == null || prerequisites.isEmpty()) {
            return;
        }

        // Get all student's confirmed registrations
        List<Registration> studentRegistrations = registrationRepository.findByStudentAndStatus(
                student, RegistrationStatus.CONFIRMED);

        List<Long> completedCourseIds = studentRegistrations.stream()
                .map(r -> r.getSection().getCourse().getId())
                .toList();

        List<String> unmetPrereqs = new ArrayList<>();
        for (Course prereq : prerequisites) {
            if (!completedCourseIds.contains(prereq.getId())) {
                unmetPrereqs.add(prereq.getCode());
            }
        }

        if (!unmetPrereqs.isEmpty()) {
            throw new IllegalStateException("Missing prerequisites: " + String.join(", ", unmetPrereqs));
        }
    }

    /**
     * Checks if the new section conflicts with any existing confirmed sections.
     */
    private void checkScheduleConflict(List<Registration> currentSchedule, Section newSection) {
        for (Registration reg : currentSchedule) {
            Section existing = reg.getSection();

            // Check same day and time overlap
            if (existing.getDayOfWeek() == newSection.getDayOfWeek()) {
                LocalTime existingStart = existing.getStartTime();
                LocalTime existingEnd = existing.getEndTime();
                LocalTime newStart = newSection.getStartTime();
                LocalTime newEnd = newSection.getEndTime();

                // Check for overlap
                if (!(newEnd.isBefore(existingStart) || newStart.isAfter(existingEnd))) {
                    throw new IllegalStateException("Schedule conflict with " +
                            existing.getCourse().getCode() + " on " + existing.getDayOfWeek());
                }
            }
        }
    }

    /**
     * Promotes the first waitlisted student to confirmed if capacity becomes available.
     */
    private void promoteFromWaitlist(Section section) {
        List<Registration> waitlisted = registrationRepository
                .findWaitlistedBySectionOrderByTimestamp(section);

        if (waitlisted.isEmpty()) {
            return;
        }

        long currentConfirmed = registrationRepository.countConfirmedBySection(section);
        int capacity = section.getCourse().getCapacity();

        // Promote students while we have capacity
        for (Registration waitlistedReg : waitlisted) {
            if (currentConfirmed < capacity) {
                waitlistedReg.setStatus(RegistrationStatus.CONFIRMED);
                waitlistedReg.setTimestamp(LocalDateTime.now());
                registrationRepository.save(waitlistedReg);

                // Update seats
                section.setSeatsAvailable(section.getSeatsAvailable() - 1);

                // Publish event for promotion
                eventPublisher.publishEvent(new RegistrationEvent(this,
                        RegistrationEventType.PROMOTED_FROM_WAITLIST,
                        waitlistedReg.getStudent(), section, RegistrationStatus.CONFIRMED));

                currentConfirmed++;
                log.info("Promoted student {} from waitlist to confirmed for section {}",
                        waitlistedReg.getStudent().getId(), section.getId());
            } else {
                break;
            }
        }

        sectionRepository.save(section);
    }

    /**
     * Drops a registration (student-initiated cancellation)
     */
    @Transactional
    public void dropRegistration(Long registrationId, Long studentId) {
        Long sectionId = registrationRepository.findSectionId(registrationId)
                .orElseThrow(() -> new IllegalArgumentException("Registration not found"));
        Section section = sectionRepository.findByIdWithLock(sectionId)
                .orElseThrow(() -> new IllegalArgumentException("Section not found"));
        Registration registration = registrationRepository.findById(registrationId)
                .orElseThrow(() -> new IllegalArgumentException("Registration not found"));

        if (!registration.getStudent().getId().equals(studentId)) {
            throw new IllegalArgumentException("Not authorized to drop this registration");
        }

        if (registration.getStatus() == RegistrationStatus.CANCELLED) {
            throw new IllegalStateException("Registration already cancelled");
        }

        boolean freedSeat = registration.getStatus() == RegistrationStatus.CONFIRMED;
        registration.setStatus(RegistrationStatus.CANCELLED);
        registrationRepository.save(registration);
        if (freedSeat) {
            section.setSeatsAvailable(section.getSeatsAvailable() + 1);
            promoteFromWaitlist(section);
        }

        eventPublisher.publishEvent(new ReceiptRequested(registration.getId(), sectionId,
                "drop", section.getCourse().getCode(), RegistrationStatus.CANCELLED.name()));
    }

    /**
     * Gets all registrations for a student
     */
    public List<Registration> getStudentRegistrations(Long studentId) {
        User student = userRepository.findById(studentId)
                .orElseThrow(() -> new IllegalArgumentException("Student not found"));
        return registrationRepository.findByStudent(student);
    }

    /**
     * Gets confirmed registrations for a student in a specific term
     */
    public List<Registration> getStudentSchedule(Long studentId, String term) {
        User student = userRepository.findById(studentId)
                .orElseThrow(() -> new IllegalArgumentException("Student not found"));
        return registrationRepository.findConfirmedByStudentAndTerm(student, term);
    }

    /**
     * Gets all sections for a term
     */
    public List<Section> getSectionsByTerm(String term) {
        return sectionRepository.findByTermWithCourse(term);
    }

    /**
     * Gets all available courses
     */
    public List<Course> getAllCourses() {
        return courseRepository.findAll();
    }

    /**
     * Gets section by ID
     */
    public Section getSectionById(Long sectionId) {
        return sectionRepository.findByIdWithCourse(sectionId)
                .orElseThrow(() -> new IllegalArgumentException("Section not found"));
    }
}
