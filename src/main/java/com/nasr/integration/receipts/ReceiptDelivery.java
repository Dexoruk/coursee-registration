package com.nasr.integration.receipts;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.google.auth.oauth2.GoogleCredentials;
import com.nasr.event.ReceiptRequested;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.event.EventListener;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.client.RestClient;
import org.springframework.web.util.UriComponentsBuilder;

import java.io.IOException;
import java.time.Duration;
import java.util.Base64;
import java.util.Map;

@Service
@ConditionalOnProperty(name = "course.receipts.enabled", havingValue = "true")
public class ReceiptDelivery {
    private static final Logger LOG = LoggerFactory.getLogger(ReceiptDelivery.class);
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;
    private final String project;
    private final String topic;
    private final String bucket;
    private final RestClient http;
    private GoogleCredentials credentials;

    public ReceiptDelivery(JdbcTemplate jdbc, ObjectMapper json,
                           @Value("${course.receipts.project}") String project,
                           @Value("${course.receipts.topic}") String topic,
                           @Value("${course.receipts.bucket}") String bucket) {
        this.jdbc = jdbc;
        this.json = json;
        this.project = project;
        this.topic = topic;
        this.bucket = bucket;
        SimpleClientHttpRequestFactory requests = new SimpleClientHttpRequestFactory();
        requests.setConnectTimeout(Duration.ofSeconds(3));
        requests.setReadTimeout(Duration.ofSeconds(5));
        this.http = RestClient.builder().requestFactory(requests).build();
    }

    @EventListener
    public void enqueue(ReceiptRequested receipt) {
        jdbc.update("""
                INSERT INTO receipt_outbox (registration_id, section_id, action, course_code, status)
                VALUES (?, ?, ?, ?, ?)
                """, receipt.registrationId(), receipt.sectionId(), receipt.action(),
                receipt.courseCode(), receipt.status());
    }

    @Scheduled(fixedDelay = 2000)
    @Transactional
    public void publishBatch() {
        var pending = jdbc.query("""
                SELECT id, registration_id, section_id, action, course_code, status
                FROM receipt_outbox ORDER BY id LIMIT 50 FOR UPDATE SKIP LOCKED
                """, (row, index) -> new Pending(row.getLong("id"), new ReceiptRequested(
                row.getLong("registration_id"), row.getLong("section_id"), row.getString("action"),
                row.getString("course_code"), row.getString("status"))));
        if (pending.isEmpty()) {
            return;
        }
        try {
            var messages = new java.util.ArrayList<Map<String, String>>(pending.size());
            for (Pending row : pending) {
                messages.add(Map.of("data", Base64.getEncoder().encodeToString(json.writeValueAsBytes(row.receipt))));
            }
            http.post()
                    .uri("https://pubsub.googleapis.com/v1/projects/{project}/topics/{topic}:publish", project, topic)
                    .headers(headers -> headers.setBearerAuth(accessToken()))
                    .body(Map.of("messages", messages))
                    .retrieve()
                    .toBodilessEntity();
            jdbc.batchUpdate("DELETE FROM receipt_outbox WHERE id = ?", pending, pending.size(),
                    (statement, row) -> statement.setLong(1, row.id));
        } catch (IOException | org.springframework.web.client.RestClientException failure) {
            LOG.warn("Receipt publishing failed. Pending confirmations will be retried.", failure);
        }
    }

    public byte[] download(long registrationId, String action) {
        var uri = UriComponentsBuilder.fromUriString(
                        "https://storage.googleapis.com/download/storage/v1/b/{bucket}/o/{object}")
                .queryParam("alt", "media").encode().buildAndExpand(bucket, registrationId + "/" + action + ".pdf")
                .toUri();
        return http.get().uri(uri).headers(headers -> headers.setBearerAuth(accessToken()))
                .retrieve().body(byte[].class);
    }

    private synchronized String accessToken() {
        try {
            if (credentials == null) {
                credentials = GoogleCredentials.getApplicationDefault()
                        .createScoped("https://www.googleapis.com/auth/cloud-platform");
            }
            credentials.refreshIfExpired();
            return credentials.getAccessToken().getTokenValue();
        } catch (IOException failure) {
            throw new org.springframework.web.client.RestClientException("Google credentials unavailable", failure);
        }
    }

    private record Pending(long id, ReceiptRequested receipt) {}
}
