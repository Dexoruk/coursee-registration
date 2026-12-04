# First GKE deployment, December 4

We deployed the Spring Boot portal in `cmpe48a-registration-do26` (Iowa). The cluster used GKE Autopilot with two to six application pods. PostgreSQL ran on a private `e2-small` VM. We ran Locust in the cluster and sent requests through the internal load balancer.

## Registration and receipts

A new student submitted CMPE 150.01, EE 212.01, CMPE 343.01 and IE 306.01 together. The first two were added. The other two returned the instructor-consent and section-full messages. Sending the same request ID again returned the original four results. After adding and then dropping CMPE 150.01, the student could download both PDFs. The application published the changes to Pub/Sub and an Eventarc-triggered function wrote the receipts to the private bucket.

We restored the opening to 10:00 Istanbul time on December 7. A signed-in student could visit the dashboard. Course List Preparation displayed the red closed message and an empty timetable with 84 cells. A direct Quick Add submission returned HTTP 423.

## 200 students competing for 35 seats

All students signed in before the timed burst. Each opened Course List Preparation once and then tried to add one section. The portal was open for these tests. We checked the closed state separately. A full section is a completed business decision. A failed page or HTTP 500 is a technical failure.

In the first run, all 200 students signed in. Seven preparation requests failed. Of the 193 students who reached Quick Add, 35 added ME 120.39, 107 saw a full section, and 51 received an HTTP 500. The application reported timeouts waiting for database connections. We increased the GKE connection-pool wait from 3 to 30 seconds. Each pod kept its eight-connection limit.

[First-run counters and latency in milliseconds](race-initial.json) · [Cloud Monitoring samples](race-initial-resources.csv)

For the repeat, we used 200 new students and ME 120.38, another empty 35-seat section. The same application image, private load balancer, database VM and HPA policy were in use. All 200 students opened the page and submitted Quick Add. The 35 successful registrations each produced their own PDF. The other 165 received the full-section response. The second run happened on a warm cluster. The number of warm pods may also have affected response times and failures.

| Measured at the client | First run | Repeat |
|---|---:|---:|
| Preparation responses completed | 193 / 200 | 200 / 200 |
| Quick Add responses completed | 142 / 193 | 200 / 200 |
| Added / section full | 35 / 107 | 35 / 165 |
| Preparation p95 | 5.3 s | 7.5 s |
| Quick Add p95 | 6.5 s | 6.4 s |

We counted the stored confirmation PDFs by course, section ID and registration ID. Each tested ME 120 section had exactly 35 distinct confirmation files. The two sections remain full in the demo database. The four-course demo uses other sections.

[Repeat counters and latency in milliseconds](race-repeat.json) · [Cloud Monitoring samples](race-repeat-resources.csv) · [Receipt counts](receipt-counts.csv)

The 10,000-student workload has [separate local results](../local-2026-12-04/README.md). The cloud experiment here measured one 200-student burst.
