package com.nasr.integration;

import com.nasr.event.RegistrationEvent;
import com.nasr.event.RegistrationEventType;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.context.event.EventListener;
import org.springframework.integration.annotation.ServiceActivator;
import org.springframework.messaging.Message;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
@Slf4j
public class RegistrationEventListener {

    private final EmailNotificationGateway emailGateway;

    @EventListener
    public void handleRegistrationEvent(RegistrationEvent event) {
        log.info("Received registration event: {} for student: {}",
                event.getEventType(), event.getStudent().getEmail());

        switch (event.getEventType()) {
            case REGISTRATION_CONFIRMED -> handleConfirmation(event);
            case PROMOTED_FROM_WAITLIST -> handlePromotion(event);
            case SCHEDULE_CONFLICT_DETECTED -> handleConflict(event);
        }
    }

    private void handleConfirmation(RegistrationEvent event) {
        String subject = "Registration Confirmed - " + event.getSection().getCourse().getCode();
        String body = String.format(
                "Dear %s,\n\nYour registration for %s (%s) has been confirmed.\n\nSection: %s %s\nTime: %s - %s\n\nBest regards,\nCourse Registration System",
                event.getStudent().getName(),
                event.getSection().getCourse().getCode(),
                event.getSection().getCourse().getTitle(),
                event.getSection().getDayOfWeek(),
                event.getSection().getTerm(),
                event.getSection().getStartTime(),
                event.getSection().getEndTime()
        );

        sendEmail(event.getStudent().getEmail(), subject, body);
    }

    private void handlePromotion(RegistrationEvent event) {
        String subject = "Waitlist Promotion - " + event.getSection().getCourse().getCode();
        String body = String.format(
                "Dear %s,\n\nGreat news! You have been promoted from the waitlist for %s (%s).\n\nYour registration is now CONFIRMED.\n\nSection: %s %s\nTime: %s - %s\n\nBest regards,\nCourse Registration System",
                event.getStudent().getName(),
                event.getSection().getCourse().getCode(),
                event.getSection().getCourse().getTitle(),
                event.getSection().getDayOfWeek(),
                event.getSection().getTerm(),
                event.getSection().getStartTime(),
                event.getSection().getEndTime()
        );

        sendEmail(event.getStudent().getEmail(), subject, body);
    }

    private void handleConflict(RegistrationEvent event) {
        String subject = "Schedule Conflict Detected";
        String body = String.format(
                "Dear %s,\n\nA schedule conflict was detected with your registration for %s.\n\nPlease review your schedule and drop any conflicting courses.\n\nBest regards,\nCourse Registration System",
                event.getStudent().getName(),
                event.getSection().getCourse().getCode()
        );

        sendEmail(event.getStudent().getEmail(), subject, body);
    }

    private void sendEmail(String to, String subject, String body) {
        try {
            EmailMessage emailMessage = new EmailMessage(to, subject, body);
            Message<EmailMessage> message = MessageBuilder.withPayload(emailMessage).build();
            emailGateway.sendEmail(message);
            log.info("Email sent to: {}", to);
        } catch (Exception e) {
            log.error("Failed to send email to {}: {}", to, e.getMessage());
        }
    }
}
