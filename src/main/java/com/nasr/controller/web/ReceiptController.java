package com.nasr.controller.web;

import com.nasr.integration.receipts.ReceiptDelivery;
import com.nasr.repository.RegistrationRepository;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.HttpClientErrorException;

@RestController
@ConditionalOnProperty(name = "course.receipts.enabled", havingValue = "true")
public class ReceiptController {
    private final RegistrationRepository registrations;
    private final ReceiptDelivery delivery;

    public ReceiptController(RegistrationRepository registrations, ReceiptDelivery delivery) {
        this.registrations = registrations;
        this.delivery = delivery;
    }

    @GetMapping("/receipts/{registrationId}/{action}")
    public ResponseEntity<byte[]> receipt(@PathVariable long registrationId, @PathVariable String action,
                                           Authentication authentication) {
        if ((!action.equals("register") && !action.equals("drop"))
                || !registrations.existsByIdAndStudentEmail(registrationId, authentication.getName())) {
            return ResponseEntity.notFound().build();
        }
        try {
            return ResponseEntity.ok()
                    .contentType(MediaType.APPLICATION_PDF)
                    .header(HttpHeaders.CONTENT_DISPOSITION, ContentDisposition.attachment()
                            .filename(action + "-" + registrationId + ".pdf").build().toString())
                    .body(delivery.download(registrationId, action));
        } catch (HttpClientErrorException.NotFound waitingForReceipt) {
            return ResponseEntity.notFound().build();
        }
    }
}
