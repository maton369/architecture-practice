locals {
  lab_slug = "21-saga"
  nodes    = {
    "coordinator" = { data_disk = true }
    "flight"      = { data_disk = true }
    "stay"        = { data_disk = true }
  }
  connections = {
    "coordinator-to-flight-8080" = { source = "coordinator", target = "flight", port = 8080 }
    "coordinator-to-stay-8080"   = { source = "coordinator", target = "stay", port = 8080 }
  }
}
