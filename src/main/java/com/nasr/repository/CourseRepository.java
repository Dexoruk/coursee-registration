package com.nasr.repository;

import com.nasr.model.Course;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.stereotype.Repository;
import java.util.Optional;
import java.util.List;

@Repository
public interface CourseRepository extends JpaRepository<Course, Long> {
    Optional<Course> findByCode(String code);
    List<Course> findByCodeContainingIgnoreCase(String code);

    @Query("SELECT DISTINCT c FROM Course c LEFT JOIN FETCH c.prerequisites WHERE c.code IN :codes")
    List<Course> withPrerequisitesForCodes(List<String> codes);

    @Query("SELECT c FROM Course c LEFT JOIN FETCH c.prerequisites WHERE c.id = :id")
    Optional<Course> findByIdWithPrerequisites(Long id);
}
