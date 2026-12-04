# Registration opening on the tuned application

We compared two fixed pods, two pods with CPU-based autoscaling up to six, and six pods ready before registration opened. All three configurations ran the same application build. The same 10,000 students arrived over one minute and had 45,000 course choices between them.

| Measurement | Fixed 2 | Autoscaling 2–6 | 6 pre-warmed |
|---|---:|---:|---:|
| Page requests in first minute | 10,000 | 10,000 | 10,000 |
| Students who opened the page | 10,000 | 8,842 | 9,996 |
| Students who submitted Quick Add | 10,000 | 8,842 | 9,996 |
| Students who received a batch result | 10,000 | 8,842 | 9,996 |
| Students who saw a successful add by 60 s | 9,333 | 3,954 | 5,234 |
| Students who saw a successful add by the end | 9,811 | 8,821 | 9,787 |
| Distinct students with a seat in PostgreSQL | 9,811 | 8,821 | 9,787 |
| Individual confirmed course registrations | 36,739 | 34,494 | 36,731 |
| Page failures | 0 | 1,158 | 4 |
| Quick Add failures | 0 | 0 | 0 |
| Students whose choices were all rejected | 189 | 21 | 209 |
| Successful Quick Add p95 | 2.71 s | 45.48 s | 34.62 s |
| Sections with inconsistent seat counts | 0 | 0 | 0 |

## What starting with six changed

Compared with fixed two, the pre-warmed run had 4,099 fewer students see a successful add within 60 seconds. The final database audit counted 24 fewer distinct students with a seat.

Compared with autoscaling, the pre-warmed run had 1,280 more students see a successful add within 60 seconds. The final database audit counted 966 more distinct students with a seat.

In the autoscaling run, 1,158 students timed out while loading the registration page. Of those who submitted a batch, 8,842 received all their course decisions.

The HPA targeted 60% CPU. Its first sampled request for more than two pods came at 17.6 seconds. The first new pod became Ready at 58.0 seconds. The deployment's first sample with more than two Ready pods was at 61.6 seconds.

Each configuration ran once. The six-pod result comes from the earlier tuned run. Page requests were scheduled within the first minute and responses could arrive later. A full section or a consent requirement is a completed decision. A client can time out after the server commits a registration.

[Presentation figure (PDF)](tuning.pdf) · [PNG](tuning.png) · [Development and debugging summary (PDF, Turkish)](registration-journey.pdf) · [Experiment setup](method.md) · [Per-pod readiness observations](tunedhpa/pod-transitions.csv) · [Aggregate results](summary.json)
