# Course registration opening

## Open the portal on your laptop

Run `docker compose -f compose.preview.yaml up --build -d` and open http://localhost:8480. The preview includes PostgreSQL. Use **Enter as demo student** to get an isolated student session. **Start 30-second demo** sets the shared opening time. Click **Course List Preparation** immediately to see the red closed notice and empty Monday–Saturday timetable. Return via **Main Page** and try again after 30 seconds. The other portal tiles reproduce the reference layout. Course List Preparation and Courses & Final Schedule are the working academic modules.

Try these four rows in one Quick Add on a fresh fixture:

| Abbreviation | Code | Section | Expected result |
|---|---:|---:|---|
| CMPE | 150 | 01 | Added |
| EE | 212 | 01 | Added |
| CMPE | 343 | 01 | Instructor consent required |
| IE | 306 | 01 | Section full |

Repeating the same submission returns its saved outcomes. A new page starts a new submission. Confirmed seats appear in Courses Selected. Use **Manage courses and confirmation files** to drop a course. The preview supports registration and drops. GCP additionally delivers the registration and drop PDFs through the private receipt bucket.

## GCP deployment

Use the deployment steps in [README.md](README.md#deploy-to-a-selected-gcp-project). The team project ID is `cmpe48a-registration-do26`. Pass the project explicitly to gcloud. Set `TF_VAR_project_id` for Terraform. Never use another project's state directory. Keep the standard deployment profile `cloud` on GKE. The passwordless preview and its timer are enabled separately by Docker Compose.

Set `REGISTRATION_OPENS_AT` to the desired ISO-8601 UTC timestamp before running `deploy/apply.sh`. Its default, 2026-12-07T07:00:00Z, corresponds to 10:00 in Istanbul on December 7. The portal stays available before opening. Accessing the preparation page shows the closed timetable and submitting a registration returns HTTP 423. A registrar can visit `/registrar/opening` and start a countdown from the actual presentation slot. The override is stored once in PostgreSQL and survives restarts and replica changes.

Terraform provisions GKE Autopilot, the private PostgreSQL VM, Artifact Registry, Pub/Sub, the second-generation receipt function and private storage. Use the internal load balancer from inside the course VPC for cross-pod measurements. Port-forwarding a Service is suitable for demonstrating the UI, but pins traffic to a single backing pod.

## Dataset

The engineering catalogue has 30 courses from six departments. Codes and titles follow the university catalogues. Forty numbered sections per course provide an experimental pool of 1,200 sections for the large run. Section counts, timetables, quotas, consent flags and student choices are synthetic. Section 01 of IE 306 starts with zero available seats. The 35-seat race uses ME 120.39 by default. Set `RACE_SECTION` to another fresh, 35-seat ME 120 section to repeat the race without clearing earlier registrations. Section 40 requires instructor consent.

Sources: [Computer Engineering](https://cmpe.bogazici.edu.tr/tr/undergraduate/curriculum/), [Electrical and Electronics Engineering](https://mecha.ee.bogazici.edu.tr/undergraduate-courses), [Industrial Engineering](https://ie.bogazici.edu.tr/undergraduate-courses), [Civil Engineering](https://ce.bogazici.edu.tr/en/pages/undergraduate-course-descriptions/1001), [Chemical Engineering](https://che.bogazici.edu.tr/en/pages/curriculum/7186), [Mechanical Engineering](https://me.bogazici.edu.tr/en/pages/undergradute-courses-catalog/2591).

## Locust opening experiment

Use a dedicated experiment database. Preserve the demo data. Seed students ahead of time. The web workload signs in through the normal form and keeps each student's own session and CSRF token. The setup requests are reported separately. Use a fresh fixture prefix for provisioning, and share the same values across workers.

```bash
export HOST=http://localhost:8480
export FIXTURE_PREFIX=openingA
export FIXTURE_PASSWORD="$(openssl rand -hex 24)"
export OPENING_USERS=200 OPENING_SCENARIO=race WORKER_COUNT=1
python -m pip install locust==2.46.7 requests
python loadtest/seed_opening.py "$HOST" --count "$OPENING_USERS"
export OPENING_EPOCH=$(($(date +%s)+120))
export OPENING_RESULTS="$PWD/loadtest/results/race"
mkdir -p "$OPENING_RESULTS"
locust --headless --only-summary -f loadtest/quick_add.py --host "$HOST" \
  -u "$OPENING_USERS" -r 10 -t 4m --csv "$OPENING_RESULTS/race"
```

Schedule the portal to open at the same UTC epoch as the workers using the registrar timer or the deployment configuration. Keep worker clocks synchronized. For the race, check that 200 Quick Add requests produce 35 ADDED, 165 SECTION_FULL, zero technical errors and exactly 35 confirmed database rows. After a race verify the database independently using `psql -f loadtest/check_opening.sql`.

For the large experiment, provision 10,000 distinct fixture students. Set `OPENING_SCENARIO=mixed`, `OPENING_USERS=10000`, `WORKER_COUNT=4`, and use `--processes 4` on a Unix load host or start four workers and one master. With multiple hosts, collect the per-worker arrival CSVs from each machine. Choose the preauthentication interval based on a measured login rate with headroom; the last student must be ready before its assigned slot. For instance, 15 users/s takes over 11 minutes to start 10,000 users. Include the preparation interval, the 60-second opening and time for outstanding requests in the run time.

Each student opens Course List Preparation once in the first minute, waits 1–6 seconds, then sends a single batch of four or five choices. The 25% popular-course group includes CMPE 150.01 as one of its choices. Six departments are represented, and requests and their choices are counted independently. The target is 10,000 page arrivals, 10,000 batches and 45,000 choices. Report achieved arrivals per second from the worker CSVs, plus setup failures, late arrivals, HTTP failures, per-choice decisions and p50/p95/p99 latency by endpoint. Locust's aggregate includes business-result counters and setup requests. Use each endpoint row when reporting HTTP latency or errors.

For the fixed/HPA comparison, run the same deterministic choices twice. Wait for the function outbox to drain, then use `psql -v fixture_prefix=openingA -f loadtest/reset_fixture.sql` in the experiment database to release seats belonging to the fixture and clear its prior submissions. This keeps the accounts for the next run. Start both runs with two Ready application pods and record the replica count over time. Use the same database VM size and load-generator setup.

For resource samples install `google-cloud-monitoring`, then run `python loadtest/collect_cloud.py PROJECT CLUSTER VM_NUMERIC_ID START_UTC END_UTC samples.csv` after Monitoring has ingested the samples. The export includes container CPU cores and memory bytes and VM CPU fraction and used-memory percentage. The VM memory series requires a running Ops Agent. Compare those samples with traffic and latency, and record actual project costs and remaining credit separately.

## Measured results

See [the 10,000-student GKE comparison and presentation figure](experiments/gcp-10k-2026-12-04/README.md).

See [the GCP deployment and 200-student results](experiments/gcp-2026-12-04/README.md).

See [the local results, chart and database checks](experiments/local-2026-12-04/README.md).

## Cost assumptions

Two full 10,000-student runs can attempt 90,000 course choices in total. Only committed adds and drops produce receipt events. Function retries also count as invocations. The Phase 1 allowance of 10,000 function calls should be revisited using observed successful registrations. For scale, 90,000 executions at one active second each, 1 vCPU and 0.5 GiB would cost about USD 2.27 in active CPU and memory at Iowa request-based list rates before free tiers. This example excludes request fees, networking, builds, storage and GKE/VM runtime. Use measured billable time and billing reports in the final report. [Cloud Run pricing](https://cloud.google.com/run/pricing)
