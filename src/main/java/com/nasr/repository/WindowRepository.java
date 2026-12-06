package com.nasr.repository;

import com.nasr.model.RegistrationWindow;
import org.springframework.data.jpa.repository.JpaRepository;

public interface WindowRepository extends JpaRepository<RegistrationWindow, Integer> {}
