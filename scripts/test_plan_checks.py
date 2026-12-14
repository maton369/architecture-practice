"""Offline checks for the Terraform safety contract; never contact AWS."""

import re
import unittest
from pathlib import Path

from check_plan import check_host_security, check_image_security

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "infra/terraform/modules/lab-hosts/main.tf"
IMAGE = ROOT / "infra/terraform/modules/image-function/main.tf"


class SafetyContractTests(unittest.TestCase):
    def test_rejects_public_inbound_rule(self):
        text = re.sub(
            r"referenced_security_group_id\s*=\s*aws_security_group\.node\[each\.value\.source\]\.id",
            'cidr_ipv4 = "0.0.0.0/0"',
            HOST.read_text(),
        )
        with self.assertRaises(ValueError):
            check_host_security(text)

    def test_rejects_disabled_imdsv2(self):
        text = re.sub(
            r'http_tokens\s*=\s*"required"',
            'http_tokens = "optional"',
            HOST.read_text(),
        )
        with self.assertRaises(ValueError):
            check_host_security(text)

    def test_rejects_unencrypted_volume(self):
        text = re.sub(r"encrypted\s*=\s*true", "encrypted = false", HOST.read_text())
        with self.assertRaises(ValueError):
            check_host_security(text)

    def test_rejects_destructive_bucket_default(self):
        text = re.sub(
            r"force_destroy\s*=\s*false", "force_destroy = true", IMAGE.read_text()
        )
        with self.assertRaises(ValueError):
            check_image_security(text)

    def test_current_modules_satisfy_contract(self):
        check_host_security(HOST.read_text())
        check_image_security(IMAGE.read_text())


if __name__ == "__main__":
    unittest.main()
