# Course Registration System

CMPE 48A uses the [student portal and opening experiment instructions](OPENING.md). Start the local preview with `docker compose -f compose.preview.yaml up --build -d` and open `http://localhost:8480`.

A secure course registration system built with Spring Boot 3.x featuring dual authentication (session-based for web UI + JWT for REST API), concurrency-safe registration, and event-driven email notifications.

## Features

- **Spring MVC** - Server-rendered pages with Thymeleaf
- **Dual Authentication**:
  - Session-based auth for web UI (with CSRF protection)
  - JWT-based stateless auth for REST API
- **Role-based Access Control** - STUDENT and REGISTRAR roles
- **Business Rules**:
  - Prerequisite validation
  - Immediate registration confirmation or a clear full-section rejection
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

## CMPE 48A deployment

This deployment adapts the [upstream Spring Boot project](https://github.com/nassimnasr/coursee-registration)
through the [course project fork](https://github.com/Dexoruk/coursee-registration).

Terraform provisions a dedicated VPC, a private PostgreSQL VM, GKE Autopilot, Artifact Registry,
Secret Manager, Pub/Sub, and the second-generation confirmation function. The function writes
one PDF per registration or drop to a private bucket. The web app looks up the owner before
serving a PDF. PostgreSQL stores both registration data and web sessions, so either app pod
can handle the next request.

### Validate locally

- Run `terraform -chdir=infra init -backend=false`, `terraform -chdir=infra validate`, and
  `terraform -chdir=infra test`. The Terraform tests use mock providers.
- Run `mvn clean verify` with Java 21. If a parent directory has a colon in its name, run Maven
  from a temporary copy in a path without colons so Java can resolve its classpath.
- Start the regular H2 profile for a quick local demo. For PostgreSQL, create a database owned
  by a login named `registration`, set `SPRING_PROFILES_ACTIVE=cloud`, `DB_URL`, `DB_PASSWORD`,
  `JWT_SECRET`, and `REGISTRAR_PASSWORD`, then run the packaged JAR. Flyway creates the schema
  and sample catalogue. The registrar account is `registrar@example.invalid`. Receipts remain
  disabled unless `RECEIPTS_ENABLED=true`.

### Deploy to a selected GCP project

Use a billing-enabled project and a GCP identity with permissions to manage the project resources,
grant the workload its Secret Manager roles, and act as the deployment service accounts. The GKE add-on mounts runtime settings directly into pods. Set up
a budget alert for the project in Cloud Billing and keep track of spend during the experiment.
Terraform state contains generated demo credentials, so keep the state private.

1. Authenticate `gcloud` and Application Default Credentials for Terraform. Install the GKE
   credential plugin, kubectl, Docker, and Terraform. Copy `infra/terraform.tfvars.example` to
   `infra/terraform.tfvars` and set the project ID. For the first benchmark, set
   `db_machine_type = "e2-small"`.
2. Run `terraform -chdir=infra plan -out=course.tfplan`. Review the plan, then run
   `terraform -chdir=infra apply course.tfplan`. Read `terraform -chdir=infra output -json deployment`
   for the cluster, registry, and VM names.
3. Run `gcloud auth configure-docker REGION-docker.pkg.dev`. Build and push with
   `docker buildx build --platform linux/amd64 --tag IMAGE --push .`, where `IMAGE` is the
   `image_repository` output plus `/course-app:VERSION`. Run `bash deploy/apply.sh IMAGE fixed`
   for the fixed two-pod benchmark or `bash deploy/apply.sh IMAGE hpa` to enable two to six pods.
4. Get cluster credentials with `gcloud container clusters get-credentials CLUSTER --region REGION --project PROJECT`.
   Run `kubectl -n course-registration port-forward service/course-app 8080:80` for a local demo.
   For multi-pod load tests from your own machine, copy `deploy/load-balancer.yaml.example`,
   replace the documentation IP with the test client's public IP and apply the copy.
   This benchmark endpoint uses HTTP. Use synthetic accounts, and apply TLS for public access.
5. Compare the smaller `e2-standard-2` VM with the `e2-standard-8` default using the same workload.
   Review each resize plan for an in-place VM change before applying. The VM will restart and the persistent boot
   disk retains PostgreSQL data. Check readiness before restarting Locust.
6. When grading and demos are finished, remove the benchmark Service first so GKE can release
   its load balancer. Export any results or PDFs you need and empty the private receipts bucket
   before destroying the infrastructure.

### Benchmark protocol

Use the same image, region, test accounts, catalogue and five-second pacing for each VM and
each Kubernetes configuration. Seed accounts before the timed experiment.

```bash
export LOCUST_STUDENT_PASSWORD='replace-with-a-synthetic-password'
python3 loadtest/prepare_users.py http://localhost:8080 400
mkdir -p loadtest/results
locust -f loadtest/locustfile.py --headless --host http://localhost:8080   --users 100 --spawn-rate 20 --run-time 8m --csv loadtest/results/small-fixed-100
```

Use the load balancer address for measurements across pods. For the opening surge, use
`LOCUST_PEAK_USERS=200 LOCUST_PEAK_SECONDS=600 locust -f loadtest/registration_opening.py --headless --host URL`.
This includes one minute each of quiet traffic and cooldown. Start with 10 users, then test 50,
100 and 200 as in Phase 1. Extend the plateaus to 300 and 400 when comparing the larger VM.
For a controlled comparison, use the same starting database snapshot or record the dataset
size and test order with each result. The repeated workload targets 60% browsing and approximately 20% each for registration and
dropping. This keeps a student's active registrations bounded and lets the workload run
repeatedly against the same catalogue. Track actual request mix from Locust.

For each run save per-action p95 latency, requests per second, errors, full-section rejections, GKE
replica counts, and GKE/VM CPU and memory. Track disk I/O and connection or row-lock waits when
diagnosing PostgreSQL. Compare steady-state results after the initial ramp and distinguish
expected full-section rejections from transport failures. Run a separate contention check against the
one-seat `DEMO100` section.

### Designing for 10,000 arrivals

If 10,000 students each submit one registration in 30 seconds, the write arrival rate is
approximately 333 per second. A five-minute intake window changes that to about 33 per second.
Size PostgreSQL from the measured CPU cost of a registration, disk commit latency, and the
distribution of submissions across sections. An illustrative 25 ms of CPU per registration
implies roughly 8.3 vCPU of demand at 333 writes/s, before adding headroom and reads.
Start the scaled benchmark on `e2-standard-8` (8 vCPUs and 32 GB RAM). At a 70% CPU target
and the same assumed cost, it would sustain roughly 224 registrations/s before accounting for
other traffic. Measure CPU time per registration and p95 response time to decide if a larger VM
is needed.

Students receive an immediate result. The app confirms a seat after PostgreSQL commits or
returns an error such as `409 SECTION_FULL`. Registration commands run synchronously, and
PDF generation runs asynchronously after commit.

Registrations for different sections lock different rows. Compare an opening burst spread
across departments with a rush for a single popular section. In both cases, monitor PostgreSQL
CPU, transaction duration, disk commit latency, and row-lock waits. Use those measurements to
size the writer, cap total database connections, and decide whether caching catalogue reads
or shortening the write transaction is the next improvement.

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

1. When a student attempts to register, PostgreSQL locks the student row and then the requested section row
2. Checks current confirmed count vs capacity
3. Saves the confirmed registration and decrements seats in the same transaction, or returns
   `409 SECTION_FULL` when the section has reached capacity
4. The locks release when the transaction ends

This prevents overbooking and lets overlapping requests from the same student see each
other's schedule changes. Existing waitlist records are handled when a confirmed student drops.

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

