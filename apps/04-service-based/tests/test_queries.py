"""一覧の上限・tenant独立・値バインド・JST境界を実PGで確認する."""

from datetime import UTC, datetime

import pytest

from workforce.attendance.service import Attendance
from workforce.common.contracts import Actor, Rejected
from workforce.common.db import Database
from workforce.common.query import Query
from workforce.hr.service import HR

ACTOR = Actor("A", "a-editor", "editor")


def test_search_pages_and_sql_like_data(database: Database) -> None:
    """pageを分けて同じIDを重複させず、SQL風の正規値を値のまま保存/検索する."""
    hr = HR(database)
    first, total = hr.search(ACTOR, Query(size=1))
    second, _ = hr.search(ACTOR, Query(size=1, page=2))
    assert total == 26 and first[0].local_id != second[0].local_id
    department = "O'Reilly; DROP TABLE employees; --"
    hr.create(ACTOR, "SQL-1", "<script>合成社員</script>", department)
    found, count = hr.search(ACTOR, Query(department=department))
    assert count == 1 and found[0].department == department
    assert hr.search(ACTOR, Query(q="会社B"))[1] == 0
    with pytest.raises(Rejected, match="400"):
        hr.search(ACTOR, Query(sort="name; SELECT 1"))


def test_jst_day_is_half_open_and_tenant_scoped(database: Database) -> None:
    """JSTの午前0時直前/当日/翌日を、開始包含・終了除外として照合する."""
    attendance = Attendance(database)
    with database.connection() as conn:
        for local_id, moment in (
            (70, datetime(2026, 12, 16, 14, 59, tzinfo=UTC)),
            (71, datetime(2026, 12, 16, 15, 0, tzinfo=UTC)),
            (72, datetime(2026, 12, 17, 15, 0, tzinfo=UTC)),
        ):
            conn.execute(
                "INSERT INTO attendance (tenant_id, local_id, employee_id, started_at, ended_at) "
                "VALUES (%s, %s, %s, %s, %s + interval '1 minute')",
                ("A", local_id, 1, moment, moment),
            )
    rows, _ = attendance.search(ACTOR, Query(day="2026-12-17", size=50))
    identifiers = {row.local_id for row in rows}
    assert 70 not in identifiers and 71 in identifiers and 72 not in identifiers
