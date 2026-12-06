package com.nasr.service;

import static org.junit.jupiter.api.Assertions.*;

import com.nasr.model.*;
import com.nasr.repository.*;
import java.time.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

/** Runs Quick Add without a surrounding test transaction, so every choice really commits. */
@SpringBootTest
@ActiveProfiles("test")
class QuickAddCommitTest {
  @Autowired QuickAddService service;
  @Autowired SectionRepository sections;
  @Autowired CourseRepository courses;
  @Autowired UserRepository users;
  @Autowired RegistrationRepository registrations;

  private Section section(String code, int seats, DayOfWeek day) {
    Course course =
        courses.save(
            Course.builder().code("CT" + code).title("Commit " + code).capacity(35).credits(3).build());
    return sections.save(
        Section.builder()
            .course(course)
            .term(QuickAddService.TERM)
            .consentRequired(false)
            .seatsAvailable(seats)
            .dayOfWeek(day)
            .startTime(LocalTime.of(9, 0))
            .endTime(LocalTime.of(9, 50))
            .build());
  }

  private User student(String name) {
    return users.save(
        User.builder()
            .name(name)
            .email(name + "@commit.invalid")
            .password("unused")
            .role(UserRole.STUDENT)
            .build());
  }

  private List<String> add(User user, String... codes) {
    var choices = Arrays.stream(codes).map(c -> new QuickAddService.Choice("CT", c, 1)).toList();
    return service.add(user.getEmail(), new QuickAddService.Batch(UUID.randomUUID(), choices)).stream()
        .map(QuickAddService.Result::status)
        .toList();
  }

  @Test
  void eachChoiceCommitsItsSeatAndTheLastSeatGoesOnce() {
    Section popular = section("910", 1, DayOfWeek.TUESDAY);
    Section other = section("911", 5, DayOfWeek.WEDNESDAY);
    User first = student("first");
    User second = student("second");

    assertEquals(List.of("ADDED", "ADDED"), add(first, "910", "911"));
    assertEquals(0, sections.findById(popular.getId()).orElseThrow().getSeatsAvailable());
    assertEquals(4, sections.findById(other.getId()).orElseThrow().getSeatsAvailable());
    assertEquals(2, registrations.findByStudent(first).size());

    assertEquals(List.of("SECTION_FULL", "ADDED"), add(second, "910", "911"));
    assertEquals(0, sections.findById(popular.getId()).orElseThrow().getSeatsAvailable());
    assertEquals(3, sections.findById(other.getId()).orElseThrow().getSeatsAvailable());
    assertEquals(1, registrations.findByStudent(second).size());
  }
}
