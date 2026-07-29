package com.nasr.controller.web;

import com.nasr.model.Course;
import com.nasr.model.Section;
import com.nasr.service.CourseManagementService;
import lombok.Data;
import lombok.RequiredArgsConstructor;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.*;

import java.time.DayOfWeek;
import java.time.LocalTime;
import java.util.List;

@Controller
@RequestMapping("/registrar")
@PreAuthorize("hasRole('REGISTRAR')")
@RequiredArgsConstructor
public class RegistrarController {

    private final CourseManagementService courseManagementService;

    @GetMapping
    public String dashboard(Model model) {
        model.addAttribute("courses", courseManagementService.getAllCourses());
        model.addAttribute("sections", courseManagementService.getAllSections());
        return "registrar/dashboard";
    }

    @GetMapping("/courses")
    public String manageCourses(Model model) {
        model.addAttribute("courses", courseManagementService.getAllCourses());
        return "registrar/courses";
    }

    @GetMapping("/courses/new")
    public String newCourseForm(Model model) {
        model.addAttribute("courseForm", new CourseForm());
        model.addAttribute("availableCourses", courseManagementService.getAllCourses());
        return "registrar/course-form";
    }

    @PostMapping("/courses")
    public String createCourse(@ModelAttribute CourseForm form, Model model) {
        try {
            Course course = courseManagementService.createCourse(
                    form.getCode(),
                    form.getTitle(),
                    form.getCredits(),
                    form.getCapacity(),
                    form.getPrerequisiteIds()
            );
            return "redirect:/registrar/courses?success";
        } catch (Exception e) {
            model.addAttribute("error", e.getMessage());
            model.addAttribute("courseForm", form);
            model.addAttribute("availableCourses", courseManagementService.getAllCourses());
            return "registrar/course-form";
        }
    }

    @GetMapping("/courses/{id}/edit")
    public String editCourseForm(@PathVariable Long id, Model model) {
        try {
            Course course = courseManagementService.getCourse(id);
            CourseForm form = new CourseForm();
            form.setCode(course.getCode());
            form.setTitle(course.getTitle());
            form.setCredits(course.getCredits());
            form.setCapacity(course.getCapacity());
            model.addAttribute("courseForm", form);
            model.addAttribute("courseId", id);
            model.addAttribute("availableCourses", courseManagementService.getAllCourses());
            return "registrar/course-form";
        } catch (Exception e) {
            return "redirect:/registrar/courses?error";
        }
    }

    @PostMapping("/courses/{id}")
    public String updateCourse(@PathVariable Long id, @ModelAttribute CourseForm form, Model model) {
        try {
            courseManagementService.updateCourse(id, form.getTitle(), form.getCredits(), form.getCapacity());
            return "redirect:/registrar/courses?success";
        } catch (Exception e) {
            model.addAttribute("error", e.getMessage());
            model.addAttribute("courseForm", form);
            model.addAttribute("courseId", id);
            return "registrar/course-form";
        }
    }

    @PostMapping("/courses/{id}/delete")
    public String deleteCourse(@PathVariable Long id) {
        try {
            courseManagementService.deleteCourse(id);
            return "redirect:/registrar/courses?deleted";
        } catch (Exception e) {
            return "redirect:/registrar/courses?error";
        }
    }

    @GetMapping("/sections")
    public String manageSections(Model model) {
        model.addAttribute("sections", courseManagementService.getAllSections());
        model.addAttribute("courses", courseManagementService.getAllCourses());
        return "registrar/sections";
    }

    @GetMapping("/sections/new")
    public String newSectionForm(Model model) {
        model.addAttribute("sectionForm", new SectionForm());
        model.addAttribute("courses", courseManagementService.getAllCourses());
        return "registrar/section-form";
    }

    @PostMapping("/sections")
    public String createSection(@ModelAttribute SectionForm form, Model model) {
        try {
            courseManagementService.createSection(
                    form.getCourseId(),
                    form.getTerm(),
                    form.getDayOfWeek(),
                    form.getStartTime(),
                    form.getEndTime()
            );
            return "redirect:/registrar/sections?success";
        } catch (Exception e) {
            model.addAttribute("error", e.getMessage());
            model.addAttribute("sectionForm", form);
            model.addAttribute("courses", courseManagementService.getAllCourses());
            return "registrar/section-form";
        }
    }

    @GetMapping("/sections/{id}/edit")
    public String editSectionForm(@PathVariable Long id, Model model) {
        try {
            Section section = courseManagementService.getSection(id);
            SectionForm form = new SectionForm();
            form.setCourseId(section.getCourse().getId());
            form.setTerm(section.getTerm());
            form.setDayOfWeek(section.getDayOfWeek());
            form.setStartTime(section.getStartTime());
            form.setEndTime(section.getEndTime());
            model.addAttribute("sectionForm", form);
            model.addAttribute("sectionId", id);
            model.addAttribute("courses", courseManagementService.getAllCourses());
            return "registrar/section-form";
        } catch (Exception e) {
            return "redirect:/registrar/sections?error";
        }
    }

    @PostMapping("/sections/{id}")
    public String updateSection(@PathVariable Long id, @ModelAttribute SectionForm form, Model model) {
        try {
            courseManagementService.updateSection(id, form.getTerm(), form.getDayOfWeek(),
                    form.getStartTime(), form.getEndTime());
            return "redirect:/registrar/sections?success";
        } catch (Exception e) {
            model.addAttribute("error", e.getMessage());
            model.addAttribute("sectionForm", form);
            model.addAttribute("sectionId", id);
            model.addAttribute("courses", courseManagementService.getAllCourses());
            return "registrar/section-form";
        }
    }

    @PostMapping("/sections/{id}/delete")
    public String deleteSection(@PathVariable Long id) {
        try {
            courseManagementService.deleteSection(id);
            return "redirect:/registrar/sections?deleted";
        } catch (Exception e) {
            return "redirect:/registrar/sections?error";
        }
    }

    @Data
    public static class CourseForm {
        private String code;
        private String title;
        private int credits;
        private int capacity;
        private List<Long> prerequisiteIds;
    }

    @Data
    public static class SectionForm {
        private Long courseId;
        private String term;
        private DayOfWeek dayOfWeek;
        @DateTimeFormat(iso = DateTimeFormat.ISO.TIME)
        private LocalTime startTime;
        @DateTimeFormat(iso = DateTimeFormat.ISO.TIME)
        private LocalTime endTime;
    }
}
