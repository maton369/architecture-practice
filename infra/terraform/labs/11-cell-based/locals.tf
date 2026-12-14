locals {
  lab_slug = "11-cell-based"
  nodes    = {
    "router" = { data_disk = true }
    "cell-a" = { data_disk = true }
    "cell-b" = { data_disk = true }
  }
  connections = {
    "router-to-cell-a-8080" = { source = "router", target = "cell-a", port = 8080 }
    "router-to-cell-b-8080" = { source = "router", target = "cell-b", port = 8080 }
  }
}
