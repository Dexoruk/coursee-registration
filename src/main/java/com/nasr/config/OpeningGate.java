package com.nasr.config;

import com.nasr.service.OpeningWindow;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.config.annotation.*;

@Configuration
@RequiredArgsConstructor
public class OpeningGate implements WebMvcConfigurer, HandlerInterceptor {
  private final OpeningWindow window;

  @Override
  public void addInterceptors(InterceptorRegistry registry) {
    registry
        .addInterceptor(this)
        .addPathPatterns(
            "/courses",
            "/courses/**",
            "/drop",
            "/api/register",
            "/api/registrations/**",
            "/api/quick-add",
            "/quick-add");
  }

  @Override
  public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler)
      throws java.io.IOException {
    if (window.isOpen()) return true;
    if ("GET".equals(request.getMethod()) && !request.getRequestURI().startsWith("/api/")) {
      response.sendRedirect(request.getContextPath() + "/registration-closed");
    } else {
      response.setStatus(423);
      response.setContentType("application/json");
      response.getWriter().write("{\"code\":\"REGISTRATION_CLOSED\"}");
    }
    return false;
  }
}
