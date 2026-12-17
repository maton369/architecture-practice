"""Terraformの安全契約をofflineで検査し、AWSへ接続しない."""

import re
import unittest
from pathlib import Path

from check_plan import (
    check_curriculum_coverage,
    check_host_security,
    check_image_security,
)

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "infra/terraform/modules/lab-hosts/main.tf"
IMAGE = ROOT / "infra/terraform/modules/image-function/main.tf"


class SafetyContractTests(unittest.TestCase):
    """学習計画とTerraform moduleの安全契約が崩れる変更を拒否する."""

    def test_curriculum_coverage_is_complete(self):
        """現在のcapability matrixと全architecture planを検査する."""
        check_curriculum_coverage()

    def test_rejects_missing_project_from_capability_matrix(self):
        """対応表からproject rowが欠落した場合に失敗させる."""
        text = (ROOT / "docs/CAPABILITIES.md").read_text()
        text = text.replace(
            "| 22 Micro-frontends — Corporate portal", "| XX Missing row", 1
        )
        with self.assertRaises(ValueError):
            check_curriculum_coverage(capabilities_text=text)

    def test_rejects_missing_required_pattern(self):
        """必須学習patternが対応表から消えた場合に失敗させる."""
        text = (ROOT / "docs/CAPABILITIES.md").read_text()
        text = text.replace("Dead Letter Queue (DLQ)", "DLQ", 1)
        with self.assertRaises(ValueError):
            check_curriculum_coverage(capabilities_text=text)

    def test_rejects_project_without_tenant_exercise(self):
        """個別planから共通tenant演習が消えた場合に失敗させる."""
        plan = ROOT / "docs/architectures/22-micro-frontends.md"
        text = plan.read_text().replace("G01〜G06", "G02〜G06", 1)
        with self.assertRaises(ValueError):
            check_curriculum_coverage(plan_texts={plan.name: text})

    def test_rejects_missing_login_contract_from_future_projects(self):
        """03・CLI併用・末尾の教材でも必須loginの参照漏れを拒否する."""
        for filename in (
            "03-modular-monolith.md",
            "20-pipeline.md",
            "25-hybrid.md",
        ):
            with self.subTest(project=filename):
                plan = ROOT / "docs/architectures" / filename
                text = plan.read_text().replace(
                    "../COMMON.md#03以降のローカルログイン", "../COMMON.md", 1
                )
                with self.assertRaisesRegex(ValueError, "missing local login contract"):
                    check_curriculum_coverage(plan_texts={plan.name: text})

    def test_rejects_single_tenant_microfrontend_plan(self):
        """Microfrontend planが全教材共通の二tenant要件を弱めたら拒否する."""
        plan = ROOT / "docs/architectures/22-micro-frontends.md"
        text = plan.read_text().replace("tenant A/B", "合成1社", 1)
        with self.assertRaises(ValueError):
            check_curriculum_coverage(plan_texts={plan.name: text})

    def test_rejects_missing_tenant_gap_for_implemented_first_project(self):
        """01のtenant未実装状態をplanが誤って隠した場合に失敗させる."""
        plan = ROOT / "docs/architectures/01-monolith.md"
        text = plan.read_text().replace("現行01にはない。", "現行01で実装済み。", 1)
        with self.assertRaises(ValueError):
            check_curriculum_coverage(plan_texts={plan.name: text})

    def test_rejects_public_inbound_rule(self):
        """Security groupのingressがpublic CIDRを許可したら拒否する."""
        text = re.sub(
            r"referenced_security_group_id\s*=\s*aws_security_group\.node\[each\.value\.source\]\.id",
            'cidr_ipv4 = "0.0.0.0/0"',
            HOST.read_text(),
        )
        with self.assertRaises(ValueError):
            check_host_security(text)

    def test_rejects_disabled_imdsv2(self):
        """EC2 metadata serviceでIMDSv2必須設定が外れたら拒否する."""
        text = re.sub(
            r'http_tokens\s*=\s*"required"',
            'http_tokens = "optional"',
            HOST.read_text(),
        )
        with self.assertRaises(ValueError):
            check_host_security(text)

    def test_rejects_unencrypted_volume(self):
        """所有diskのencryptionが無効化された場合に拒否する."""
        text = re.sub(r"encrypted\s*=\s*true", "encrypted = false", HOST.read_text())
        with self.assertRaises(ValueError):
            check_host_security(text)

    def test_rejects_destructive_bucket_default(self):
        """bucket削除時の暗黙的な全object削除を有効にした場合に拒否する."""
        text = re.sub(
            r"force_destroy\s*=\s*false", "force_destroy = true", IMAGE.read_text()
        )
        with self.assertRaises(ValueError):
            check_image_security(text)

    def test_current_modules_satisfy_contract(self):
        """現行Terraform moduleがhost/imageの安全契約を満たすことを確認する."""
        check_host_security(HOST.read_text())
        check_image_security(IMAGE.read_text())


if __name__ == "__main__":
    unittest.main()
