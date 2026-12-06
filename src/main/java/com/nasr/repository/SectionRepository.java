package com.nasr.repository;

import com.nasr.model.Section;
import com.nasr.model.RegistrationStatus;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.stereotype.Repository;
import jakarta.persistence.LockModeType;
import java.util.List;
import java.util.Optional;

@Repository
public interface SectionRepository extends JpaRepository<Section, Long> {

    @Query("SELECT s.id FROM Section s WHERE s.term = :term AND s.course.code = :code AND s.sectionNumber = :number")
    Optional<Long> lookup(String term, String code, int number);

    record ChoiceId(String course, int number, Long id, int seats, boolean consent) {}

    @Query("""
        SELECT new com.nasr.repository.SectionRepository$ChoiceId(s.course.code, s.sectionNumber, s.id, s.seatsAvailable, s.consentRequired)
        FROM Section s WHERE s.term = :term AND s.course.code IN :codes AND s.sectionNumber IN :numbers
        """)
    List<ChoiceId> lookupChoices(String term, List<String> codes, List<Integer> numbers);

    @Lock(LockModeType.PESSIMISTIC_READ)
    @Query("SELECT s FROM Section s WHERE s.id = :id AND (s.seatsAvailable <= 0 OR s.consentRequired = true)")
    Optional<Section> lockUnallocatableForRead(Long id);

    List<Section> findByTerm(String term);

    @Query("SELECT s FROM Section s WHERE s.course.id = :courseId AND s.term = :term")
    List<Section> findByCourseIdAndTerm(Long courseId, String term);

    @Query("SELECT s FROM Section s JOIN FETCH s.course c WHERE s.term = :term AND s.sectionNumber = 1 ORDER BY c.code")
    List<Section> firstSections(String term);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT s FROM Section s WHERE s.id = :id")
    Optional<Section> findByIdWithLock(Long id);

    @Query("SELECT s FROM Section s JOIN FETCH s.course WHERE s.id = :id")
    Optional<Section> findByIdWithCourse(Long id);

    @Query("SELECT s FROM Section s JOIN FETCH s.course c WHERE s.term = :term")
    List<Section> findByTermWithCourse(String term);
}
