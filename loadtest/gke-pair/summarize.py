"""Summarize paired student traces and database checks for the presentation."""
import collections
import csv
import gzip
import json
import math
from pathlib import Path
import sys


def percentile(values, quantile=0.95):
    return sorted(values)[math.ceil(quantile * len(values)) - 1] if values else None


def summarize(directory):
    with gzip.open(directory / 'students.jsonl.gz', 'rt') as file:
        rows = [json.loads(line) for line in file]
    assert len(rows) == len({r['student'] for r in rows}) == 10000
    assert sum(r['choices'] for r in rows) == 45000
    db = json.loads((directory / 'database.json').read_text())
    initial = json.loads((directory / 'initial.json').read_text())
    assert initial['initial_seats'] == initial['seats_left'] == 41965
    assert initial['confirmed'] == initial['committed_batches'] == 0
    assert db['inconsistent_sections'] == 0
    assert db['confirmed'] + db['seats_left'] == initial['initial_seats']
    page_ok = [r for r in rows if r.get('page_ok')]
    submitted = [r for r in rows if 'add_at' in r]
    observed = [r for r in submitted if 'outcomes' in r]
    assert len(page_ok) == len(submitted)
    counts = collections.Counter(o for r in observed for o in r['outcomes'])
    assert counts['ADDED'] <= db['confirmed']
    assert len(observed) <= db['committed_batches'] <= len(submitted)
    replicas = list(csv.DictReader((directory / 'replicas.csv').open()))
    starting_pods = int(replicas[0]['desired'])
    assert int(replicas[0]['ready']) == starting_pods
    if directory.name in {"zone2", "zonehpa", "zone6"}:
        target = "us-central1-a"
        metadata = json.loads((directory / "deployment.json").read_text())
        assert metadata["database_zone"] == target
        for key in ("app_selector", "client_selector"):
            assert metadata[key]["topology.kubernetes.io/zone"] == target
        observed_pods = json.loads((directory / "placement.json").read_text()).values()
        assert all(p["zone"] == target for p in observed_pods)
        assert sum(p["role"] == "client" and p["initial"] for p in observed_pods) == 4
        assert sum(p["role"] == "app" and p["initial"] for p in observed_pods) == starting_pods
        assert starting_pods == (6 if directory.name == "zone6" else 2)
        assert all(int(r["desired"]) == starting_pods for r in replicas if float(r["seconds_from_open"]) <= 0)
        if directory.name == "zonehpa":
            assert metadata["hpa"]["minReplicas"] == 2 and metadata["hpa"]["maxReplicas"] == 6
            assert all(2 <= int(r["desired"]) <= 6 for r in replicas)
        else:
            assert all(int(r["desired"]) == starting_pods for r in replicas)

    def first_scaled(field):
        return next((float(r['seconds_from_open']) for r in replicas if int(r[field]) > starting_pods), None)
    with_seat = [r for r in observed if 'ADDED' in r['outcomes']]
    return {
        'students':len(rows),
        'starting_ready_pods':starting_pods,
        'students_observing_seat_by_60s':sum(0 <= r['completed_at'] < 60000 for r in with_seat),
        'students_observing_seat':len(with_seat),
        'first_minute_pages':sum(0 <= r['page_at'] < 60000 for r in rows),
        'last_page_sent_ms':max(r['page_at'] for r in rows),
        'pages_ok':len(page_ok),
        'page_failures':len(rows)-len(page_ok),
        'batches_sent':len(submitted),
        'first_minute_batches_sent':sum(0 <= r['add_at'] < 60000 for r in submitted),
        'choices_sent':sum(r['choices'] for r in submitted),
        'batches_observed':len(observed),
        'students_observing_only_rejections':len(observed) - len(with_seat),
        'add_failures':len(submitted)-len(observed),
        'first_minute_batches_observed':sum(r['completed_at']<60000 for r in observed),
        'outcomes_observed':dict(counts),
        'page_success_p95_ms':percentile([r['page_ms'] for r in page_ok]),
        'add_success_p95_ms':percentile([r['add_ms'] for r in observed]),
        'page_all_p95_ms':percentile([r['page_ms'] for r in rows]),
        'add_all_p95_ms':percentile([r['add_ms'] for r in submitted]),
        'student_success_p95_ms':percentile([r['completed_at']-r['page_at'] for r in observed]),
        'page_failure_causes':dict(collections.Counter(str(r.get('page_error', r.get('page_status'))) for r in rows if not r.get('page_ok'))),
        'add_failure_causes':dict(collections.Counter(str(r.get('add_error', r.get('add_status'))) for r in submitted if 'outcomes' not in r)),
        'peak_desired_pods':max(int(r['desired']) for r in replicas),
        'peak_ready_pods':max(int(r['ready']) for r in replicas),
        'first_scale_request_s':first_scaled('desired'),
        'first_extra_ready_s':first_scaled('ready'),
        'database':db
    }


if __name__ == '__main__':
    root=Path(sys.argv[1])
    modes = ['fixed', 'hpa', 'warm6', 'grace6', 'tuned6', 'tuned2', 'tunedhpa', 'zone2', 'zonehpa', 'zone6']
    result = {mode: summarize(root / mode) for mode in modes}
    (root/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
