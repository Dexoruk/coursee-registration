package com.nasr.controller.api;

import com.nasr.model.Course;
import com.nasr.model.Registration;
import com.nasr.model.Section;
import com.nasr.model.User;
import com.nasr.repository.UserRepository;
import com.nasr.service.RegistrationService;
import com.nasr.service.SectionFullException;
import lombok.Data;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
@RequiredArgsConstructor
public class CourseApiController {

    private final RegistrationService registrationService;
    private final UserRepository userRepository;

    @GetMapping("/courses")
    public ResponseEntity<List<Course>> getAllCourses() {
        return ResponseEntity.ok(registrationService.getAllCourses());
    }

    @GetMapping("/sections")
    public ResponseEntity<List<Section>> getSections(@RequestParam(required = false) String term) {
        if (term != null && !term.isEmpty()) {
            return ResponseEntity.ok(registrationService.getSectionsByTerm(term));
        }
        return ResponseEntity.ok(registrationService.getSectionsByTerm("Spring 2026"));
    }

    @GetMapping("/courses/{id}")
    public ResponseEntity<Course> getCourse(@PathVariable Long id) {
        return registrationService.getAllCourses().stream()
                .filter(c -> c.getId().equals(id))
                .findFirst()
                .map(ResponseEntity::ok)
                .orElse(ResponseEntity.notFound().build());
    }

    @GetMapping("/sections/{id}")
    public ResponseEntity<Section> getSection(@PathVariable Long id) {
        try {
            Section section = registrationService.getSectionById(id);
            return ResponseEntity.ok(section);
        } catch (Exception e) {
            return ResponseEntity.notFound().build();
        }
    }

    @PostMapping("/register")
    @PreAuthorize("hasRole('STUDENT')")
    public ResponseEntity<?> register(@RequestBody RegisterRequest request, Authentication authentication) {
        try {
            User user = userRepository.findByEmail(authentication.getName())
                    .orElseThrow(() -> new RuntimeException("User not found"));

            Registration registration = registrationService.registerStudent(user.getId(), request.getSectionId());

            return ResponseEntity.ok(Map.of(
                    "id", registration.getId(),
                    "status", registration.getStatus().name(),
                    "message", "Registration successful"
            ));
        } catch (SectionFullException full) {
            return ResponseEntity.status(HttpStatus.CONFLICT)
                    .body(Map.of("code", "SECTION_FULL", "error", full.getMessage()));
        } catch (IllegalStateException | IllegalArgumentException e) {
            return ResponseEntity.badRequest().body(Map.of("error", e.getMessage()));
        }
    }

    @DeleteMapping("/registrations/{id}")
    @PreAuthorize("hasRole('STUDENT')")
    public ResponseEntity<?> drop(@PathVariable Long id, Authentication authentication) {
        try {
            User user = userRepository.findByEmail(authentication.getName())
                    .orElseThrow(() -> new RuntimeException("User not found"));

            registrationService.dropRegistration(id, user.getId());
            return ResponseEntity.ok(Map.of("message", "Registration dropped successfully"));
        } catch (Exception e) {
            return ResponseEntity.badRequest().body(Map.of("error", e.getMessage()));
        }
    }

    @GetMapping("/my-registrations")
    @PreAuthorize("hasRole('STUDENT')")
    public ResponseEntity<List<Registration>> getMyRegistrations(Authentication authentication) {
        User user = userRepository.findByEmail(authentication.getName())
                .orElseThrow(() -> new RuntimeException("User not found"));
        return ResponseEntity.ok(registrationService.getStudentRegistrations(user.getId()));
    }

    @GetMapping("/my-schedule")
    @PreAuthorize("hasRole('STUDENT')")
    public ResponseEntity<List<Registration>> getMySchedule(
            @RequestParam(required = false) String term,
            Authentication authentication) {
        User user = userRepository.findByEmail(authentication.getName())
                .orElseThrow(() -> new RuntimeException("User not found"));
        String scheduleTerm = term != null ? term : "Spring 2026";
        return ResponseEntity.ok(registrationService.getStudentSchedule(user.getId(), scheduleTerm));
    }

    @GetMapping("/terms")
    public ResponseEntity<List<String>> getTerms() {
        return ResponseEntity.ok(List.of("Fall 2025", "Spring 2026", "Summer 2026"));
    }

    @Data
    public static class RegisterRequest {
        private Long sectionId;
    }
}
