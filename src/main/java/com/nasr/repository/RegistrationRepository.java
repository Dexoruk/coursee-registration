package com.nasr.repository;

import com.nasr.model.Registration;
import com.nasr.model.RegistrationStatus;
import com.nasr.model.User;
import com.nasr.model.Section;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.stereotype.Repository;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;

@Repository
public interface RegistrationRepository extends JpaRepository<Registration, Long> {

    List<Registration> findByStudent(User student);

    @Query("""
        SELECT r FROM Registration r JOIN FETCH r.section s JOIN FETCH s.course
        WHERE r.student = :student AND r.status IN ('CONFIRMED', 'WAITLISTED')
        """)
    List<Registration> activeForStudent(User student);

    boolean existsByIdAndStudentEmail(long id, String studentEmail);

    @Query("SELECT r.section.id FROM Registration r WHERE r.id = :registrationId")
    Optional<Long> findSectionId(long registrationId);

    List<Registration> findByStudentAndStatus(User student, RegistrationStatus status);

    List<Registration> findBySection(Section section);

    List<Registration> findBySectionAndStatus(Section section, RegistrationStatus status);

    @Query("SELECT r FROM Registration r WHERE r.student = :student AND r.section.term = :term")
    List<Registration> findByStudentAndTerm(User student, String term);

    @Query("SELECT r FROM Registration r JOIN FETCH r.section s JOIN FETCH s.course WHERE r.student = :student AND r.status = 'CONFIRMED' AND s.term = :term")
    List<Registration> findConfirmedByStudentAndTerm(User student, String term);

    Optional<Registration> findByStudentAndSection(User student, Section section);

    boolean existsByStudentAndSectionAndStatusIn(User student, Section section, List<RegistrationStatus> statuses);

    @Query("SELECT COUNT(r) FROM Registration r WHERE r.section = :section AND r.status = 'CONFIRMED'")
    long countConfirmedBySection(Section section);

    @Query("SELECT r FROM Registration r WHERE r.section = :section AND r.status = 'WAITLISTED' ORDER BY r.timestamp ASC")
    List<Registration> findWaitlistedBySectionOrderByTimestamp(Section section);
}
