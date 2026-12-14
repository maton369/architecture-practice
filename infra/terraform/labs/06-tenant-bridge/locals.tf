locals {
  lab_slug = "06-tenant-bridge"
  nodes    = {
    "app"      = { data_disk = false }
    "postgres" = { data_disk = true }
  }
  connections = {
    "app-to-postgres-5432" = { source = "app", target = "postgres", port = 5432 }
  }
}
