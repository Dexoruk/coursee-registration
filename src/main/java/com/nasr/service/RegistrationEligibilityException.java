package com.nasr.service;

/** A course rule that can reject one row while the other choices still commit. */
class RegistrationEligibilityException extends IllegalStateException {
    RegistrationEligibilityException(String message) {
        super(message);
    }
}
