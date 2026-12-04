package com.nasr.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.nasr.model.*;
import com.nasr.repository.*;
import java.util.*;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
@RequiredArgsConstructor
public class QuickAddService {
  public static final String TERM = "Fall 2026";
  private final UserRepository users;
  private final SectionRepository sections;
  private final AddSubmissionRepository submissions;
  private final RegistrationService registration;
  private final ObjectMapper mapper;

  public record Choice(String department, String code, int section) {
    String course() {
      return department + code;
    }
  }

  public record Batch(UUID requestId, List<Choice> choices) {}

  public record Result(Choice choice, String status, String message, Long registrationId) {}

  @Transactional
  public List<Result> add(String email, Batch batch) {
    if (batch == null
        || batch.requestId() == null
        || batch.choices() == null
        || batch.choices().isEmpty()
        || batch.choices().size() > 5
        || batch.choices().stream()
            .anyMatch(
                c ->
                    c == null
                        || c.department() == null
                        || !c.department().matches("[A-Z]{2,5}")
                        || c.code() == null
                        || !c.code().matches("[0-9]{2,3}[A-Z0-9]?")
                        || c.section() < 1
                        || c.section() > 99)) {
      throw new ResponseStatusException(
          HttpStatus.BAD_REQUEST, "Enter one to five complete course choices.");
    }
    Long studentId = users.findByEmail(email).orElseThrow().getId();
    User student = users.findByIdWithLock(studentId).orElseThrow();
    String id = studentId + ":" + batch.requestId();
    String choices = json(batch.choices());
    var previous = submissions.findById(id);
    if (previous.isPresent()) {
      if (!previous.get().getChoices().equals(choices)) {
        throw new ResponseStatusException(HttpStatus.CONFLICT, "Submission has different choices.");
      }
      try {
        return mapper.readValue(previous.get().getResults(), new TypeReference<List<Result>>() {});
      } catch (JsonProcessingException e) {
        throw new IllegalStateException("Invalid saved submission", e);
      }
    }

    // Every batch acquires section locks in the same order, even if two students enter reverse
    // lists.
    Map<Choice, Long> ids = new HashMap<>();
    for (Choice c : batch.choices())
      sections.lookup(TERM, c.course(), c.section()).ifPresent(v -> ids.put(c, v));
    Map<Long, Section> locked = new HashMap<>();
    for (Long sectionId : new TreeSet<>(ids.values())) {
      locked.put(sectionId, sections.findByIdWithLock(sectionId).orElseThrow());
    }

    List<Result> results = new ArrayList<>();
    for (Choice c : batch.choices()) {
      Section section = locked.get(ids.get(c));
      if (section == null) {
        results.add(new Result(c, "UNKNOWN_SECTION", "Section not found.", null));
        continue;
      }
      try {
        var saved = registration.registerLocked(student, section);
        results.add(new Result(c, "ADDED", "Added to your course list.", saved.getId()));
      } catch (ConsentRequiredException e) {
        results.add(new Result(c, "CONSENT_REQUIRED", e.getMessage(), null));
      } catch (SectionFullException e) {
        results.add(new Result(c, "SECTION_FULL", e.getMessage(), null));
      } catch (RegistrationEligibilityException e) {
        results.add(new Result(c, "INELIGIBLE", e.getMessage(), null));
      }
    }
    submissions.save(new AddSubmission(id, choices, json(results)));
    return results;
  }

  private String json(Object value) {
    try {
      return mapper.writeValueAsString(value);
    } catch (JsonProcessingException e) {
      throw new IllegalStateException("Cannot encode submission", e);
    }
  }
}
