package com.nasr.service;

import static org.junit.jupiter.api.Assertions.*;

import com.nasr.config.OpeningGate;
import com.nasr.model.*;
import com.nasr.repository.*;
import java.time.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.*;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@SpringBootTest
@ActiveProfiles("test")
@Transactional
class QuickAddServiceTest {
  @Autowired QuickAddService service;
  @Autowired SectionRepository sections;
  @Autowired CourseRepository courses;
  @Autowired UserRepository users;
  @Autowired RegistrationRepository registrations;
  @Autowired WindowRepository windows;
  @Autowired OpeningGate gate;

  private QuickAddService.Choice section(String code, boolean consent, int seats) {
    Course course =
        courses.save(
            Course.builder()
                .code("CE" + code)
                .title("Fixture " + code)
                .capacity(35)
                .credits(3)
                .build());
    sections.save(
        Section.builder()
            .course(course)
            .term(QuickAddService.TERM)
            .consentRequired(consent)
            .seatsAvailable(seats)
            .dayOfWeek(DayOfWeek.MONDAY)
            .startTime(LocalTime.of(9, 0))
            .endTime(LocalTime.of(9, 50))
            .build());
    return new QuickAddService.Choice("CE", code, 1);
  }

  @Test
  void partialResultsReplayOnceAndRejectChangedPayload() {
    User user =
        users.save(
            User.builder()
                .name("Fixture")
                .email("fixture@quick.invalid")
                .password("unused")
                .role(UserRole.STUDENT)
                .build());
    var choices =
        List.of(section("900", true, 0), section("901", false, 0), section("902", false, 1));
    var batch = new QuickAddService.Batch(UUID.randomUUID(), choices);
    var results = service.add(user.getEmail(), batch);
    assertEquals(
        List.of("CONSENT_REQUIRED", "SECTION_FULL", "ADDED"),
        results.stream().map(QuickAddService.Result::status).toList());
    assertEquals(results, service.add(user.getEmail(), batch));
    assertEquals(1, registrations.findByStudent(user).size());
    assertThrows(
        ResponseStatusException.class,
        () ->
            service.add(
                user.getEmail(),
                new QuickAddService.Batch(batch.requestId(), choices.subList(0, 1))));
  }

  @Test
  void closedWindowRedirectsPageAndRejectsWrites() throws Exception {
    windows.save(new RegistrationWindow(1, Instant.now().plusSeconds(120).getEpochSecond()));
    var response = new MockHttpServletResponse();
    assertFalse(gate.preHandle(new MockHttpServletRequest("GET", "/courses"), response, this));
    assertEquals("/registration-closed", response.getRedirectedUrl());
    response = new MockHttpServletResponse();
    assertFalse(gate.preHandle(new MockHttpServletRequest("POST", "/quick-add"), response, this));
    assertEquals(423, response.getStatus());
    windows.save(new RegistrationWindow(1, Instant.now().minusSeconds(1).getEpochSecond()));
    assertTrue(gate.preHandle(new MockHttpServletRequest("POST", "/quick-add"), response, this));
  }
}
