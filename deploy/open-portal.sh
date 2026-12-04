#!/usr/bin/env bash
set -euo pipefail
umask 077
if ! command -v gke-gcloud-auth-plugin >/dev/null; then
  sdk_root=$(gcloud info --format='value(installation.sdk_root)')
  export PATH="$sdk_root/bin:$PATH"
fi

project=${1:?Usage: deploy/open-portal.sh PROJECT_ID [LOCAL_PORT] [REGION] [CLUSTER]}
port=${2:-8486}
if [[ ! "$port" =~ ^[0-9]{1,5}$ ]] || (( 10#$port < 1 || 10#$port > 65535 )); then
  echo "Choose a local port between 1 and 65535." >&2
  exit 2
fi

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export KUBECONFIG="$work/config"
gcloud container clusters get-credentials "${4:-course-reg}" --project="$project" --region="${3:-us-central1}"
echo "Open http://127.0.0.1:$port on this computer. Press Ctrl-C to close the tunnel."
trap 'exit 130' INT TERM
while true; do
  if kubectl --namespace course-registration port-forward --address=127.0.0.1 \
      service/course-app "$port:80" 2>&1 | tee "$work/tunnel.log"; then
    exit 0
  fi
  if ! grep -q 'lost connection to pod' "$work/tunnel.log"; then
    exit 1
  fi
  echo "GKE replaced the serving pod. Reconnecting…"
  sleep 1
done
