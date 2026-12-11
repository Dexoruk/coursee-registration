# Course registration at opening time on Google Cloud

CMPE 48A Cloud Computing term project by Doruk Okur and Ömer Taha Örnek.

At Boğaziçi, course registration opens at a fixed time and most students try to add their
courses in the first minute. We deployed a Spring Boot registration portal on Google Cloud
and asked: if 10,000 students arrive in the first minute, how should the web application run
on Kubernetes so that the most students get a seat? We compared six ready pods, two fixed
pods and CPU autoscaling (2 to 6 pods) with Locust. Six ready pods gave 9,751 of 10,000
students a seat on average, autoscaling 5,503.

| Deliverable | Where |
|---|---|
| Report | [docs/final-report.pdf](docs/final-report.pdf) |
| Slides | [docs/presentation.pdf](docs/presentation.pdf) ([PowerPoint](docs/presentation.pptx)) |
| Demo video (1:42) | [youtu.be/_oNpStSHX9E](https://youtu.be/_oNpStSHX9E) |
| Replicate the setup | [Deploy to a selected GCP project](#deploy-to-a-selected-gcp-project) |
| Rerun the experiments | [Reproducing the experiments](#reproducing-the-experiments) |

### How the course requirements map to this repository

| Requirement | Implementation |
|---|---|
| Containerized workloads on Kubernetes, scalable | GKE Autopilot Deployment with a Horizontal Pod Autoscaler (2 to 6 pods): [deploy/app.yaml](deploy/app.yaml), [deploy/hpa.yaml](deploy/hpa.yaml) |
| Virtual machine with a functional role | PostgreSQL 15 on an e2-small Compute Engine VM holds seats, registrations and sessions: [infra/database.tf](infra/database.tf) |
| Serverless function | A 2nd-gen Cloud Function, triggered through Pub/Sub, writes each registration receipt PDF to a private bucket: [functions/receipts](functions/receipts), [infra/receipts.tf](infra/receipts.tf) |
| Locust performance tests | Student workload [loadtest/quick_add.py](loadtest/quick_add.py), distributed Locust on GKE [loadtest/gke-pair/locust_run.py](loadtest/gke-pair/locust_run.py) |
| Results and charts | [experiments/](experiments) (raw data per run) |
| Terraform (bonus) | [infra/](infra): VPC, GKE, VM, Pub/Sub, function, buckets, IAM, secrets |

### Repository layout

- `src/`: the Spring Boot application (forked from [nassimnasr/coursee-registration](https://github.com/nassimnasr/coursee-registration); Quick Add, the opening gate, receipts and the cloud profile are ours)
- `infra/`: Terraform for the whole GCP project
- `deploy/`: Kubernetes manifests and the deploy and portal scripts
- `functions/receipts/`: the receipt Cloud Function
- `loadtest/`: Locust scripts and the experiment runners
- `experiments/`: measured runs and charts
- `docs/`: report and slides

Run the portal locally with `docker compose -f compose.preview.yaml up --build -d` and open
`http://localhost:8480`. [OPENING.md](OPENING.md) describes the student portal and the opening.

## The application

The upstream project is a secure course registration system built with Spring Boot 3.x,
featuring dual authentication (session-based for the web UI and JWT for the REST API),
concurrency-safe registration and event-driven email notifications.

### Features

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

### Tech Stack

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
   `infra/terraform.tfvars` and set the project ID. The example keeps the database on an
   `e2-small` VM, the size every experiment in the report used.
2. Run `terraform -chdir=infra init`, then `terraform -chdir=infra plan -out=course.tfplan`. Review the plan, then run
   `terraform -chdir=infra apply course.tfplan`. Read `terraform -chdir=infra output -json deployment`
   for the cluster, registry, and VM names.
3. Run `gcloud auth configure-docker REGION-docker.pkg.dev`. Build and push with
   `docker buildx build --platform linux/amd64 --tag IMAGE --push .`, where `IMAGE` is the
   `image_repository` output plus `/course-app:VERSION`. Run `bash deploy/apply.sh IMAGE fixed`
   for the fixed two-pod benchmark or `bash deploy/apply.sh IMAGE hpa` to enable two to six pods.
4. Open the GKE portal on your computer with
   `bash deploy/open-portal.sh PROJECT_ID`, then visit
   [the student portal](http://127.0.0.1:8486/). The tunnel uses a temporary kubeconfig.
   For load tests, send traffic from the project VPC to the internal load balancer.
   Get its address from the course cluster with
   `kubectl -n course-registration get service course-portal`.
5. When grading and demos are finished, delete the `course-portal` Kubernetes Service first so GKE can release
   its load balancer. Export any results or PDFs you need and empty the private receipts bucket
   before destroying the infrastructure.

### Reproducing the experiments

All experiments use the same opening: 10,000 students who are already signed in arrive
evenly over the first 60 seconds after registration opens. Each one loads the course list
preparation page, thinks for 1 to 6 seconds, and sends one Quick Add with 4 or 5 choices.
There are 1,200 sections with 41,965 seats. Every run gets its own PostgreSQL schema, which
Flyway creates. The application pods run on one dedicated node and the load generators on
two other nodes, all in `us-central1-a` next to the database VM. After each run, an audit
counts the students with a confirmed seat in the database and checks that no section lost
or gained seats.

Requirements: the deployed infrastructure, `kubectl` pointed at the cluster
(`gcloud container clusters get-credentials course-reg --region us-central1 --project PROJECT`),
Python 3 with `matplotlib`, and `htpasswd` for the synthetic students' password hashes.
The scripts pin the application image digest and the Locust image. Build the Locust image
from `loadtest/` with
`docker buildx build --platform linux/amd64 -t REGION-docker.pkg.dev/PROJECT/course-reg-app/opening-locust:2.46.7 --push loadtest`.
The scripts default to the team project `cmpe48a-registration-do26`, its database address and
the application image digest the report measured. For another project set `PROJECT`,
`DB_HOST` (the `database_host` value of `terraform -chdir=infra output -json deployment`) and
`IMAGE` (the application image you pushed in step 3), and push the Locust image to that
project's registry as above.

| Experiment | Command | Results |
|---|---|---|
| Main series: fixed 2 pods, HPA 2-6, 6 ready pods, 8 connections per pod | `POOL=8 python3 loadtest/gke-pair/opening_run.py ROUND c8` (also `fh` and `f6`) | `experiments/gcp-10k-matched-2026-12-05` (30 runs) |
| Diagnosis: thread dumps and PostgreSQL samples, fixed 2 pods | `python3 loadtest/gke-pair/diagnosis_run.py r1` | `experiments/gcp-10k-diagnosis-2026-12-06` |
| 8 against 24 database connections per pod | `bash loadtest/gke-pair/opening_series.sh` | `experiments/gcp-10k-pool-2026-12-06` |
| Same opening driven by distributed Locust (1 master, 4 workers) | `POOL=8 python3 loadtest/gke-pair/locust_run.py 04 c8` (also `fh` and `f6`) | `experiments/gcp-10k-locust-2026-12-06` |
| Quick Add with one transaction per choice (commit `28c07ea`, reverted) | `POOL=8 IMAGE=<image built from 28c07ea> OUT_ROOT=experiments/gcp-10k-lockfix-2026-12-06 python3 loadtest/gke-pair/locust_run.py 05 c8` (also `fh` and `f6`) | `experiments/gcp-10k-lockfix-2026-12-06` |

Modes: `c8` is fixed 2 pods with 8 connections each; `f2`, `fh` and `f6` are fixed 2 pods,
HPA 2 to 6 pods and 6 ready pods with 24 connections each. Set `POOL=8` to run `fh` and
`f6` with 8 connections, as in the main series. `IMAGE` and `OUT_ROOT` choose another
application image and results folder. Runs that did not count are kept under `excluded/`
with the reason. Run one opening at a time: the runs share
the application node and the database. One opening takes 10 to 15 minutes.

Each run folder holds the per-student results (`students.jsonl.gz`), the database audit
(`database.json`), replica counts every 3 seconds (`replicas.csv`), PostgreSQL connection
states every 2 seconds (`postgres.jsonl`) and the application logs. Draw the charts with:

```bash
python3 loadtest/gke-pair/plot_matched.py experiments/gcp-10k-matched-2026-12-05
python3 loadtest/gke-pair/plot_diagnosis.py experiments/gcp-10k-diagnosis-2026-12-06/run-r1/diag2
python3 loadtest/gke-pair/plot_pool.py experiments/gcp-10k-pool-2026-12-06
python3 loadtest/gke-pair/plot_locust.py experiments/gcp-10k-locust-2026-12-06
python3 loadtest/gke-pair/plot_lockfix.py experiments/gcp-10k-locust-2026-12-06 experiments/gcp-10k-lockfix-2026-12-06
```

PostgreSQL allows 200 connections (`infra/postgres-startup.sh.tftpl`). The VM applies the
setting at every boot, so after changing it run `terraform apply` and reset the VM.

The smaller local Locust files (`loadtest/locustfile.py`, `loadtest/registration_opening.py`)
are the Phase 1 workloads for a single machine and are not used in the report.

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
- Registration rules: full sections, prerequisites, schedule conflicts, one section per course
- Quick Add batches and replayed submissions
- JWT authentication filter
- Kubernetes probe endpoints answering without a session

## License

MIT  mit

