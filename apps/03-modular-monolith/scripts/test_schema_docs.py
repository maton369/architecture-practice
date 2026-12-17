"""ER/DDLをmigrationの実行結果から作る契約を検証する."""

import unittest

from schema_docs import render


class SchemaDocsTest(unittest.TestCase):
    """schema由来の列と複合FKを確認する."""

    def test_actual_schema_and_foreign_keys(self):
        """tenantを落としたERや手書きの別DDLを生成しない."""
        ddl, diagram = render()
        self.assertIn("CREATE TABLE catalog_products", ddl)
        self.assertIn("password_hash TEXT", ddl)
        self.assertIn("catalog_products ||--o{ inventory_stock", diagram)
        self.assertIn("catalog_products ||--o{ orders", diagram)
        self.assertIn("tenant_id", diagram)
        self.assertNotIn("seed-order", ddl)


if __name__ == "__main__":
    unittest.main()
