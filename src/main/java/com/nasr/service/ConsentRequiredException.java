package com.nasr.service;

public class ConsentRequiredException extends IllegalStateException {
  public ConsentRequiredException() {
    super("You need the instructor's consent to take this course.");
  }
}
