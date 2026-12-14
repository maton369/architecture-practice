locals {
  lab_slug = "23-soa"
  nodes    = {
    "purchasing"  = { data_disk = true }
    "integration" = { data_disk = false }
    "warehouse"   = { data_disk = true }
  }
  connections = {
    "purchasing-to-integration-8080" = { source = "purchasing", target = "integration", port = 8080 }
    "integration-to-warehouse-8080"  = { source = "integration", target = "warehouse", port = 8080 }
  }
}
