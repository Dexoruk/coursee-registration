package com.nasr.controller.web;

import com.nasr.model.UserRole;
import com.nasr.service.UserService;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.*;

@Controller
@Profile("preview")
@RequiredArgsConstructor
public class PreviewController {
  private final UserService users;

  private final com.nasr.repository.WindowRepository windows;

  @PostMapping("/preview/countdown")
  public String countdown() {
    windows.save(
        new com.nasr.model.RegistrationWindow(
            1, java.time.Instant.now().plusSeconds(30).getEpochSecond()));
    return "redirect:/";
  }

  @PostMapping("/preview/student")
  public String enter(HttpServletRequest request) throws ServletException {
    if (request.getUserPrincipal() == null) {
      String email = UUID.randomUUID() + "@preview.invalid";
      String pass = UUID.randomUUID().toString();
      users.createUser("Demo Student", email, pass, UserRole.STUDENT);
      request.login(email, pass);
    }
    return "redirect:/";
  }
}
