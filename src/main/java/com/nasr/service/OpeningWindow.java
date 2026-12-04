package com.nasr.service;

import java.time.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class OpeningWindow {
  private final com.nasr.repository.WindowRepository windows;
  private final Instant opensAt;

  public OpeningWindow(
      @Value("${course.opens-at:${REGISTRATION_OPENS_AT:}}") String configured,
      com.nasr.repository.WindowRepository windows) {
    this.windows = windows;
    ZoneId zone = ZoneId.of("Europe/Istanbul");
    opensAt =
        configured.isBlank()
            ? LocalDate.now(zone).atTime(10, 0).atZone(zone).toInstant()
            : Instant.parse(configured);
  }

  public Instant getOpensAt() {
    return windows.findById(1).map(w -> Instant.ofEpochSecond(w.getOpensAtEpoch())).orElse(opensAt);
  }

  public boolean isOpen() {
    return !Instant.now().isBefore(getOpensAt());
  }
}
