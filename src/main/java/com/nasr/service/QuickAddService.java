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
  private final CourseRepository courses;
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
    User student = users.findByEmailWithLock(email).orElseThrow();
    String id = student.getId() + ":" + batch.requestId();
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
    var codes = batch.choices().stream().map(Choice::course).distinct().toList();
    var numbers = batch.choices().stream().map(Choice::section).distinct().toList();
    Map<String, SectionRepository.ChoiceId> candidates = new HashMap<>();
    for (var match : sections.lookupChoices(TERM, codes, numbers)) {
      candidates.put(match.course() + "." + match.number(), match);
    }
    Map<Choice, Long> ids = new HashMap<>();
    var requested = new TreeMap<Long, SectionRepository.ChoiceId>();
    for (Choice choice : batch.choices()) {
      var match = candidates.get(choice.course() + "." + choice.section());
      if (match != null) {
        ids.put(choice, match.id());
        requested.put(match.id(), match);
      }
    }
    // Fetch eligibility data before holding the first contested section lock.
    courses.withPrerequisitesForCodes(codes);
    List<Registration> active = registration.activeFor(student);
    Map<Long, Section> locked = new HashMap<>();
    for (var match : requested.values()) {
      // Concurrent readers can all reject a sold-out section. If a drop has
      // freed a seat meanwhile, the predicate fails and we take the write lock.
      Optional<Section> readOnly = match.seats() <= 0 || match.consent()
          ? sections.lockUnallocatableForRead(match.id()) : Optional.empty();
      Section section = readOnly.orElseGet(() -> sections.findByIdWithLock(match.id()).orElseThrow());
      locked.put(match.id(), section);
    }
    List<Result> results = new ArrayList<>();
    for (Choice c : batch.choices()) {
      Section section = locked.get(ids.get(c));
      if (section == null) {
        results.add(new Result(c, "UNKNOWN_SECTION", "Section not found.", null));
        continue;
      }
      try {
        var saved = registration.registerLocked(student, section, active);
        active.add(saved);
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
