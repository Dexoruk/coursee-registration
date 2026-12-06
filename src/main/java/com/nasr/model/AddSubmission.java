package com.nasr.model;

import jakarta.persistence.*;
import lombok.*;

@Entity
@Getter
@NoArgsConstructor
@AllArgsConstructor
public class AddSubmission {
  @Id private String id;

  @Column(nullable = false, length = 500)
  private String choices;

  @Column(nullable = false, length = 6000)
  private String results;
}
