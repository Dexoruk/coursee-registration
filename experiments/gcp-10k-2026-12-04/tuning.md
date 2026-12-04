# Why did six pre-warmed pods lose to two?

In the original six-pod trial, 4,419 students failed to connect to the preparation page. Every student who reached Quick Add received a result. All six app pods were running, but none was Ready at any sample from 22 to 48 seconds after opening. With two pods, the first zero-Ready sample came about four seconds later. The earlier loss of all service endpoints helps explain why the six-pod run served 170 fewer students. Each configuration ran once.

## What happened under load

The readiness endpoint executes a PostgreSQL query using the same connection pool as course registration. With the original threshold, three failed probes could remove a pod from service. We first changed only that threshold from 3 to 12. Page opens rose from 5,581 to 9,926, but 3,339 of the students who sent Quick Add did not receive a valid response. PostgreSQL ultimately awarded seats to 9,668 students, while only 6,587 received confirmation during the test.

From seconds 10–60, a median of 38 of the 48 app database sessions were waiting on row locks. Each batch held exclusive section locks across its eligibility checks and course registrations. Even when the popular 35-seat section had sold out, each new applicant still waited for an exclusive lock. A quarter of the cohort included that section in its choices.

## What we changed

The server now takes compatible read locks when a section is full or requires consent. PostgreSQL rechecks that condition when taking the lock. If a drop has freed a seat, the request takes a write lock before allocating it. All batches acquire locks in section ID order. The app also reads the student's schedule once per batch, loads prerequisites before taking section locks and retrieves the optional course catalogue when a student opens it. We tested those app changes together, so the experiment measures their combined effect. The new trial kept the 12-failure readiness threshold, the same six pods and the same database VM.

| Measurement | Original six | Probe change only | Probe and app changes |
|---|---:|---:|---:|
| Students attempting the page in the first minute | 10,000 | 10,000 | 10,000 |
| Students who opened the page | 5,581 | 9,926 | 9,996 |
| Students who received a batch decision | 5,581 | 6,587 | 9,996 |
| Students who saw a successful add by 60 seconds | 3,435 | 2,874 | 5,234 |
| Students who saw a successful add by the end | 5,581 | 6,587 | 9,787 |
| Distinct students with a seat in PostgreSQL | 5,581 | 9,668 | 9,787 |
| Individual confirmed course registrations | 23,114 | 36,506 | 36,731 |
| Quick Add p95 among valid responses | 26.35 s | 61.79 s | 34.62 s |
| Median database sessions waiting on row locks, seconds 10–60 | Unmeasured | 38 | 3 |
| Sections with inconsistent inventory | 0 | 0 | 0 |

In the final run, four students timed out opening the page. Everyone who submitted Quick Add received a decision. Of those students, 166 had only full sections and 43 received a mix of full-section and consent-required responses. The application respected each section's seat limit. The new six-pod run served 4,206 more students who secured a seat than the original six-pod run. Its successful Quick Add requests still had a 34.62-second p95 under the higher admitted load.

The first-minute count measures when students received their first successful batch response. The database audit measures final committed seats. Each student arrived once in the first minute, waited 1–6 seconds after loading the page, and made one batch submission. The timed run ends at the Add response. Subsequent browser refreshes and PDF downloads are outside that measurement.

[Tuned scaling comparison (PDF)](tuning.pdf) · [PNG](tuning.png) · [Test method](method.md) · [Aggregate results](summary.json) · [Database audit](tuned6/database.json) · [Probe-only lock samples](grace6/db-activity.json) · [Tuned lock samples](tuned6/db-activity.json)

We deployed the tested image to the course portal and verified its health endpoint.
The portal uses its normal HPA range of two to six pods. Both test outboxes drained
before we removed the temporary application pods and load generators. The outbox
audit covers publishing to Pub/Sub. PDF rendering continues asynchronously.
[Final tuned audit](tuned6/drained.json) · [Final probe-only audit](grace6/drained.json)
