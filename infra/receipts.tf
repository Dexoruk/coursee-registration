resource "google_pubsub_topic" "receipts" {
  name       = "${var.name}-receipts"
  depends_on = [google_project_service.api]
}

resource "google_pubsub_topic_iam_member" "app_publisher" {
  topic  = google_pubsub_topic.receipts.name
  role   = "roles/pubsub.publisher"
  member = google_service_account.app.member
}

resource "google_storage_bucket" "receipts" {
  name                        = "${var.project_id}-${var.name}-receipts"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  depends_on                  = [google_project_service.api]
}

resource "google_storage_bucket" "function_source" {
  name                        = "${var.project_id}-${var.name}-src"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  depends_on                  = [google_project_service.api]
}

resource "google_storage_bucket_iam_member" "app_download" {
  bucket = google_storage_bucket.receipts.name
  role   = "roles/storage.objectViewer"
  member = google_service_account.app.member
}

resource "google_service_account" "function" {
  account_id   = "${var.name}-receipts"
  display_name = "Receipt generator"
  depends_on   = [google_project_service.api]
}

resource "google_storage_bucket_iam_member" "function_create" {
  bucket = google_storage_bucket.receipts.name
  role   = "roles/storage.objectCreator"
  member = google_service_account.function.member
}

resource "google_service_account" "eventarc" {
  account_id   = "${var.name}-events"
  display_name = "Receipt Eventarc trigger"
  depends_on   = [google_project_service.api]
}

resource "google_project_iam_member" "eventarc" {
  for_each = toset(["roles/eventarc.eventReceiver", "roles/run.invoker"])
  project  = var.project_id
  role     = each.key
  member   = google_service_account.eventarc.member
}

resource "google_service_account" "function_build" {
  account_id   = "${var.name}-build"
  display_name = "Receipt function build"
  depends_on   = [google_project_service.api]
}

resource "google_project_iam_member" "function_build" {
  project = var.project_id
  role    = "roles/cloudbuild.builds.builder"
  member  = google_service_account.function_build.member
}

data "archive_file" "receipts" {
  type        = "zip"
  source_dir  = "${path.module}/../functions/receipts"
  output_path = "${path.module}/receipt-function.zip"
  excludes    = ["__pycache__", ".pytest_cache"]
}

resource "google_storage_bucket_object" "function_source" {
  bucket = google_storage_bucket.function_source.name
  name   = "receipt-${data.archive_file.receipts.output_sha256}.zip"
  source = data.archive_file.receipts.output_path
}

resource "google_cloudfunctions2_function" "receipts" {
  name        = "${var.name}-receipts"
  location    = var.region
  description = "Creates one private PDF for each registration or drop event"

  build_config {
    runtime         = "python312"
    entry_point     = "create_receipt"
    service_account = google_service_account.function_build.name

    source {
      storage_source {
        bucket = google_storage_bucket.function_source.name
        object = google_storage_bucket_object.function_source.name
      }
    }
  }

  service_config {
    available_memory                 = "512M"
    available_cpu                    = "1"
    timeout_seconds                  = 30
    max_instance_count               = 5
    max_instance_request_concurrency = 8
    ingress_settings                 = "ALLOW_INTERNAL_ONLY"
    service_account_email            = google_service_account.function.email
    environment_variables = {
      RECEIPT_BUCKET = google_storage_bucket.receipts.name
    }
  }

  event_trigger {
    trigger_region        = var.region
    event_type            = "google.cloud.pubsub.topic.v1.messagePublished"
    pubsub_topic          = google_pubsub_topic.receipts.id
    retry_policy          = "RETRY_POLICY_RETRY"
    service_account_email = google_service_account.eventarc.email
  }

  depends_on = [
    google_project_iam_member.eventarc,
    google_project_iam_member.function_build,
    google_storage_bucket_iam_member.function_create,
  ]
}
