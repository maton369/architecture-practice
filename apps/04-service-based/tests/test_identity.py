"""共有DBのsessionを別serviceのidentityから検証し、rotation/失効を確かめる."""

from datetime import UTC, datetime, timedelta

import pytest

from workforce.common.contracts import Rejected
from workforce.common.db import Database
from workforce.common.identity import Identity


def test_login_rotates_and_logout_revokes_both_services(database: Database) -> None:
    """passwordの検証後にID/CSRFを回転し、別instanceでもlogoutを反映する."""
    hr, attendance = Identity(database), Identity(database)
    hr.set_password("a-editor", "synthetic-password")
    before = hr.create_session()
    after = hr.login(
        before.token, before.csrf, "a-editor", "synthetic-password", "local"
    )
    assert after.token != before.token and after.csrf != before.csrf
    assert attendance.actor(after.token).tenant == "A"
    with pytest.raises(Rejected, match="401"):
        attendance.actor(before.token)
    hr.logout(after.token, after.csrf)
    with pytest.raises(Rejected, match="401"):
        attendance.actor(after.token)


def test_expires_and_refuses_false_csrf(database: Database) -> None:
    """時刻を注入して絶対期限を確認し、不正CSRFでは認証を進めない."""
    instant = datetime(2026, 12, 18, tzinfo=UTC)

    def now() -> datetime:
        """実待機せず、絶対期限の直前/直後を試験へ渡す."""
        return instant

    auth = Identity(database, clock=now)
    auth.set_password("a-viewer", "synthetic-password")
    pre = auth.create_session()
    with pytest.raises(Rejected, match="403"):
        auth.login(pre.token, "forged", "a-viewer", "synthetic-password", "local")
    session = auth.login(pre.token, pre.csrf, "a-viewer", "synthetic-password", "local")
    assert auth.actor(session.token).role == "viewer"
    instant += timedelta(minutes=30)
    with pytest.raises(Rejected, match="401"):
        auth.actor(session.token)


@pytest.mark.parametrize("username", ["a-editor", "unknown"])
def test_wrong_password_and_unknown_user_have_same_failure(
    database: Database, username: str
) -> None:
    """未知利用者も実dummy KDFを使い、存在を説明する応答を作らない."""
    auth = Identity(database)
    auth.set_password("a-editor", "synthetic-password")
    pre = auth.create_session()
    with pytest.raises(Rejected, match="401"):
        auth.login(pre.token, pre.csrf, username, "wrong", "local")


def test_limits_attempts_and_sessions(database: Database) -> None:
    """失敗試行の上限を越えたら429、過剰なsession生成を拒否する."""
    auth = Identity(database)
    pre = auth.create_session()
    for _ in range(5):
        with pytest.raises(Rejected, match="401"):
            auth.login(pre.token, pre.csrf, "unknown", "wrong", "local")
    with pytest.raises(Rejected, match="429"):
        auth.login(pre.token, pre.csrf, "unknown", "wrong", "local")
    for _ in range(255):
        auth.create_session()
    with pytest.raises(Rejected, match="429"):
        auth.create_session()
