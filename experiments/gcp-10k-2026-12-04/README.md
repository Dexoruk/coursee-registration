# Registration opening on GKE

[Tuned application: fixed 2, autoscaling 2–6 and pre-warmed 6](scaling.md) · [Presentation chart (PDF)](tuning.pdf) · [PNG](tuning.png)

[Opening bottleneck investigation](tuning.md)

Ten thousand students who had already signed in tried to open Course List Preparation over 60 seconds. A student who reached the page waited 1–6 seconds and submitted four or five choices in one batch. All three trials used the same preferences, 1,200 sections and 41,965 available seats. We kept the same application image, database and receipt pipeline.

[Presentation chart (PDF)](comparison.pdf) · [PNG](comparison.png) · [Method](method.md)

| Measurement | Fixed, 2 pods | HPA, 2–6 pods | 6 ready before opening |
|---|---:|---:|---:|
| Ready pods before opening | 2 | 2 | 6 |
| Page requests sent in first minute | 10,000 | 10,000 | 10,000 |
| Successful page opens | 5,751 | 6,542 | 5,581 |
| Quick Add requests sent in first minute | 5,097 | 5,624 | 4,757 |
| Quick Add requests sent overall | 5,751 | 6,542 | 5,581 |
| Individual choices submitted | 25,878 | 29,439 | 25,115 |
| Complete batch responses by 60 seconds | 4,760 | 5,177 | 3,435 |
| Students seeing at least one successful add by 60 seconds | 4,760 | 5,177 | 3,435 |
| Complete batch responses overall | 5,751 | 6,542 | 5,581 |
| Page failures | 4,249 | 3,458 | 4,419 |
| Quick Add failures | 0 | 0 | 0 |
| Preparation p95, successful requests | 10.34 s | 8.03 s | 18.33 s |
| Quick Add p95, successful requests | 17.10 s | 13.58 s | 26.35 s |
| Page request to complete batch p95, including think time | 31.51 s | 25.52 s | 45.11 s |
| Students awarded at least one seat, database | 5,751 | 6,542 | 5,581 |
| Individual registrations committed, database | 23,802 | 26,996 | 23,114 |
| Sections with inconsistent inventory | 0 | 0 | 0 |

With six pods ready before opening, 3,435 students saw a successful add during the first minute. By the end, PostgreSQL had confirmed seats for 5,581 distinct students (55.81% of the cohort) across 23,114 course registrations. This was 170 fewer students than in the fixed-two trial and 961 fewer than in the HPA trial. Between seconds 22 and 48 every readiness sample showed zero Ready pods. All 4,419 failures happened while connecting to the preparation page. Everyone who submitted Quick Add received the result. Each setting was measured once.

The HPA trial returned 791 more complete batches (7.91 percentage points). At about 22 seconds the requested count reached four, and at 31 seconds it reached six. In both trials the readiness probes timed out and the number of Ready endpoints briefly fell to zero. Only two pods were Ready at the end of the first minute in the HPA trial. All four added pods were observed Ready after the timed arrivals. The last recorded Ready transitions for these pods were at seconds 93 and 97. With one run of each configuration, the measured difference cannot be attributed to the extra pods.

The success denominator is 10,000 distinct students in each trial. A full-section or instructor-consent response counts as a completed decision. A student whose preparation page failed could not submit the courses. Each p95 here describes requests that succeeded. The underlying student traces also include failures and their elapsed times.

[Aggregate measurements](summary.json) · [Fixed replica timeline](fixed/replicas.csv) · [HPA replica timeline](hpa/replicas.csv) · [Fixed database audit](fixed/database.json) · [HPA database audit](hpa/database.json) · [Six-pod readiness before opening](warm6/before-opening.json) · [Six-pod replica timeline](warm6/replicas.csv) · [Six-pod database audit](warm6/database.json)

The six-pod trial published all 23,114 confirmation events to Pub/Sub. We then removed the temporary six-pod deployment and load generators. PDF creation runs asynchronously. [Final outbox and inventory check](warm6/drained.json)

## Receipt and cost checkpoint for the first two trials

The two trials committed 50,798 registrations in total. After the timed measurements, the publishers sent all 50,798 receipt events to Pub/Sub. We verified an empty database outbox for [fixed](fixed/drained.json) and [HPA](hpa/drained.json), then removed the temporary clients, deployments and experiment Services. At 16:21 UTC, Cloud Storage held 11,540 of the expected PDFs. Receipt generation was still running. The receipt service also reported 4xx and 5xx responses during the burst, and Eventarc was configured to retry. These background requests are separate from Quick Add. [Stored receipts at the checkpoint](stored-pdfs-snapshot.json)

Using minute-level Cloud Monitoring samples and Iowa list rates, the observed experiment pods account for about USD 0.08 and the receipt service for about USD 0.11 through the monitoring checkpoint. The function estimate uses 1 vCPU, approximately 0.5 GiB, reported billable instance seconds, and the observed request count. Monitoring data can arrive late. Writing one Standard Storage object for each successful registration adds about USD 0.25 in Class A operations before free allowances. The final project bill also includes subsequent retries, messaging, logs, networking and the existing demo infrastructure. [Usage snapshot](usage-snapshot.json) · [GKE prices](https://cloud.google.com/kubernetes-engine/pricing) · [Cloud Run prices](https://cloud.google.com/run/pricing) · [Cloud Storage prices](https://cloud.google.com/storage/pricing)
