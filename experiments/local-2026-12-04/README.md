# Local registration opening, December 4

We ran the portal and PostgreSQL 16 on Docker Desktop. Four Locust processes on the same laptop generated the large workload. These results describe one local application instance. They exclude cloud receipt delivery and the later GKE fixed-versus-HPA comparison.

## Last-seat test

200 distinct students signed in and tried to add ME 120.39. Quick Add returned 35 confirmed registrations and 165 full-section responses. All 200 HTTP submissions completed without a technical error. The database contained 35 confirmed records and zero remaining seats. Page p95 was 960 ms and Quick Add p95 was 620 ms. See [Locust counts](race/stats.csv) and the [inventory check](race/database.txt).

## First-minute opening

The application container had an 8-CPU quota, a 2,200 MiB memory limit and a 28-connection database pool. All 10,000 students signed in before the shared opening time. Their synthetic test accounts used bcrypt cost 7 for setup. Authentication is outside the measured opening interval. Students opened the page, waited 1–6 seconds, then attempted four or five courses. The experiment times the initial page and batch submission; it excludes the browser's subsequent display refresh. The fixture started with 1,200 synthetic sections and 41,965 available seats.

| Measurement | Observed |
|---|---:|
| Page requests sent in the first 60 seconds | 10,000 |
| Successful page responses | 9,851 |
| Quick Add requests sent during the first 60 seconds | 5,807 |
| Quick Add requests sent overall | 9,851 |
| Complete batch responses observed by students | 9,661 |
| Technical failures, preparation page / Quick Add | 149 / 190 |
| Preparation p50 / p95 | 13 s / 26 s |
| Quick Add p50 / p95 | 16 s / 26 s |
| Students with at least one committed seat | 9,556 |
| Confirmed course registrations in PostgreSQL | 36,235 |
| Sections with an inconsistent seat count | 0 |

The clients observed 36,138 added courses, 1,079 consent warnings and 6,259 full sections. PostgreSQL recorded 9,684 committed batches, including 23 for which the client did not observe a complete response. The replay identifier lets a student retrieve the original results after a lost response. We verified this separately by dropping the response after the server processed the POST, reloading the browser and retrying.

The application approached its CPU quota during the opening. Its logs also showed timeouts acquiring database connections. The single instance kept seat counts consistent but left some students waiting tens of seconds. Cloud measurements are needed to see how much an HPA helps with application CPU versus the shared database. An earlier local trial using a JAR that was repackaged while running was discarded. The reported run used an immutable Docker image.

![Observed arrivals and decisions](mixed/opening.png)

[HTTP and per-choice counters](mixed/mixed_stats.csv) · [Database check](mixed/database.txt) · [Distinct students receiving seats](mixed/registrations.csv) · [Docker resource samples](mixed/resources.csv). Each worker's arrival CSV records the second relative to opening. Docker CPU percentages use approximately 100% per logical core, and the PostgreSQL container also served the idle preview database.
