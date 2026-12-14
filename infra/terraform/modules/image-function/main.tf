resource "aws_s3_bucket" "images" {
  bucket        = var.bucket_name
  force_destroy = false
}

resource "aws_s3_bucket_public_access_block" "images" {
  bucket                  = aws_s3_bucket.images.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "images" {
  bucket = aws_s3_bucket.images.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_cloudwatch_log_group" "function" {
  name              = "/aws/lambda/${var.resource_prefix}-images"
  retention_in_days = 1
}

resource "aws_iam_role" "function" {
  name_prefix        = "${var.resource_prefix}-"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "function" {
  name   = "images-and-logs"
  role   = aws_iam_role.function.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["s3:GetObject"], Resource = "${aws_s3_bucket.images.arn}/input/*" },
      { Effect = "Allow", Action = ["s3:PutObject"], Resource = "${aws_s3_bucket.images.arn}/output/*" },
      { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "${aws_cloudwatch_log_group.function.arn}:*" }
    ]
  })
}

resource "aws_lambda_function" "images" {
  function_name                  = "${var.resource_prefix}-images"
  role                           = aws_iam_role.function.arn
  filename                       = var.package_path
  source_code_hash               = var.package_sha256_base64
  handler                        = "bootstrap"
  runtime                        = "provided.al2023"
  architectures                  = ["arm64"]
  memory_size                    = 512
  timeout                        = 10
  reserved_concurrent_executions = 1

  environment {
    variables = {
      IMAGE_BUCKET = aws_s3_bucket.images.id
    }
  }

  depends_on = [aws_iam_role_policy.function, aws_s3_bucket_public_access_block.images, aws_s3_bucket_server_side_encryption_configuration.images]
}
