"""複数serviceの復旧情報を、単一appのcheckpointと混同しないことを検証する."""

import unittest

from service_lifecycle import validate_baseline


class ServiceBaselineTests(unittest.TestCase):
    """不足/改ざんされた復旧情報で稼働serviceを止めないための前提を確かめる."""

    def test_requires_all_runtime_images_and_database_contract(self):
        """4つのimage IDとDB/設定digestが揃った場合だけ受理する."""
        valid = {
            "images": {
                name: "sha256:" + "1" * 64
                for name in ("hr", "attendance", "edge", "db")
            },
            "db_digest": "2" * 64,
            "config_digest": "3" * 64,
        }
        validate_baseline(valid)
        for name in valid["images"]:
            damaged = {
                **valid,
                "images": {
                    key: value for key, value in valid["images"].items() if key != name
                },
            }
            with self.subTest(name=name), self.assertRaises(RuntimeError):
                validate_baseline(damaged)

    def test_refuses_remote_image_substitution_and_bad_digest(self):
        """外部image名と非digest値を拒否し、rollbackで任意の取得をしない."""
        valid = {
            "images": {
                name: "sha256:" + "1" * 64
                for name in ("hr", "attendance", "edge", "db")
            },
            "db_digest": "2" * 64,
            "config_digest": "3" * 64,
        }
        for damaged in (
            {
                **valid,
                "images": {**valid["images"], "hr": "example.invalid/untrusted:latest"},
            },
            {**valid, "db_digest": "invalid"},
        ):
            with self.assertRaises(RuntimeError):
                validate_baseline(damaged)
