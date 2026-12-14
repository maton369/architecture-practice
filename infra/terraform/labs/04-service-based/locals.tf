locals {
  lab_slug = "04-service-based"
  nodes    = {
    "edge"       = { data_disk = false }
    "hr"         = { data_disk = false }
    "attendance" = { data_disk = false }
    "postgres"   = { data_disk = true }
  }
  connections = {
    "edge-to-hr-8080"             = { source = "edge", target = "hr", port = 8080 }
    "edge-to-attendance-8080"     = { source = "edge", target = "attendance", port = 8080 }
    "hr-to-postgres-5432"         = { source = "hr", target = "postgres", port = 5432 }
    "attendance-to-postgres-5432" = { source = "attendance", target = "postgres", port = 5432 }
  }
}
