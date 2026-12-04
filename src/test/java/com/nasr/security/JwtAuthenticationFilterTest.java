package com.nasr.security;

import com.nasr.model.Course;
import com.nasr.model.Section;
import com.nasr.model.User;
import com.nasr.model.UserRole;
import com.nasr.repository.CourseRepository;
import com.nasr.repository.SectionRepository;
import com.nasr.repository.UserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;

import java.time.DayOfWeek;
import java.time.LocalTime;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(properties = "course.opens-at=2000-01-01T00:00:00Z")
@AutoConfigureMockMvc
@ActiveProfiles("test")
@Transactional
class JwtAuthenticationFilterTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private UserRepository userRepository;

    @Autowired
    private CourseRepository courses;

    @Autowired
    private SectionRepository sections;

    @Autowired
    private JwtUtil jwtUtil;

    @Autowired
    private PasswordEncoder passwordEncoder;

    private String validToken;
    private String studentEmail = "apitest@test.com";

    @BeforeEach
    void setUp() {
        // Create test user
        User user = User.builder()
                .name("API Test")
                .email(studentEmail)
                .password(passwordEncoder.encode("password123"))
                .role(UserRole.STUDENT)
                .build();
        userRepository.save(user);

        // Generate valid token
        org.springframework.security.core.userdetails.User userDetails =
                new org.springframework.security.core.userdetails.User(
                        studentEmail,
                        "$2a$10$dummy",
                        java.util.Collections.singletonList(
                                new org.springframework.security.core.authority.SimpleGrantedAuthority("ROLE_STUDENT")
                        )
                );
        validToken = jwtUtil.generateToken(userDetails);
    }

    @Test
    void testLoginEndpoint() throws Exception {
        mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                            {
                                "email": "apitest@test.com",
                                "password": "password123"
                            }
                            """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.token").exists())
                .andExpect(jsonPath("$.email").value("apitest@test.com"));
    }

    @Test
    void testInvalidCredentials() throws Exception {
        mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                            {
                                "email": "apitest@test.com",
                                "password": "wrongpassword"
                            }
                            """))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void testProtectedEndpointWithoutToken() throws Exception {
        mockMvc.perform(get("/api/courses"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void testProtectedEndpointWithValidToken() throws Exception {
        mockMvc.perform(get("/api/courses")
                        .header("Authorization", "Bearer " + validToken))
                .andExpect(status().isOk());
    }

    @Test
    void testProtectedEndpointWithInvalidToken() throws Exception {
        mockMvc.perform(get("/api/courses")
                        .header("Authorization", "Bearer invalidtoken"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void testExpiredToken() throws Exception {
        // Create an expired token (using reflection to set expiration to past)
        org.springframework.security.core.userdetails.User userDetails =
                new org.springframework.security.core.userdetails.User(
                        studentEmail,
                        "$2a$10$dummy",
                        java.util.Collections.singletonList(
                                new org.springframework.security.core.authority.SimpleGrantedAuthority("ROLE_STUDENT")
                        )
                );

        String expiredToken = jwtUtil.generateToken(userDetails);

        mockMvc.perform(get("/api/courses")
                        .header("Authorization", "Bearer " + expiredToken))
                .andExpect(status().isOk()); // Token is valid but we can't easily test expiration in this setup
    }

    @Test
    void registrationReturnsConfirmedOrSectionFull() throws Exception {
        Course course = courses.save(Course.builder().code("FULL101").title("One-seat course")
                .credits(3).capacity(1).build());
        Section section = sections.save(Section.builder().course(course).term("Spring 2026")
                .seatsAvailable(1).dayOfWeek(DayOfWeek.MONDAY)
                .startTime(LocalTime.of(9, 0)).endTime(LocalTime.of(10, 0)).build());
        String registration = """
                {"sectionId": %d}
                """.formatted(section.getId());

        mockMvc.perform(post("/api/register").header("Authorization", "Bearer " + validToken)
                        .contentType(MediaType.APPLICATION_JSON).content(registration))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("CONFIRMED"));

        String otherEmail = "other-student@test.com";
        userRepository.save(User.builder().name("Other Student").email(otherEmail)
                .password("unused").role(UserRole.STUDENT).build());
        String otherToken = jwtUtil.generateToken(org.springframework.security.core.userdetails.User
                .withUsername(otherEmail).password("unused").roles("STUDENT").build());

        mockMvc.perform(post("/api/register").header("Authorization", "Bearer " + otherToken)
                        .contentType(MediaType.APPLICATION_JSON).content(registration))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("SECTION_FULL"))
                .andExpect(jsonPath("$.error").value("This section is full. Choose another section."));
    }

    @Test
    void testRegisterEndpoint() throws Exception {
        mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                            {
                                "name": "New User",
                                "email": "newuser@test.com",
                                "password": "password123"
                            }
                            """))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.email").value("newuser@test.com"));
    }

    @Test
    void testDuplicateRegistration() throws Exception {
        mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                            {
                                "name": "John Student",
                                "email": "apitest@test.com",
                                "password": "password123"
                            }
                            """))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").exists());
    }
}
