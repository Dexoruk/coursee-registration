package com.nasr.controller.web;

import com.nasr.service.OpeningWindow;
import java.time.Instant;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.*;

@Controller
@RequiredArgsConstructor
@RequestMapping("/registrar/opening")
public class OpeningController {
  private final OpeningWindow window;

  @GetMapping
  public String settings(Model model) {
    model.addAttribute("opensAt", window.getOpensAt());
    return "opening";
  }

  @PostMapping
  public String schedule(@RequestParam(defaultValue = "30") int seconds) {
    if (seconds < 0 || seconds > 86400)
      throw new org.springframework.web.server.ResponseStatusException(
          org.springframework.http.HttpStatus.BAD_REQUEST, "Choose a delay of 0 to 86400 seconds.");
    window.schedule(Instant.now().plusSeconds(seconds));
    return "redirect:/registrar/opening";
  }
}
