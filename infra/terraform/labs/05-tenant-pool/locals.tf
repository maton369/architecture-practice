locals {
  lab_slug = "05-tenant-pool"
  nodes    = {
    "app"      = { data_disk = false }
    "postgres" = { data_disk = true }
  }
  connections = {
    "app-to-postgres-5432" = { source = "app", target = "postgres", port = 5432 }
  }
}
