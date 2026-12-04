output "deployment" {
  value = {
    project          = var.project_id
    region           = var.region
    cluster          = google_container_cluster.course.name
    namespace        = local.namespace
    kubernetes_sa    = local.app_account
    workload_sa      = google_service_account.app.email
    database_vm      = google_compute_instance.database.name
    database_zone    = var.zone
    database_host    = google_compute_address.database.address
    database_secret  = google_secret_manager_secret.app["database"].secret_id
    jwt_secret       = google_secret_manager_secret.app["jwt"].secret_id
    registrar_secret = google_secret_manager_secret.app["registrar"].secret_id
    image_repository = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.app.repository_id}"
    receipt_topic    = google_pubsub_topic.receipts.name
    receipt_bucket   = google_storage_bucket.receipts.name
  }
}
