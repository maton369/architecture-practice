module "lab" {
  source = "../../modules/image-function"

  resource_prefix       = var.resource_prefix
  bucket_name           = var.bucket_name
  package_path          = var.package_path
  package_sha256_base64 = var.package_sha256_base64
}
