locals {
  lab_slug = "22-micro-frontends"
  nodes    = {
    "edge"          = { data_disk = false }
    "announcements" = { data_disk = false }
    "supplies"      = { data_disk = false }
    "api"           = { data_disk = true }
  }
  connections = {
    "edge-to-announcements-8080" = { source = "edge", target = "announcements", port = 8080 }
    "edge-to-supplies-8080"      = { source = "edge", target = "supplies", port = 8080 }
    "edge-to-api-8080"           = { source = "edge", target = "api", port = 8080 }
  }
}
