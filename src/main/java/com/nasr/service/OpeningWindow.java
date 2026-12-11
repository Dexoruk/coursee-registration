package com.nasr.service;

import java.time.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class OpeningWindow {
  private final com.nasr.repository.WindowRepository windows;
  private final Instant opensAt;
  private volatile CachedOpening cached;
  private record CachedOpening(Instant value, long loadedAt) {}
  private static final long CACHE_NANOS = 1_000_000_000L;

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
    CachedOpening current = cached;
    long now = System.nanoTime();
    if (current != null && now - current.loadedAt() < CACHE_NANOS) {
      return current.value();
    }
    synchronized (this) {
      current = cached;
      now = System.nanoTime();
      if (current == null || now - current.loadedAt() >= CACHE_NANOS) {
        Instant value = windows.findById(1)
            .map(w -> Instant.ofEpochSecond(w.getOpensAtEpoch())).orElse(opensAt);
        current = new CachedOpening(value, System.nanoTime());
        cached = current;
      }
      return current.value();
    }
  }

  public synchronized void schedule(Instant opening) {
    windows.save(new com.nasr.model.RegistrationWindow(1, opening.getEpochSecond()));
    cached = null;
  }

  public boolean isOpen() {
    return !Instant.now().isBefore(getOpensAt());
  }
}
