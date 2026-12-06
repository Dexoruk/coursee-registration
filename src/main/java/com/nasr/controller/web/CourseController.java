package com.nasr.controller.web;

import com.nasr.model.*;
import com.nasr.repository.UserRepository;
import com.nasr.service.RegistrationService;
import com.nasr.service.QuickAddService;
import lombok.Data;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

import java.util.List;

@Controller
@RequiredArgsConstructor
public class CourseController {

    private final RegistrationService registrationService;
    private final UserRepository userRepository;

    @Value("${course.receipts.enabled:false}")
    private boolean receiptsEnabled;

    @GetMapping("/courses")
    public String courses(Model model, Authentication authentication, @RequestParam(required = false) String term) {
        if (term == null || term.equals(QuickAddService.TERM)) {
            var student = userRepository.findByEmail(authentication.getName()).orElseThrow();
            model.addAttribute("studentId", student.getId());
            model.addAttribute("schedule", registrationService.getStudentSchedule(student.getId(), QuickAddService.TERM));
            return "preparation";
        }
        String selectedTerm = term != null ? term : "Spring 2026";
        List<Section> sections = registrationService.getSectionsByTerm(selectedTerm);

        model.addAttribute("sections", sections);
        model.addAttribute("selectedTerm", selectedTerm);
        model.addAttribute("availableTerms", List.of(QuickAddService.TERM, "Fall 2025", "Spring 2026", "Summer 2026"));

        return "courses";
    }

    @GetMapping("/courses/catalogue")
    public String catalogue(Model model) {
        model.addAttribute("catalog", registrationService.getEngineeringCatalog());
        return "engineering-catalogue";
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

        String selectedTerm = term != null ? term : QuickAddService.TERM;
        List<Registration> registrations = registrationService.getStudentSchedule(user.getId(), selectedTerm);

        model.addAttribute("registrations", registrations);
        if (receiptsEnabled) {
            model.addAttribute("receiptRegistrations", registrationService.getStudentRegistrations(user.getId())
                    .stream().filter(item -> selectedTerm.equals(item.getSection().getTerm())).toList());
        }
        model.addAttribute("selectedTerm", selectedTerm);
        model.addAttribute("availableTerms", List.of(QuickAddService.TERM, "Fall 2025", "Spring 2026", "Summer 2026"));

        return "my-courses";
    }

    @PostMapping("/courses/register")
    @PreAuthorize("hasRole('STUDENT')")
    public String register(@ModelAttribute RegisterForSection request, Authentication authentication, RedirectAttributes flash) {
        User user = userRepository.findByEmail(authentication.getName())
                .orElseThrow(() -> new RuntimeException("User not found"));

        if (request.getTerm() != null && !request.getTerm().isBlank()) {
            flash.addAttribute("term", request.getTerm());
        }

        try {
            Registration registration = registrationService.registerStudent(user.getId(), request.getSectionId());
            flash.addFlashAttribute("success", "Successfully registered for " + registration.getSection().getCourse().getCode());
        } catch (IllegalStateException | IllegalArgumentException e) {
            flash.addFlashAttribute("error", e.getMessage());
        }

        return "redirect:/courses";
    }

    @PostMapping("/drop")
    @PreAuthorize("hasRole('STUDENT')")
    public String drop(@ModelAttribute DropRequest request, Authentication authentication, RedirectAttributes flash) {
        User user = userRepository.findByEmail(authentication.getName())
                .orElseThrow(() -> new RuntimeException("User not found"));

        try {
            registrationService.dropRegistration(request.getRegistrationId(), user.getId());
            flash.addFlashAttribute("success", "Successfully dropped the course.");
        } catch (Exception e) {
            flash.addFlashAttribute("error", e.getMessage());
        }

        return "redirect:/my-courses";
    }

    @Data
    public static class RegisterForSection {
        private Long sectionId;
        private String term;
    }

    @Data
    public static class DropRequest {
        private Long registrationId;
    }
}
