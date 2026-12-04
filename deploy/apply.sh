#!/usr/bin/env bash
set -euo pipefail
umask 077
if ! command -v gke-gcloud-auth-plugin >/dev/null; then
  sdk_root=$(gcloud info --format='value(installation.sdk_root)')
  export PATH="$sdk_root/bin:$PATH"
fi

repo=$(cd "$(dirname "$0")/.." && pwd)
image=${1:?Usage: deploy/apply.sh IMAGE [hpa|fixed]}
mode=${2:-hpa}
if [[ ! "$image" =~ ^[a-z0-9][a-z0-9./:_@-]+$ || ! "$mode" =~ ^(hpa|fixed)$ ]]; then
  echo "Supply an Artifact Registry image and either hpa or fixed." >&2
  exit 2
fi

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export KUBECONFIG="$work/kubeconfig"

terraform -chdir="$repo/infra" output -json deployment > "$work/settings"
read_output() {
  python3 -c 'import json,sys; print(json.load(sys.stdin)[sys.argv[1]])' "$1" < "$work/settings"
}

project=$(read_output project)
namespace=$(read_output namespace)
gcloud container clusters get-credentials "$(read_output cluster)" \
  --region "$(read_output region)" --project "$project"
kubectl create namespace "$namespace" --dry-run=client -o yaml | kubectl apply -f -
kube() { kubectl -n "$namespace" "$@"; }
kube create serviceaccount "$(read_output kubernetes_sa)" --dry-run=client -o yaml | kube apply -f -
kube annotate serviceaccount "$(read_output kubernetes_sa)" \
  "iam.gke.io/gcp-service-account=$(read_output workload_sa)" --overwrite

kube create configmap course-app \
  --from-literal=REGISTRATION_OPENS_AT="${REGISTRATION_OPENS_AT:-2026-12-07T07:00:00Z}" \
  --from-literal=DB_URL="jdbc:postgresql://$(read_output database_host):5432/registration?sslmode=require" \
  --from-literal=SPRING_DATASOURCE_HIKARI_CONNECTIONTIMEOUT=30000 \
  --from-literal=RECEIPTS_ENABLED=true \
  --from-literal=CLOUD_PROJECT="$project" \
  --from-literal=RECEIPT_TOPIC="$(read_output receipt_topic)" \
  --from-literal=RECEIPT_BUCKET="$(read_output receipt_bucket)" \
  --dry-run=client -o yaml | kube apply -f -

if [[ "$mode" == fixed ]]; then
  kube delete hpa course-app --ignore-not-found
fi
config_revision=$(kube get configmap course-app -o jsonpath='{.metadata.resourceVersion}')
sed -e "s|COURSE_IMAGE|$image|" -e "s|CONFIG_REVISION|$config_revision|" "$repo/deploy/app.yaml" | kube apply -f -
# A new Autopilot cluster has no nodes yet. Scheduling the first pods starts
# the managed CSI add-on. Wait for its API before applying the provider class.
kubectl wait --for=create crd/secretproviderclasses.secrets-store.csi.x-k8s.io --timeout=10m
kubectl wait --for=condition=Established crd/secretproviderclasses.secrets-store.csi.x-k8s.io --timeout=2m
kubectl api-resources --cached=false >/dev/null
kube apply -f - <<YAML
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: course-app
spec:
  provider: gke
  parameters:
    secrets: |
      - resourceName: "projects/$project/secrets/$(read_output database_secret)/versions/latest"
        path: "DB_PASSWORD"
      - resourceName: "projects/$project/secrets/$(read_output jwt_secret)/versions/latest"
        path: "JWT_SECRET"
      - resourceName: "projects/$project/secrets/$(read_output registrar_secret)/versions/latest"
        path: "REGISTRAR_PASSWORD"
YAML

if [[ "$mode" == hpa ]]; then
  kube apply -f "$repo/deploy/hpa.yaml"
else
  kube scale deployment/course-app --replicas=2
fi
kube apply -f "$repo/deploy/internal-load-balancer.yaml"
kube rollout status deployment/course-app --timeout=10m
