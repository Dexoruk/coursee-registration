locals {
  node_cidr    = "10.48.0.0/24"
  db_cidr      = "10.48.1.0/24"
  pod_cidr     = "10.52.0.0/16"
  service_cidr = "10.60.0.0/20"
  namespace    = "course-registration"
  app_account  = "course-app"

  apis = toset([
    "artifactregistry.googleapis.com", "cloudbuild.googleapis.com",
    "cloudfunctions.googleapis.com", "cloudresourcemanager.googleapis.com",
    "compute.googleapis.com", "container.googleapis.com",
    "eventarc.googleapis.com", "iam.googleapis.com",
    "logging.googleapis.com", "monitoring.googleapis.com",
    "pubsub.googleapis.com", "run.googleapis.com",
    "secretmanager.googleapis.com", "storage.googleapis.com"
  ])
}

resource "google_project_service" "api" {
  for_each           = local.apis
  service            = each.key
  disable_on_destroy = false
}

resource "google_compute_network" "course" {
  name                    = var.name
  auto_create_subnetworks = false
  depends_on              = [google_project_service.api]
}

resource "google_compute_subnetwork" "gke" {
  name                     = "${var.name}-gke"
  ip_cidr_range            = local.node_cidr
  network                  = google_compute_network.course.id
  private_ip_google_access = true

  secondary_ip_range {
    range_name    = "pods"
    ip_cidr_range = local.pod_cidr
  }

  secondary_ip_range {
    range_name    = "services"
    ip_cidr_range = local.service_cidr
  }
}

resource "google_compute_subnetwork" "database" {
  name                     = "${var.name}-db"
  ip_cidr_range            = local.db_cidr
  network                  = google_compute_network.course.id
  private_ip_google_access = true
}

resource "google_compute_router" "course" {
  name    = "${var.name}-router"
  network = google_compute_network.course.id
}

resource "google_compute_router_nat" "course" {
  name                               = "${var.name}-nat"
  router                             = google_compute_router.course.name
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "LIST_OF_SUBNETWORKS"

  subnetwork {
    name                    = google_compute_subnetwork.database.id
    source_ip_ranges_to_nat = ["PRIMARY_IP_RANGE"]
  }

  subnetwork {
    name                    = google_compute_subnetwork.gke.id
    source_ip_ranges_to_nat = ["ALL_IP_RANGES"]
  }
}

resource "google_service_account" "gke_nodes" {
  account_id   = "${var.name}-nodes"
  display_name = "Course registration GKE nodes"
  depends_on   = [google_project_service.api]
}

resource "google_project_iam_member" "gke_nodes" {
  project = var.project_id
  role    = "roles/container.defaultNodeServiceAccount"
  member  = google_service_account.gke_nodes.member
}

resource "google_artifact_registry_repository" "app" {
  repository_id = "${var.name}-app"
  location      = var.region
  format        = "DOCKER"
  depends_on    = [google_project_service.api]
}

resource "google_artifact_registry_repository_iam_member" "image_pull" {
  repository = google_artifact_registry_repository.app.name
  location   = var.region
  role       = "roles/artifactregistry.reader"
  member     = google_service_account.gke_nodes.member
}

resource "google_container_cluster" "course" {
  name                = var.name
  location            = var.region
  network             = google_compute_network.course.id
  subnetwork          = google_compute_subnetwork.gke.id
  enable_autopilot    = true
  deletion_protection = false

  secret_manager_config {
    enabled = true
  }

  release_channel {
    channel = "REGULAR"
  }

  ip_allocation_policy {
    cluster_secondary_range_name  = google_compute_subnetwork.gke.secondary_ip_range[0].range_name
    services_secondary_range_name = google_compute_subnetwork.gke.secondary_ip_range[1].range_name
  }

  private_cluster_config {
    enable_private_nodes = true
  }

  cluster_autoscaling {
    auto_provisioning_defaults {
      service_account = google_service_account.gke_nodes.email
      oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
    }
  }

  depends_on = [google_compute_router_nat.course, google_project_iam_member.gke_nodes]
}

resource "google_service_account" "app" {
  account_id   = "${var.name}-app"
  display_name = "Course registration workload"
  depends_on   = [google_project_service.api]
}

resource "google_service_account_iam_member" "workload_identity" {
  service_account_id = google_service_account.app.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[${local.namespace}/${local.app_account}]"
  depends_on         = [google_container_cluster.course]
}

data "google_project" "course" {
  project_id = var.project_id
  depends_on = [google_project_service.api["cloudresourcemanager.googleapis.com"]]
}

resource "google_secret_manager_secret_iam_member" "application_mount" {
  for_each   = google_secret_manager_secret.app
  secret_id  = each.value.id
  role       = "roles/secretmanager.secretAccessor"
  member     = "principal://iam.googleapis.com/projects/${data.google_project.course.number}/locations/global/workloadIdentityPools/${var.project_id}.svc.id.goog/subject/ns/${local.namespace}/sa/${local.app_account}"
  depends_on = [google_container_cluster.course]
}

# The Kubernetes service account is linked to this IAM service account. GKE
# can therefore request mounted configuration using the impersonated identity.
resource "google_secret_manager_secret_iam_member" "application_identity" {
  for_each  = google_secret_manager_secret.app
  secret_id = each.value.id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.app.member
}
