resource "random_password" "database" {
  length  = 40
  special = false
}

resource "random_password" "jwt" {
  length  = 64
  special = false
}

resource "random_password" "registrar" {
  length  = 32
  special = false
}

resource "google_secret_manager_secret" "app" {
  for_each  = toset(["database", "jwt", "registrar"])
  secret_id = "${var.name}-${each.key}"

  replication {
    auto {}
  }

  depends_on = [google_project_service.api]
}

resource "google_secret_manager_secret_version" "app" {
  for_each = toset(["database", "jwt", "registrar"])
  secret   = google_secret_manager_secret.app[each.key].id
  secret_data = {
    database  = random_password.database.result
    jwt       = random_password.jwt.result
    registrar = random_password.registrar.result
  }[each.key]
}

resource "google_service_account" "database" {
  account_id   = "${var.name}-db"
  display_name = "PostgreSQL VM bootstrap"
  depends_on   = [google_project_service.api]
}

resource "google_secret_manager_secret_iam_member" "database" {
  secret_id = google_secret_manager_secret.app["database"].id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.database.member
}

resource "google_project_iam_member" "database_observability" {
  for_each = toset(["roles/logging.logWriter", "roles/monitoring.metricWriter"])
  project  = var.project_id
  role     = each.key
  member   = google_service_account.database.member
}

resource "google_compute_firewall" "postgres" {
  name    = "${var.name}-postgres"
  network = google_compute_network.course.name

  source_ranges           = [local.node_cidr, local.pod_cidr]
  target_service_accounts = [google_service_account.database.email]

  allow {
    protocol = "tcp"
    ports    = ["5432"]
  }
}

resource "google_compute_address" "database" {
  name         = "${var.name}-db"
  address_type = "INTERNAL"
  subnetwork   = google_compute_subnetwork.database.id
}

resource "google_compute_instance" "database" {
  name                      = "${var.name}-db"
  zone                      = var.zone
  machine_type              = var.db_machine_type
  allow_stopping_for_update = true

  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
      type  = "pd-balanced"
      size  = var.db_disk_size_gb
    }
  }

  network_interface {
    subnetwork = google_compute_subnetwork.database.id
    network_ip = google_compute_address.database.address
  }

  service_account {
    email  = google_service_account.database.email
    scopes = ["cloud-platform"]
  }

  metadata = {
    enable-oslogin = "TRUE"
    startup-script = templatefile("${path.module}/postgres-startup.sh.tftpl", {
      database_secret = google_secret_manager_secret.app["database"].id
      node_cidr       = local.node_cidr
      pod_cidr        = local.pod_cidr
    })
  }

  depends_on = [
    google_compute_router_nat.course,
    google_project_iam_member.database_observability,
    google_secret_manager_secret_version.app,
    google_secret_manager_secret_iam_member.database,
  ]
}
