output "hosts" {
  description = "Private endpoints and owned disk device names; runtime setup is a later task."
  value       = module.lab.hosts
}
