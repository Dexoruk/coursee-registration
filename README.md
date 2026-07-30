# Course Registration System

A secure course registration system built with Spring Boot 3.x featuring dual authentication (session-based for web UI + JWT for REST API), concurrency-safe registration, and event-driven email notifications.

## Features

- **Spring MVC** - Server-rendered pages with Thymeleaf
- **Dual Authentication**:
  - Session-based auth for web UI (with CSRF protection)
  - JWT-based stateless auth for REST API
- **Role-based Access Control** - STUDENT and REGISTRAR roles
- **Business Rules**:
  - Prerequisite validation
  - Automatic waitlisting when sections are full
  - Schedule conflict detection
  - Concurrency-safe seat management (pessimistic locking)
- **Spring Integration** - Event-driven email notifications

## Tech Stack

- Spring Boot 3.2.5
- Spring Security 6
- Spring Data JPA
- Spring Integration
- Thymeleaf
- H2 Database (dev/test)
- Maven
- JWT (jjwt)

## Quick Start

### Prerequisites

- Java 21+
- Maven 3.8+

### Build and Run

```bash
cd course-registration
mvn clean install
mvn spring-boot:run
```

The application starts at `http://localhost:8080`

## Test Credentials

| Role | Email | Password |
|------|-------|----------|
| Student | `student@test.com` | `password123` |
| Student | `jane@test.com` | `password123` |
| Registrar | `registrar@test.com` | `password123` |

## Web UI Flow

### Students
1. Login at `/login`
2. Browse courses at `/courses`
3. Register for sections
4. View schedule at `/my-courses`
5. Drop courses

### Registrars
1. Login at `/login`
2. Access dashboard at `/registrar`
3. Manage courses at `/registrar/courses`
4. Manage sections at `/registrar/sections`

## REST API Flow

### 1. Login (Get JWT Token)

```bash
curl -X POST http://localhost:8080/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"student@test.com","password":"password123"}'
```

Response:
```json
{
  "token": "eyJhbGciOiJIUzI1NiJ9...",
  "email": "student@test.com",
  "name": "John Student",
  "role": "STUDENT"
}
```

### 2. Use Token for Authenticated Requests

```bash
# Get courses
curl -X GET http://localhost:8080/api/courses \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"

# Register for a section (replace SECTION_ID)
curl -X POST http://localhost:8080/api/register \
  -H "Authorization: Bearer YOUR_TOKEN_HERE" \
  -H "Content-Type: application/json" \
  -d '{"sectionId":1}'

# Get my registrations
curl -X GET http://localhost:8080/api/my-registrations \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"

# Drop a registration
curl -X DELETE http://localhost:8080/api/registrations/1 \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"
```

### API Endpoints

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/auth/login` | No | Get JWT token |
| POST | `/api/auth/register` | No | Register new student |
| GET | `/api/auth/me` | JWT | Get current user |
| GET | `/api/courses` | No | List all courses |
| GET | `/api/sections` | No | List sections (optional ?term=...) |
| POST | `/api/register` | JWT | Register for section |
| DELETE | `/api/registrations/{id}` | JWT | Drop registration |
| GET | `/api/my-registrations` | JWT | Get my registrations |
| GET | `/api/my-schedule` | JWT | Get confirmed schedule |

## Design Decisions

### Dual Authentication Strategy

The application uses two authentication mechanisms:
1. **Session-based (Web UI)**: Uses Spring Security's standard form login with HTTP sessions and CSRF protection
2. **JWT-based (REST API)**: Stateless authentication using Bearer tokens, CSRF disabled

The JWT filter is applied to `/api/**` endpoints, while the web filter chain handles all other requests.

### Concurrency Control

Registration uses **pessimistic locking** (`@Lock(LockModeType.PESSIMISTIC_WRITE)`) on the Section entity to prevent overbooking:

1. When a student attempts to register, the system acquires a row-level lock on the section
2. Checks current confirmed count vs capacity
3. Either decrements seats (if capacity available) or waitlists the student
4. Lock is released after transaction completes

This prevents race conditions where multiple concurrent requests could overbook a section.

### Event-Driven Notifications

Spring's `ApplicationEventPublisher` decouples notification logic:
1. RegistrationService publishes `RegistrationEvent` on successful registration, waitlist promotion, or conflict
2. `RegistrationEventListener` handles events asynchronously
3. Events are sent through Spring Integration's `emailInputChannel`
4. Email adapter (real SMTP or logging mock) processes the message

## Project Structure

```
src/main/java/com/nasr/
├── CourseRegistrationApplication.java
├── config/
│   └── DataInitializer.java
├── controller/
│   ├── api/
│   │   ├── AuthApiController.java
│   │   └── CourseApiController.java
│   └── web/
│       ├── AuthController.java
│       ├── CourseController.java
│       └── RegistrarController.java
├── event/
│   ├── RegistrationEvent.java
│   └── RegistrationEventType.java
├── integration/
│   ├── EmailMessage.java
│   ├── EmailNotificationGateway.java
│   ├── IntegrationConfig.java
│   └── RegistrationEventListener.java
├── model/
│   ├── Course.java
│   ├── Registration.java
│   ├── RegistrationStatus.java
│   ├── Section.java
│   ├── User.java
│   └── UserRole.java
├── repository/
│   ├── CourseRepository.java
│   ├── RegistrationRepository.java
│   ├── SectionRepository.java
│   └── UserRepository.java
├── security/
│   ├── CustomUserDetailsService.java
│   ├── JwtAuthenticationFilter.java
│   ├── JwtUtil.java
│   └── SecurityConfig.java
└── service/
    ├── CourseManagementService.java
    ├── RegistrationService.java
    └── UserService.java
```

## Database

The system uses H2 in-memory database by default. Schema is auto-created via JPA Hibernate.

### Entities

- **User**: id, name, email, password, role (STUDENT/REGISTRAR)
- **Course**: id, code, title, credits, capacity, prerequisites
- **Section**: id, course, term, seatsAvailable, dayOfWeek, startTime, endTime
- **Registration**: id, student, section, status (CONFIRMED/WAITLISTED/CANCELLED), timestamp

## Testing

```bash
mvn test
```

Tests cover:
- Registration service business logic
- JWT authentication filter
- Prerequisite validation
- Schedule conflict detection
- Waitlist functionality

## License

MIT  mit

