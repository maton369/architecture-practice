locals {
  lab_slug = "24-space-based"
  nodes    = {
    "gateway" = { data_disk = false }
    "node-a"  = { data_disk = false }
    "node-b"  = { data_disk = false }
  }
  connections = {
    "gateway-to-node-a-10800" = { source = "gateway", target = "node-a", port = 10800 }
    "gateway-to-node-b-10800" = { source = "gateway", target = "node-b", port = 10800 }
    "node-a-to-node-b-47100"  = { source = "node-a", target = "node-b", port = 47100 }
    "node-b-to-node-a-47100"  = { source = "node-b", target = "node-a", port = 47100 }
    "node-a-to-node-b-47500"  = { source = "node-a", target = "node-b", port = 47500 }
    "node-b-to-node-a-47500"  = { source = "node-b", target = "node-a", port = 47500 }
  }
}
