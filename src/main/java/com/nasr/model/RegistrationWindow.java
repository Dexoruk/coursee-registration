package com.nasr.model;

import jakarta.persistence.*;
import lombok.*;

@Entity
@Getter
@NoArgsConstructor
@AllArgsConstructor
public class RegistrationWindow {
  @Id private Integer id;

  @Column(nullable = false)
  private long opensAtEpoch;
}
