package com.nasr.event;

public record ReceiptRequested(long registrationId, long sectionId, String action,
                               String courseCode, String status) {}
