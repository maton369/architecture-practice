output "function_name" {
  description = "Function for explicit synchronous CLI invocation; no public endpoint is created."
  value       = aws_lambda_function.images.function_name
}

output "bucket_name" {
  description = "Dedicated input/output bucket, to empty before destroy."
  value       = aws_s3_bucket.images.id
}
