locals {
  lab_slug = "09-event-driven"
  nodes    = {
    "edge"    = { data_disk = false }
    "sensor"  = { data_disk = false }
    "history" = { data_disk = true }
    "alarm"   = { data_disk = true }
    "nats"    = { data_disk = true }
  }
  connections = {
    "edge-to-history-8080" = { source = "edge", target = "history", port = 8080 }
    "edge-to-alarm-8080"   = { source = "edge", target = "alarm", port = 8080 }
    "sensor-to-nats-4222"  = { source = "sensor", target = "nats", port = 4222 }
    "history-to-nats-4222" = { source = "history", target = "nats", port = 4222 }
    "alarm-to-nats-4222"   = { source = "alarm", target = "nats", port = 4222 }
  }
}
