package com.nasr.integration;

import org.springframework.integration.annotation.Gateway;
import org.springframework.integration.annotation.MessagingGateway;
import org.springframework.messaging.Message;

@MessagingGateway
public interface EmailNotificationGateway {

    @Gateway(requestChannel = "emailInputChannel")
    void sendEmail(Message<EmailMessage> message);
}
