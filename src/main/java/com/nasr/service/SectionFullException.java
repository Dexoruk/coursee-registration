package com.nasr.service;

public class SectionFullException extends IllegalStateException {
    public SectionFullException() {
        super("This section is full. Choose another section.");
    }
}
