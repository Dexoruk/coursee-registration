# GCP opening experiment

We used the course project's Iowa GKE Autopilot cluster, the deployed Spring Boot application image `bb69d19`, the existing private PostgreSQL 15 VM (`e2-small`), and the live Pub/Sub receipt pipeline. Each application pod requested 0.5 vCPU and 1 GiB. The connection pool held up to eight database connections per pod, with a 30-second acquisition timeout. All three runs sent HTTP traffic through a private Kubernetes ClusterIP Service to the experiment pods. The normal demo portal used its own Service and database schema.

We ran the fixed two-pod configuration first. The second trial used the same deployment settings and a CPU-based horizontal pod autoscaler, with a minimum of two, a maximum of six, and a target of 60% of requested CPU. We enabled it after preauthentication. In the third trial we provisioned six fixed pods before login and verified six Ready service endpoints. All three trials had separate PostgreSQL schemas on the same VM. Each started with the same 1,200 sections, 41,965 available seats, and zero registrations. Receipt IDs occupied disjoint ranges so that all three experiments could use the real private receipt bucket.

Four GKE clients (two requested vCPUs and 3 GiB each) shared the 10,000 student indices. Each used the ordinary web login, kept its own session per student and released its idle TCP connections. The synthetic password hashes used bcrypt cost 5 to shorten setup. After the last login we allowed 75 seconds for the application to settle. The fixed-two and HPA trials started with two Ready pods. The pre-scaled trial started with six Ready and Available pods and kept the desired count at six. Traffic was synchronized to a common UTC second per trial. The isolated registration page was already open when measurement began.

Student *i* was scheduled to request the page at 60 × *i* / 10,000 seconds after opening. After a successful page response, the student waited a deterministic 1–6 seconds and sent one four- or five-choice batch. All three trials used the same student indices, six departments and choice generator. One quarter of students included CMPE 150.01. The clients made one attempt per page and batch. Some requests therefore never reached Quick Add. Each trial had 45,000 planned choices. Page and Add read timeouts were 45 and 60 seconds, respectively, with an eight-second connection timeout.

The timed observations end at the Quick Add response. The traces record one row per student, including send time, latency, validated outcomes or failure type. A complete batch can include a full section or a consent warning. The database audit counts committed registrations and unique students with seats and checks each section's remaining inventory. PDF generation continues asynchronously. Kubernetes replica samples were taken about every four to five seconds. Cloud Monitoring resource samples are minute-level observations. There was one trial per configuration.

The clients used the [GKE worker](../../loadtest/gke-pair/worker.py) and the application-specific [choice generator](../../loadtest/quick_add.py). To recalculate the summary from the saved student traces and SQL checks, run the following from the repository root.

```sh
python3 loadtest/gke-pair/summarize.py experiments/gcp-10k-2026-12-04
```

To regenerate the presentation chart from the three traces, run `python3 loadtest/gke-pair/plot_comparison.py experiments/gcp-10k-2026-12-04` with Matplotlib installed.


## Follow-up with six pre-warmed pods

We repeated the same student schedule twice using two fresh schemas. The first run
(`grace6`) used the original image with a readiness failure threshold of 12
instead of 3. The probe still checks PostgreSQL every 5 seconds and times out
after 2 seconds. The second run (`tuned6`) kept this setting and used the
application built from the changes in `62c42c6`, tagged `opening-shared-20261204`
(digest `sha256:14f6cd061d909bd6e42bcbf0a724ed6c5ec4c3887881071a50d752972f77d2a4`).
The app takes compatible read locks for sections that cannot allocate a seat,
and rechecks eligibility for the lock in PostgreSQL. An available seat always
requires a write lock. Batches still lock sections in ascending ID order.
The app loads the student's active registrations once per batch and fetches course
prerequisites before locking sections. The optional course catalogue is now
requested when opened.

In each follow-up, a separate database observer sampled `pg_stat_activity`
every two seconds. Only sessions tagged with that run's PostgreSQL application
name were counted. The saved data contain counts by state, wait event and
query category. A row-lock wait counts an active locking statement waiting on
`tuple` or `transactionid`. We compare samples from second 10 up to second 60.
The observer cannot identify a specific contested section from these aggregates.
The two follow-ups used the same database VM, six application pods, four
clients, connection pools, timeouts and choices. Each configuration ran once.

Regenerate the tuned-image scaling chart with
`python3 loadtest/gke-pair/plot_tuning.py experiments/gcp-10k-2026-12-04`.

GKE evicted a load-generator pod during the first tuned preauthentication setup.
The job ended before the opening signal, so that setup generated no measured
page or Add requests. We restarted all four clients, protected their pods from
voluntary autoscaler eviction for the lifetime of the job, and verified their
readiness again before release. This reused the isolated tuned schema after
login-only traffic. The starting audit records zero enrollments and zero
committed batches. Previous login sessions may still have existed.

## Comparing pod counts on the tuned image

The fixed-two and autoscaling trials used the same tuned application digest as
the six-pod run. Each used a fresh schema with the same seat inventory, a
separate registration ID range, the same four GKE clients and the same
deterministic student choices and deadlines. We enabled the CPU-based HPA
after the 75-second post-login idle period and verified two Ready pods before
the start signal. The target was 60% of requested CPU, with a range of two to
six pods. For the fixed-two trial the replica count stayed at two through
the last client response and the first database audit. We used additional
publisher replicas only after that audit to drain the receipt outbox. We waited
for that outbox to drain before starting the HPA trial.

We reused the earlier six-pod measurement. Its separate database wait sampler
was used for the lock investigation. The two new trials collected client
traces, Kubernetes readiness and database inventory. Each configuration ran
once on the same shared-core database VM.

GKE preempted one fixed-two load client during an initial login setup. That
job ended before the opening signal. We restarted all four load clients,
verified all 10,000 sessions and audited the untouched enrollment inventory
before the measured run. The interrupted setup may have left login sessions.
