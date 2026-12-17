"""crate依存とSQL配置の検査自体を拒否側から確かめる."""

import unittest

from contracts import check_dependencies


class DependencyContractsTest(unittest.TestCase):
    """公開APIでも許可されないcrate間の結合を検査する."""

    def test_forbidden_dependency_aliases(self):
        """aliasとdev-dependencyでも他業務crateやraw SQLへの越境を拒否する."""
        cases = [
            ("catalog", {"lab-inventory": {"workspace": True}}, False),
            (
                "catalog",
                {"stock": {"package": "lab-inventory", "path": "../inventory"}},
                False,
            ),
            ("web", {"rusqlite": {"workspace": True}}, False),
            ("identity", {"lab-orders": {"workspace": True}}, False),
            ("application", {"lab-catalog": {"workspace": True}}, True),
            ("catalog", {"lab-identity": {"workspace": True}}, True),
        ]
        for owner, dependencies, valid in cases:
            with self.subTest(owner=owner, dependencies=dependencies):
                self.assertEqual(not check_dependencies(owner, dependencies), valid)


if __name__ == "__main__":
    unittest.main()
