locals {
  lab_slug = "07-tenant-silo"
  nodes    = {
    "edge"     = { data_disk = false }
    "tenant-a" = { data_disk = true }
    "tenant-b" = { data_disk = true }
  }
  connections = {
    "edge-to-tenant-a-8080" = { source = "edge", target = "tenant-a", port = 8080 }
    "edge-to-tenant-b-8080" = { source = "edge", target = "tenant-b", port = 8080 }
  }
}
