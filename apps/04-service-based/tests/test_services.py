"""別serviceが共有PGへ保存する業務契約を実際のTxで確かめる."""

import pytest

from workforce.attendance.service import Attendance
from workforce.common.contracts import Actor, Rejected
from workforce.common.db import Database
from workforce.hr.service import HR

EDITOR = Actor("A", "a-editor", "editor")
VIEWER = Actor("A", "a-viewer", "viewer")


def test_employee_and_attendance_lifecycle(database: Database) -> None:
    """社員CRUDと出退勤を通し、進行中の退職/無効化を拒否する."""
    hr = HR(database)
    attendance = Attendance(database)
    employee = hr.create(EDITOR, "NEW-1", "合成社員", "営業")
    employee = hr.edit(EDITOR, employee.local_id, employee.version, "変更済み", "開発")
    entry = attendance.clock_in(EDITOR, employee.local_id)
    with pytest.raises(Rejected, match="409"):
        hr.retire(EDITOR, employee.local_id, employee.version)
    with pytest.raises(Rejected, match="409"):
        attendance.void(EDITOR, entry.local_id, entry.version)
    entry = attendance.clock_out(EDITOR, entry.local_id, entry.version)
    entry = attendance.void(EDITOR, entry.local_id, entry.version)
    assert entry.voided
    employee = hr.retire(EDITOR, employee.local_id, employee.version)
    employee = hr.archive(EDITOR, employee.local_id, employee.version)
    assert employee.archived and employee.status == "retired"
    with pytest.raises(Rejected, match="409"):
        attendance.clock_in(EDITOR, employee.local_id)


@pytest.mark.parametrize(
    "actor,employee_id,status", [(VIEWER, 1, 403), (EDITOR, 92, 404)]
)
def test_authorization_refuses_before_mutation(
    database: Database, actor: Actor, employee_id: int, status: int
) -> None:
    """viewerと他社専用IDを、保存層への書込前に拒否する."""
    with pytest.raises(Rejected) as caught:
        HR(database).edit(actor, employee_id, 1, "変更禁止", "部署")
    assert caught.value.status == status


def test_rejects_duplicate_open_and_stale_edit(database: Database) -> None:
    """二重出勤と古いversionの上書きが、元の値を変えない."""
    hr = HR(database)
    attendance = Attendance(database)
    attendance.clock_in(EDITOR, 1)
    with pytest.raises(Rejected, match="409"):
        attendance.clock_in(EDITOR, 1)
    hr.edit(EDITOR, 1, 1, "先の更新", "開発")
    with pytest.raises(Rejected, match="409"):
        hr.edit(EDITOR, 1, 1, "古い更新", "総務")
    assert hr.detail(EDITOR, 1).name == "先の更新"
