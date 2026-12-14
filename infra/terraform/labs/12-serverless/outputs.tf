output "function_name" {
  description = "Private function name for synchronous CLI invocation."
  value       = module.lab.function_name
}

output "bucket_name" {
  description = "Dedicated bucket to empty before destroy."
  value       = module.lab.bucket_name
}
