package com.nasr.integration;

import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.config.EnableIntegration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.support.MessageBuilder;

@Configuration
@EnableIntegration
public class IntegrationConfig {

    @Bean
    public MessageChannel emailInputChannel() {
        return new DirectChannel();
    }

    @Bean
    public IntegrationFlow emailFlow(JavaMailSender mailSender, ObjectProvider<LoggingEmailAdapter> loggingAdapter) {
        return IntegrationFlow.from("emailInputChannel")
                .handle(EmailMessage.class, (email, headers) -> {
                    LoggingEmailAdapter logger = loggingAdapter.getIfAvailable();
                    if (logger != null) {
                        logger.handleMessage(MessageBuilder.withPayload(email).build());
                        return null;
                    }
                    SimpleMailMessage mail = new SimpleMailMessage();
                    mail.setTo(email.getTo());
                    mail.setSubject(email.getSubject());
                    mail.setText(email.getBody());
                    mail.setFrom("noreply@courseregistration.edu");
                    mailSender.send(mail);
                    return null;
                })
                .get();
    }
}
