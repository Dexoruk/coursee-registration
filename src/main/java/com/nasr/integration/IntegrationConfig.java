package com.nasr.integration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.config.EnableIntegration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.integration.dsl.IntegrationFlows;
import org.springframework.integration.mail.MailOutboundChannelAdapter;
import org.springframework.mail.SimpleMailMessage;
import org.springframework.mail.javamail.JavaMailSender;
import org.springframework.messaging.MessageChannel;

@Configuration
@EnableIntegration
public class IntegrationConfig {

    @Bean
    public MessageChannel emailInputChannel() {
        return new DirectChannel();
    }

    @Bean
    public IntegrationFlow emailFlow(JavaMailSender mailSender) {
        return IntegrationFlows.from("emailInputChannel")
                .transform(payload -> {
                    EmailMessage email = (EmailMessage) payload;
                    SimpleMailMessage mail = new SimpleMailMessage();
                    mail.setTo(email.getTo());
                    mail.setSubject(email.getSubject());
                    mail.setText(email.getBody());
                    mail.setFrom("noreply@courseregistration.edu");
                    return mail;
                })
                .handle(new MailOutboundChannelAdapter(mailSender))
                .get();
    }
}
