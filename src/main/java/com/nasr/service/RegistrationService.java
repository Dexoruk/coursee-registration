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
     * Confirms a seat in one transaction. Lock the student before the section so
     * simultaneous requests from the same student see each other's schedule changes.
     */
    @Transactional
    public Registration registerStudent(Long studentId, Long sectionId) {
        User student = userRepository.findByIdWithLock(studentId)
                .orElseThrow(() -> new IllegalArgumentException("Student not found"));
        Section section = sectionRepository.findByIdWithLock(sectionId)
                .orElseThrow(() -> new IllegalArgumentException("Section not found"));

        return registerLocked(student, section, activeFor(student));
    }

    List<Registration> activeFor(User student) {
        return registrationRepository.activeForStudent(student);
    }

    Registration registerLocked(User student, Section section, List<Registration> active) {
        if (section.isConsentRequired()) {
            throw new ConsentRequiredException();
        }
        validatePrerequisites(active, section.getCourse());

        Long courseId = section.getCourse().getId();
        if (active.stream().anyMatch(r -> r.getSection().getCourse().getId().equals(courseId))) {
            throw new RegistrationEligibilityException("Already registered or waitlisted for this course");
        }
        checkScheduleConflict(active, section);

        if (section.getSeatsAvailable() <= 0) {
            throw new SectionFullException();
        }

        section.setSeatsAvailable(section.getSeatsAvailable() - 1);
        Registration registration = registrationRepository.save(Registration.builder()
                .student(student)
                .section(section)
                .status(RegistrationStatus.CONFIRMED)
                .timestamp(LocalDateTime.now())
                .build());

        eventPublisher.publishEvent(new ReceiptRequested(registration.getId(), section.getId(),
                "register", section.getCourse().getCode(), RegistrationStatus.CONFIRMED.name()));
        eventPublisher.publishEvent(new RegistrationEvent(this, RegistrationEventType.REGISTRATION_CONFIRMED,
                student, section, RegistrationStatus.CONFIRMED));

        log.info("Registration confirmed: id={}", registration.getId());
        return registration;
    }

    /**
     * Validates that the student has completed all prerequisites for the course.
     */
    private void validatePrerequisites(List<Registration> active, Course course) {
        List<Course> prerequisites = course.getPrerequisites();
        if (prerequisites == null || prerequisites.isEmpty()) {
            return;
        }

        List<Long> completedCourseIds = active.stream()
                .filter(r -> r.getStatus() == RegistrationStatus.CONFIRMED)
                .map(r -> r.getSection().getCourse().getId())
                .toList();

        List<String> unmetPrereqs = new ArrayList<>();
        for (Course prereq : prerequisites) {
            if (!completedCourseIds.contains(prereq.getId())) {
                unmetPrereqs.add(prereq.getCode());
            }
        }

        if (!unmetPrereqs.isEmpty()) {
            throw new RegistrationEligibilityException("Missing prerequisites: " + String.join(", ", unmetPrereqs));
        }
    }

    /**
     * Checks if the new section conflicts with any existing confirmed sections.
     */
    private void checkScheduleConflict(List<Registration> currentSchedule, Section newSection) {
        for (Registration reg : currentSchedule) {
            Section existing = reg.getSection();

            // Check same day and time overlap
            if (reg.getStatus() == RegistrationStatus.CONFIRMED
                    && existing.getTerm().equals(newSection.getTerm())
                    && existing.getDayOfWeek() == newSection.getDayOfWeek()) {
                LocalTime existingStart = existing.getStartTime();
                LocalTime existingEnd = existing.getEndTime();
                LocalTime newStart = newSection.getStartTime();
                LocalTime newEnd = newSection.getEndTime();

                // Check for overlap
                if (newStart.isBefore(existingEnd) && existingStart.isBefore(newEnd)) {
                    throw new RegistrationEligibilityException("Schedule conflict with " +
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
        userRepository.findByIdWithLock(studentId)
                .orElseThrow(() -> new IllegalArgumentException("Student not found"));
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
        return getStudentSchedule(student, term);
    }

    public List<Registration> getStudentSchedule(User student, String term) {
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
    public List<Section> getEngineeringCatalog() {
        return sectionRepository.firstSections(QuickAddService.TERM);
    }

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
