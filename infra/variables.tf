variable "project_id" {
  description = "Existing GCP project to deploy into."
  type        = string
}

variable "region" {
  type    = string
  default = "us-central1"
}

variable "zone" {
  type    = string
  default = "us-central1-a"

  validation {
    condition     = startswith(var.zone, "${var.region}-")
    error_message = "The database zone must be in the deployment region."
  }
}

variable "name" {
  description = "Resource name prefix. Use a dedicated GCP project for the course project."
  type        = string
  default     = "course-reg"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{3,14}[a-z0-9]$", var.name))
    error_message = "Use 5–16 lowercase letters, digits and hyphens, beginning with a letter."
  }
}

variable "db_machine_type" {
  description = "Compute Engine machine type for PostgreSQL. Set e2-small for the baseline runs."
  type        = string
  default     = "e2-standard-2"

  validation {
    condition = contains([
      "e2-small", "e2-medium", "e2-standard-2", "e2-standard-4",
      "e2-standard-8", "e2-standard-16", "e2-standard-32"
    ], var.db_machine_type)
    error_message = "Select a supported E2 shared-core or standard machine type."
  }
}

variable "db_disk_size_gb" {
  type    = number
  default = 20

  validation {
    condition     = var.db_disk_size_gb >= 20 && floor(var.db_disk_size_gb) == var.db_disk_size_gb
    error_message = "The PostgreSQL persistent disk must be at least 20 GiB."
  }
}
