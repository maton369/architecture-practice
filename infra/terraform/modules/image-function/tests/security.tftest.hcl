mock_provider "aws" {}

variables {
  resource_prefix       = "arch-test"
  bucket_name           = "arch-test-offline-images"
  package_path          = "future-build.zip"
  package_sha256_base64 = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
}

run "private_bounded_image_function" {
  command = plan
  assert {
    condition     = aws_s3_bucket_public_access_block.images.block_public_acls && aws_s3_bucket_public_access_block.images.block_public_policy && aws_s3_bucket_public_access_block.images.ignore_public_acls && aws_s3_bucket_public_access_block.images.restrict_public_buckets && !aws_s3_bucket.images.force_destroy
    error_message = "The image bucket must be private and require explicit emptying."
  }
  assert {
    condition     = aws_lambda_function.images.timeout == 10 && aws_lambda_function.images.memory_size == 512 && aws_lambda_function.images.reserved_concurrent_executions == 1 && aws_cloudwatch_log_group.function.retention_in_days == 1
    error_message = "Function duration, concurrency and log retention must stay bounded."
  }
}
