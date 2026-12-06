mock_provider "google" {}
mock_provider "random" {}
mock_provider "archive" {
  mock_data "archive_file" {
    defaults = {
      output_sha256 = "0123456789abcdef"
    }
  }
}

variables {
  project_id      = "course-test-project"
  db_machine_type = "e2-standard-8"
  db_disk_size_gb = 20
}

run "standard_database_with_private_network" {
  command = plan

  assert {
    condition     = google_compute_instance.database.machine_type == "e2-standard-8"
    error_message = "Use the 8-vCPU VM for the first scaled benchmark."
  }

  assert {
    condition     = length(google_compute_instance.database.network_interface[0].access_config) == 0
    error_message = "PostgreSQL must have no public IP."
  }

  assert {
    condition     = google_compute_instance.database.boot_disk[0].initialize_params[0].size == 20
    error_message = "Use a 20 GiB persistent disk by default."
  }

  assert {
    condition     = google_container_cluster.course.enable_autopilot
    error_message = "The Kubernetes cluster must use Autopilot."
  }

  assert {
    condition     = google_storage_bucket.receipts.public_access_prevention == "enforced"
    error_message = "Confirmation PDFs must be private."
  }

  assert {
    condition     = google_cloudfunctions2_function.receipts.event_trigger[0].event_type == "google.cloud.pubsub.topic.v1.messagePublished"
    error_message = "The receipt function must be triggered by Pub/Sub."
  }
}

run "small_database_baseline" {
  command = plan

  variables {
    db_machine_type = "e2-small"
  }

  assert {
    condition     = google_compute_instance.database.machine_type == "e2-small"
    error_message = "The baseline plan must support the smaller E2 machine type."
  }

  assert {
    condition     = google_compute_instance.database.allow_stopping_for_update
    error_message = "Terraform needs to be able to stop the VM for an in-place resize."
  }
}
