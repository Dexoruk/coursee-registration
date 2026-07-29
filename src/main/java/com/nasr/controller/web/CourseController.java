package com.nasr.controller.web;

import com.nasr.model.*;
import com.nasr.repository.UserRepository;
import com.nasr.service.RegistrationService;
import lombok.Data;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.*;

import java.util.List;

@Controller
@RequiredArgsConstructor
public class CourseController {

    private final RegistrationService registrationService;
    private final UserRepository userRepository;

    @GetMapping("/courses")
    public String courses(Model model, @RequestParam(required = false) String term) {
        String selectedTerm = term != null ? term : "Spring 2026";
        List<Section> sections = registrationService.getSectionsByTerm(selectedTerm);

        model.addAttribute("sections", sections);
        model.addAttribute("selectedTerm", selectedTerm);
        model.addAttribute("availableTerms", List.of("Fall 2025", "Spring 2026", "Summer 2026"));

        return "courses";
    }

    @GetMapping("/courses/{id}")
    public String courseDetail(@PathVariable Long id, Model model) {
        List<Course> courses = registrationService.getAllCourses();
        Course course = courses.stream()
                .filter(c -> c.getId().equals(id))
                .findFirst()
                .orElse(null);

        if (course == null) {
            return "redirect:/courses";
        }

        model.addAttribute("course", course);
        return "course-detail";
    }

    @GetMapping("/my-courses")
    public String myCourses(Authentication authentication, Model model, @RequestParam(required = false) String term) {
        User user = userRepository.findByEmail(authentication.getName())
                .orElseThrow(() -> new RuntimeException("User not found"));

        String selectedTerm = term != null ? term : "Spring 2026";
        List<Registration> registrations = registrationService.getStudentSchedule(user.getId(), selectedTerm);

        model.addAttribute("registrations", registrations);
        model.addAttribute("selectedTerm", selectedTerm);
        model.addAttribute("availableTerms", List.of("Fall 2025", "Spring 2026", "Summer 2026"));

        return "my-courses";
    }

    @PostMapping("/register")
    public String register(@ModelAttribute RegisterForSection request, Authentication authentication, Model model) {
        User user = userRepository.findByEmail(authentication.getName())
                .orElseThrow(() -> new RuntimeException("User not found"));

        try {
            Registration registration = registrationService.registerStudent(user.getId(), request.getSectionId());
            if (registration.getStatus() == RegistrationStatus.CONFIRMED) {
                model.addAttribute("success", "Successfully registered for " + registration.getSection().getCourse().getCode());
            } else {
                model.addAttribute("warning", "Section is full. You've been added to the waitlist.");
            }
        } catch (Exception e) {
            model.addAttribute("error", e.getMessage());
        }

        return "redirect:/courses?error";
    }

    @PostMapping("/drop")
    public String drop(@ModelAttribute DropRequest request, Authentication authentication, Model model) {
        User user = userRepository.findByEmail(authentication.getName())
                .orElseThrow(() -> new RuntimeException("User not found"));

        try {
            registrationService.dropRegistration(request.getRegistrationId(), user.getId());
            model.addAttribute("success", "Successfully dropped the course.");
        } catch (Exception e) {
            model.addAttribute("error", e.getMessage());
        }

        return "redirect:/my-courses";
    }

    @Data
    public static class RegisterForSection {
        private Long sectionId;
    }

    @Data
    public static class DropRequest {
        private Long registrationId;
    }
}
