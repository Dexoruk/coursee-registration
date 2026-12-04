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
