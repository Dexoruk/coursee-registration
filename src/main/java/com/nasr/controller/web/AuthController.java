package com.nasr.controller.web;

import com.nasr.model.User;
import com.nasr.model.UserRole;
import com.nasr.service.UserService;
import jakarta.validation.Valid;
import lombok.Data;
import lombok.RequiredArgsConstructor;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.PostMapping;

@Controller
@RequiredArgsConstructor
public class AuthController {

    private final UserService userService;

    @GetMapping("/login")
    public String loginPage(Authentication authentication, Model model) {
        if (authentication != null && authentication.isAuthenticated()) {
            return "redirect:/";
        }
        model.addAttribute("error", false);
        model.addAttribute("logout", false);
        return "login";
    }

    @GetMapping("/register")
    public String registerPage(Authentication authentication, Model model) {
        if (authentication != null && authentication.isAuthenticated()) {
            return "redirect:/";
        }
        model.addAttribute("registerRequest", new RegisterRequest());
        return "register";
    }

    @PostMapping("/register")
    public String register(@ModelAttribute @Valid RegisterRequest request, BindingResult result, Model model) {
        if (result.hasErrors()) {
            return "register";
        }

        if (userService.existsByEmail(request.getEmail())) {
            result.rejectValue("email", "error.email", "Email already exists");
            return "register";
        }

        try {
            userService.createUser(request.getName(), request.getEmail(), request.getPassword(), UserRole.STUDENT);
            return "redirect:/login?registered=true";
        } catch (Exception e) {
            model.addAttribute("error", e.getMessage());
            return "register";
        }
    }

    @org.springframework.beans.factory.annotation.Value("${spring.profiles.active:}")
    private String profiles;

    @GetMapping("/")
    public String home(Authentication authentication, Model model) {
        if (authentication != null) {
            var user = userService.findByEmail(authentication.getName());
            model.addAttribute("name", user.getName());
            model.addAttribute("studentId", user.getId());
            model.addAttribute("registrar", user.getRole() == com.nasr.model.UserRole.REGISTRAR);
        }
        model.addAttribute("preview", java.util.Arrays.asList(profiles.split(",")).contains("preview"));
        return "index";
    }

    @Data
    public static class RegisterRequest {
        private String name;
        private String email;
        private String password;
    }
}
