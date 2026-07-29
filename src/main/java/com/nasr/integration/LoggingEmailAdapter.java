package com.nasr.integration;

import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.integration.handler.AbstractMessageHandler;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageHandler;
import org.springframework.stereotype.Component;

/**
 * Logging email adapter that logs emails instead of sending them.
 * Used when no SMTP server is configured or when mail.enabled=false.
 */
@Component
@ConditionalOnProperty(name = "spring.mail.host", havingValue = "none", matchIfMissing = false)
@Slf4j
public class LoggingEmailAdapter extends AbstractMessageHandler {

    public LoggingEmailAdapter() {
        setOutputChannel(null);
    }

    @Override
    protected void handleMessageInternal(Message<?> message) {
        if (message.getPayload() instanceof EmailMessage email) {
            log.info("=== EMAIL (MOCK) ===");
            log.info("To: {}", email.getTo());
            log.info("Subject: {}", email.getSubject());
            log.info("Body: {}", email.getBody());
            log.info("=====================");
        } else {
            log.info("Email message: {}", message.getPayload());
        }
    }
}
