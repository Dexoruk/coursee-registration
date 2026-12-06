package com.nasr.controller.web;

import com.nasr.service.*;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.*;

@Controller
@RequiredArgsConstructor
public class QuickAddController {
  private final QuickAddService service;

  @PostMapping({"/quick-add", "/api/quick-add"})
  @PreAuthorize("hasRole('STUDENT')")
  @ResponseBody
  public List<QuickAddService.Result> add(
      @RequestBody QuickAddService.Batch batch, Authentication auth) {
    return service.add(auth.getName(), batch);
  }

  @GetMapping("/registration-closed")
  public String closed() {
    return "registration-closed";
  }
}
