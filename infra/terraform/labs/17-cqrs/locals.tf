locals {
  lab_slug = "17-cqrs"
  nodes    = {
    "edge"       = { data_disk = false }
    "command"    = { data_disk = true }
    "projection" = { data_disk = true }
  }
  connections = {
    "edge-to-command-8080"       = { source = "edge", target = "command", port = 8080 }
    "edge-to-projection-8080"    = { source = "edge", target = "projection", port = 8080 }
    "projection-to-command-8080" = { source = "projection", target = "command", port = 8080 }
  }
}
