locals {
  lab_slug = "08-web-queue-worker"
  nodes    = {
    "web"    = { data_disk = true }
    "worker" = { data_disk = true }
    "nats"   = { data_disk = true }
  }
  connections = {
    "web-to-nats-4222"    = { source = "web", target = "nats", port = 4222 }
    "worker-to-nats-4222" = { source = "worker", target = "nats", port = 4222 }
    "worker-to-web-8080"  = { source = "worker", target = "web", port = 8080 }
    "web-to-worker-8080"  = { source = "web", target = "worker", port = 8080 }
  }
}
