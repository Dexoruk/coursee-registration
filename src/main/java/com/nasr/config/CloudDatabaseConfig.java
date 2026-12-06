package com.nasr.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@Profile("cloud")
@EnableJdbcHttpSession
@EnableScheduling
public class CloudDatabaseConfig {

    @Bean
    ApplicationRunner registrarAccount(JdbcTemplate jdbc, PasswordEncoder encoder,
                                      @Value("${course.registrar-password}") String password) {
        return args -> jdbc.update("""
                INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, 'REGISTRAR')
                ON CONFLICT (email) DO NOTHING
                """, "Course Registrar", "registrar@example.invalid", encoder.encode(password));
    }
}
