package com.nasr.service;

import com.nasr.model.Course;
import com.nasr.model.Section;
import com.nasr.repository.CourseRepository;
import com.nasr.repository.SectionRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.DayOfWeek;
import java.time.LocalTime;
import java.util.List;

@Service
@RequiredArgsConstructor
public class CourseManagementService {

    private final CourseRepository courseRepository;
    private final SectionRepository sectionRepository;

    @Transactional
    public Course createCourse(String code, String title, int credits, int capacity, List<Long> prerequisiteIds) {
        if (courseRepository.findByCode(code).isPresent()) {
            throw new IllegalArgumentException("Course code already exists: " + code);
        }

        Course course = Course.builder()
                .code(code)
                .title(title)
                .credits(credits)
                .capacity(capacity)
                .build();

        if (prerequisiteIds != null && !prerequisiteIds.isEmpty()) {
            List<Course> prerequisites = courseRepository.findAllById(prerequisiteIds);
            course.setPrerequisites(prerequisites);
        }

        return courseRepository.save(course);
    }

    @Transactional
    public Section createSection(Long courseId, String term, DayOfWeek dayOfWeek,
                                  LocalTime startTime, LocalTime endTime) {
        Course course = courseRepository.findById(courseId)
                .orElseThrow(() -> new IllegalArgumentException("Course not found"));

        Section section = Section.builder()
                .course(course)
                .term(term)
                .seatsAvailable(course.getCapacity())
                .dayOfWeek(dayOfWeek)
                .startTime(startTime)
                .endTime(endTime)
                .build();

        return sectionRepository.save(section);
    }

    @Transactional
    public Course updateCourse(Long courseId, String title, int credits, int capacity) {
        Course course = courseRepository.findById(courseId)
                .orElseThrow(() -> new IllegalArgumentException("Course not found"));

        if (title != null) course.setTitle(title);
        if (credits > 0) course.setCredits(credits);
        if (capacity > 0) course.setCapacity(capacity);

        return courseRepository.save(course);
    }

    @Transactional
    public Section updateSection(Long sectionId, String term, DayOfWeek dayOfWeek,
                                  LocalTime startTime, LocalTime endTime) {
        Section section = sectionRepository.findById(sectionId)
                .orElseThrow(() -> new IllegalArgumentException("Section not found"));

        if (term != null) section.setTerm(term);
        if (dayOfWeek != null) section.setDayOfWeek(dayOfWeek);
        if (startTime != null) section.setStartTime(startTime);
        if (endTime != null) section.setEndTime(endTime);

        return sectionRepository.save(section);
    }

    @Transactional
    public void deleteCourse(Long courseId) {
        Course course = courseRepository.findById(courseId)
                .orElseThrow(() -> new IllegalArgumentException("Course not found"));
        courseRepository.delete(course);
    }

    @Transactional
    public void deleteSection(Long sectionId) {
        Section section = sectionRepository.findById(sectionId)
                .orElseThrow(() -> new IllegalArgumentException("Section not found"));
        sectionRepository.delete(section);
    }

    public Course getCourse(Long courseId) {
        return courseRepository.findByIdWithPrerequisites(courseId)
                .orElseThrow(() -> new IllegalArgumentException("Course not found"));
    }

    public Section getSection(Long sectionId) {
        return sectionRepository.findByIdWithCourse(sectionId)
                .orElseThrow(() -> new IllegalArgumentException("Section not found"));
    }

    public List<Course> getAllCourses() {
        return courseRepository.findAll();
    }

    public List<Section> getAllSections() {
        return sectionRepository.findAll();
    }

    public List<Section> getSectionsByTerm(String term) {
        return sectionRepository.findByTerm(term);
    }

    public List<String> getAvailableTerms() {
        return sectionRepository.findAll().stream()
                .map(Section::getTerm)
                .distinct()
                .sorted()
                .toList();
    }
}
