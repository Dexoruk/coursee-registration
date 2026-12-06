package com.nasr.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.nasr.model.*;
import com.nasr.repository.*;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.util.*;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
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
  private final TransactionTemplate tx;

  @PersistenceContext private EntityManager entityManager;

  public record Choice(String department, String code, int section) {
    String course() {
      return department + code;
    }
  }

  public record Batch(UUID requestId, List<Choice> choices) {}

  public record Result(Choice choice, String status, String message, Long registrationId) {}

  /**
   * Adds each choice in its own short transaction. A transaction locks the student row first and
   * the section row last, right before the seat changes, and commits at once. So a popular
   * section's row is locked only while one seat is taken, not while the rest of a student's batch
   * is processed, and no transaction waits for a section lock while holding another one.
   */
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
    String choices = json(batch.choices());
    var replay = tx.execute(status -> saved(email, batch.requestId(), choices));
    if (replay != null) {
      return replay;
    }

    var codes = batch.choices().stream().map(Choice::course).distinct().toList();
    var numbers = batch.choices().stream().map(Choice::section).distinct().toList();
    Map<String, SectionRepository.ChoiceId> candidates = new HashMap<>();
    tx.executeWithoutResult(
        status -> {
          for (var match : sections.lookupChoices(TERM, codes, numbers)) {
            candidates.put(match.course() + "." + match.number(), match);
          }
        });
    List<Result> results = new ArrayList<>();
    for (Choice c : batch.choices()) {
      var match = candidates.get(c.course() + "." + c.section());
      results.add(
          match == null
              ? new Result(c, "UNKNOWN_SECTION", "Section not found.", null)
              : tx.execute(status -> addOne(email, c, match)));
    }
    return tx.execute(
        status -> {
          // A concurrent retry of the same request may have finished first: return its results.
          var first = saved(email, batch.requestId(), choices);
          if (first != null) {
            return first;
          }
          User student = users.findByEmailWithLock(email).orElseThrow();
          submissions.save(
              new AddSubmission(student.getId() + ":" + batch.requestId(), choices, json(results)));
          return results;
        });
  }

  private List<Result> saved(String email, UUID requestId, String choices) {
    User student = users.findByEmailWithLock(email).orElseThrow();
    var previous = submissions.findById(student.getId() + ":" + requestId);
    if (previous.isEmpty()) {
      return null;
    }
    if (!previous.get().getChoices().equals(choices)) {
      throw new ResponseStatusException(HttpStatus.CONFLICT, "Submission has different choices.");
    }
    try {
      return mapper.readValue(previous.get().getResults(), new TypeReference<List<Result>>() {});
    } catch (JsonProcessingException e) {
      throw new IllegalStateException("Invalid saved submission", e);
    }
  }

  private Result addOne(String email, Choice c, SectionRepository.ChoiceId match) {
    // Read fresh rows: an entity kept from an earlier transaction may hold an old seat count.
    entityManager.flush();
    entityManager.clear();
    User student = users.findByEmailWithLock(email).orElseThrow();
    courses.withPrerequisitesForCodes(List.of(c.course()));
    List<Registration> active = registration.activeFor(student);
    // Concurrent readers can all reject a sold-out section. If a drop has freed a seat
    // meanwhile, the predicate fails and we take the write lock.
    Optional<Section> readOnly =
        match.seats() <= 0 || match.consent()
            ? sections.lockUnallocatableForRead(match.id())
            : Optional.empty();
    Section section =
        readOnly.orElseGet(() -> sections.findByIdWithLock(match.id()).orElseThrow());
    try {
      var saved = registration.registerLocked(student, section, active);
      return new Result(c, "ADDED", "Added to your course list.", saved.getId());
    } catch (ConsentRequiredException e) {
      return new Result(c, "CONSENT_REQUIRED", e.getMessage(), null);
    } catch (SectionFullException e) {
      return new Result(c, "SECTION_FULL", e.getMessage(), null);
    } catch (RegistrationEligibilityException e) {
      return new Result(c, "INELIGIBLE", e.getMessage(), null);
    }
  }

  private String json(Object value) {
    try {
      return mapper.writeValueAsString(value);
    } catch (JsonProcessingException e) {
      throw new IllegalStateException("Cannot encode submission", e);
    }
  }
}
