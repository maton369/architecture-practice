provider "aws" {
  region              = "ap-northeast-1"
  allowed_account_ids = [var.aws_account_id]

  default_tags {
    tags = {
      Project = "ArchitecturePractice"
      Lab     = local.lab_slug
      Purpose = "learning"
    }
  }
}
