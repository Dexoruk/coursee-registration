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

    List<Section> findByTerm(String term);

    @Query("SELECT s FROM Section s WHERE s.course.id = :courseId AND s.term = :term")
    List<Section> findByCourseIdAndTerm(Long courseId, String term);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT s FROM Section s WHERE s.id = :id")
    Optional<Section> findByIdWithLock(Long id);

    @Query("SELECT s FROM Section s JOIN FETCH s.course WHERE s.id = :id")
    Optional<Section> findByIdWithCourse(Long id);

    @Query("SELECT s FROM Section s JOIN FETCH s.course c WHERE s.term = :term")
    List<Section> findByTermWithCourse(String term);
}
