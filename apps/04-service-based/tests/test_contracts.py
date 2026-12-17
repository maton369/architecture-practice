"""検査の設定だけでなく、禁止import/動的SQLと型違反を実際に拒否する."""

from scripts.check_contracts import inspect_source


def test_refuses_cross_service_import_and_dynamic_sql() -> None:
    """業務serviceの相互依存と入力入りSQLをASTで拒否する."""
    cases = [
        ("from workforce.attendance.service import Attendance", "import"),
        ("import workforce.attendance.service", "import"),
        ("from .. import attendance", "import"),
        ('conn.execute(f"SELECT name FROM employees WHERE name = {name}")', "SQL"),
        ('conn.execute("UPDATE attendance SET voided = true")', "ownership"),
        ('conn.execute("SELECT * FROM employees")', "columns"),
    ]
    for source, code in cases:
        assert any(code in item for item in inspect_source(source, "hr/service.py"))


def test_accepts_bound_values_without_keyword_false_positives() -> None:
    """値の文字列やCOUNT(*)を禁止SQLと混同せず、固定queryを受理する."""
    source = """
from workforce.common.db import Database
conn.execute("SELECT count(*) FROM employees WHERE name = %s", ("UPDATE attendance",))
conn.execute("SELECT name FROM employees WHERE tenant_id = %s FOR UPDATE", (tenant,))
"""
    assert inspect_source(source, "attendance/service.py") == []
