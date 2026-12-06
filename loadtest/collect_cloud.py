"""Export GKE and database resource samples for a single experiment (UTC)."""

import argparse
import csv
import re
from datetime import datetime
from google.cloud import monitoring_v3 as monitoring


def main():
    p = argparse.ArgumentParser()
    for name in ("project", "cluster", "instance_id", "start", "end", "output"):
        p.add_argument(name)
    p.add_argument("--pod-prefix", help="Limit application samples to pods from one deployment.")
    args = p.parse_args()
    start, end = [
        datetime.fromisoformat(x.replace("Z", "+00:00")) for x in (args.start, args.end)
    ]
    if start.tzinfo is None or end.tzinfo is None or start >= end:
        p.error("Use two increasing timestamps with UTC offsets.")
    client = monitoring.MetricServiceClient()
    pods = (
        f'resource.type="k8s_container" AND resource.labels.cluster_name="{args.cluster}" '
        'AND resource.labels.namespace_name="course-registration" AND resource.labels.container_name="app"'
    )
    if args.pod_prefix:
        if not re.fullmatch(r"[a-z0-9-]+", args.pod_prefix):
            p.error("Use a Kubernetes pod prefix.")
        pods += f' AND resource.labels.pod_name = starts_with("{args.pod_prefix}")'
    vm = f'resource.type="gce_instance" AND resource.labels.instance_id="{args.instance_id}"'
    metrics = [
        (
            "kubernetes.io/container/cpu/core_usage_time",
            pods,
            "ALIGN_RATE",
            "CPU cores",
        ),
        ("kubernetes.io/container/memory/used_bytes", pods, "ALIGN_MEAN", "bytes"),
        (
            "compute.googleapis.com/instance/cpu/utilization",
            vm,
            "ALIGN_MEAN",
            "CPU fraction",
        ),
        (
            "agent.googleapis.com/memory/percent_used",
            vm + ' AND metric.labels.state="used"',
            "ALIGN_MEAN",
            "percent",
        ),
    ]
    with open(args.output, "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["metric", "resource", "metric_labels", "utc", "value", "unit"])
        for metric, scope, aligner, unit in metrics:
            series = client.list_time_series(
                request={
                    "name": f"projects/{args.project}",
                    "filter": f'metric.type="{metric}" AND {scope}',
                    "interval": {"start_time": start, "end_time": end},
                    "aggregation": {
                        "alignment_period": {"seconds": 60},
                        "per_series_aligner": aligner,
                    },
                    "view": monitoring.ListTimeSeriesRequest.TimeSeriesView.FULL,
                }
            )
            for row in series:
                resource = dict(row.resource.labels)
                for point in row.points:
                    writer.writerow(
                        [
                            metric,
                            resource.get("pod_name", args.instance_id),
                            dict(row.metric.labels),
                            point.interval.end_time.isoformat(),
                            point.value.double_value,
                            unit,
                        ]
                    )


if __name__ == "__main__":
    main()
