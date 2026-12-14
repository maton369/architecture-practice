locals {
  lab_slug = "10-microservices"
  nodes    = {
    "edge"     = { data_disk = false }
    "shipment" = { data_disk = true }
    "dispatch" = { data_disk = true }
    "nats"     = { data_disk = true }
  }
  connections = {
    "edge-to-shipment-8080" = { source = "edge", target = "shipment", port = 8080 }
    "edge-to-dispatch-8080" = { source = "edge", target = "dispatch", port = 8080 }
    "shipment-to-nats-4222" = { source = "shipment", target = "nats", port = 4222 }
    "dispatch-to-nats-4222" = { source = "dispatch", target = "nats", port = 4222 }
  }
}
