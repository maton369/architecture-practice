"""実ASGI routerを通し、共有cookieの認証・CSRFと拒否側の保存状態を確かめる."""

import logging
import re

from fastapi.testclient import TestClient
from pytest import LogCaptureFixture

from workforce.attendance.app import create_app as attendance_app
from workforce.common.db import Database
from workforce.hr.app import create_app as hr_app

ORIGIN = "http://127.0.0.1:18004"


def test_safe_request_log(database: Database, caplog: LogCaptureFixture) -> None:
    """認証済みtenant/status/request IDだけを辿り、入力や秘密は記録しない."""
    app = hr_app(database)
    app.state.identity.set_password("a-editor", "synthetic-password")
    with (
        caplog.at_level(logging.INFO, logger="workforce.request"),
        TestClient(app, base_url=ORIGIN, follow_redirects=False) as client,
    ):
        login(client)
        response = client.get("/employees?q=private-query")
    records = [r for r in caplog.records if r.name == "workforce.request"]
    assert records
    last = records[-1]
    assert last.__dict__["tenant"] == "A"
    assert last.__dict__["service"] == "hr" and last.__dict__["status"] == 200
    assert last.__dict__["request_id"] == response.headers["X-Request-ID"]
    assert "private-query" not in caplog.text
    assert "synthetic-password" not in caplog.text
    assert "a-editor" not in caplog.text
    assert "wf04_session" not in caplog.text


def login(client: TestClient, username: str = "a-editor") -> str:
    """合成passwordを実formへ渡し、回転後のCSRFだけを試験内で保持する."""
    page = client.get("/login")
    match = re.search(r'name="csrf" value="([^"]+)"', page.text)
    assert match is not None
    response = client.post(
        "/login",
        data={"csrf": match[1], "username": username, "password": "synthetic-password"},
        headers={"Origin": ORIGIN},
    )
    assert response.status_code == 303
    page = client.get("/employees")
    match = re.search(r'name="csrf" value="([^"]+)"', page.text)
    assert match is not None
    return match[1]


def test_login_shared_session_and_logout(database: Database) -> None:
    """同じcookieを別appで検証し、HRでのlogout後は勤怠も401にする."""
    app = hr_app(database)
    app.state.identity.set_password("a-editor", "synthetic-password")
    with (
        TestClient(app, base_url=ORIGIN, follow_redirects=False) as hr,
        TestClient(attendance_app(database), base_url=ORIGIN) as attendance,
    ):
        csrf = login(hr)
        attendance.cookies.update(hr.cookies)
        assert attendance.get("/attendance").status_code == 200
        assert (
            hr.post(
                "/logout", data={"csrf": csrf}, headers={"Origin": ORIGIN}
            ).status_code
            == 303
        )
        assert attendance.get("/attendance").status_code == 401


def test_tenant_role_and_csrf_refuse_mutations(database: Database) -> None:
    """他社ID・viewer・CSRFなしを実入口で拒否し、通常の保存値を変えない."""
    app = hr_app(database)
    app.state.identity.set_password("a-editor", "synthetic-password")
    app.state.identity.set_password("a-viewer", "synthetic-password")
    with TestClient(app, base_url=ORIGIN, follow_redirects=False) as client:
        csrf = login(client)
        fields = {
            "csrf": csrf,
            "version": "1",
            "name": "変更禁止",
            "department": "総務",
        }
        assert (
            client.post(
                "/employees/92/edit", data=fields, headers={"Origin": ORIGIN}
            ).status_code
            == 404
        )
        assert client.post("/employees/1/edit", data=fields).status_code == 403
        assert client.get("/employees/92").status_code == 404
        client.post("/logout", data={"csrf": csrf}, headers={"Origin": ORIGIN})
        csrf = login(client, "a-viewer")
        fields["csrf"] = csrf
        assert (
            client.post(
                "/employees/1/edit", data=fields, headers={"Origin": ORIGIN}
            ).status_code
            == 403
        )
    with database.connection() as conn:
        assert conn.execute(
            "SELECT count(*) AS n FROM employees WHERE name = %s", ("変更禁止",)
        ).fetchone() == {"n": 0}


def test_update_preserves_search_and_confirms_success(database: Database) -> None:
    """更新後も元の検索条件を保ち、結果を固定の成功通知で確認できる."""
    app = hr_app(database)
    app.state.identity.set_password("a-editor", "synthetic-password")
    with TestClient(app, base_url=ORIGIN, follow_redirects=False) as client:
        csrf = login(client)
        response = client.post(
            "/employees/1/edit",
            data={
                "csrf": csrf,
                "version": "1",
                "name": "更新後",
                "department": "開発",
                "return_query": "q=更新後&page=1&size=1",
            },
            headers={"Origin": ORIGIN},
        )
        assert response.status_code == 303
        page = client.get(response.headers["location"])
        assert 'role="status"' in page.text and "保存しました" in page.text
        assert 'value="更新後"' in page.text


def test_attendance_cross_tenant_matrix_and_malformed_forms(database: Database) -> None:
    """別社打刻の全操作と不正body/CSRFを実入口で拒否し、業務状態を変えない."""
    app = hr_app(database)
    app.state.identity.set_password("a-editor", "synthetic-password")
    with (
        TestClient(app, base_url=ORIGIN, follow_redirects=False) as hr,
        TestClient(
            attendance_app(database), base_url=ORIGIN, follow_redirects=False
        ) as attendance,
    ):
        csrf = login(hr)
        attendance.cookies.update(hr.cookies)
        with database.connection() as conn:
            before = conn.execute(
                "SELECT tenant_id, local_id, employee_id, started_at, ended_at, voided, version "
                "FROM attendance ORDER BY tenant_id, local_id"
            ).fetchall()
        assert attendance.get("/entries/92").status_code == 404
        for action in ("out", "void", "correct"):
            fields = {"csrf": csrf, "version": "1"}
            if action == "correct":
                fields.update(
                    started="2026-12-17T00:00:00Z", ended="2026-12-17T08:00:00Z"
                )
            assert (
                attendance.post(
                    f"/entries/92/{action}", data=fields, headers={"Origin": ORIGIN}
                ).status_code
                == 404
            )
        assert (
            attendance.post(
                "/entries",
                data={"csrf": csrf, "employee_id": "92"},
                headers={"Origin": ORIGIN},
            ).status_code
            == 404
        )
        assert (
            attendance.post(
                "/entries",
                data={"csrf": "偽造", "employee_id": "1"},
                headers={"Origin": ORIGIN},
            ).status_code
            == 403
        )
        for body in (b"bad=%FF", b"x=" + b"a" * 9000):
            assert (
                attendance.post(
                    "/entries",
                    content=body,
                    headers={
                        "Origin": ORIGIN,
                        "Content-Type": "application/x-www-form-urlencoded",
                    },
                ).status_code
                == 400
            )
        assert "会社B" not in hr.get("/employees", headers={"X-Tenant-ID": "B"}).text
        with database.connection() as conn:
            assert (
                conn.execute(
                    "SELECT tenant_id, local_id, employee_id, started_at, ended_at, voided, version "
                    "FROM attendance ORDER BY tenant_id, local_id"
                ).fetchall()
                == before
            )


def test_hr_scope_viewer_matrix_and_html_escape(database: Database) -> None:
    """HRの越境/両appのviewer更新を拒否し、保存値不変とHTML escapeを確認する."""
    app = hr_app(database)
    for username in ("a-editor", "a-viewer"):
        app.state.identity.set_password(username, "synthetic-password")
    with database.connection() as conn:
        conn.execute(
            "UPDATE employees SET name = %s WHERE tenant_id = %s AND local_id = %s",
            ("<script>合成</script>", "A", 1),
        )
        before = conn.execute(
            "SELECT tenant_id, local_id, name, department, status, archived, version "
            "FROM employees ORDER BY tenant_id, local_id"
        ).fetchall()
        entries_before = conn.execute(
            "SELECT tenant_id, local_id, employee_id, started_at, ended_at, voided, version "
            "FROM attendance ORDER BY tenant_id, local_id"
        ).fetchall()
    with (
        TestClient(app, base_url=ORIGIN, follow_redirects=False) as hr,
        TestClient(
            attendance_app(database), base_url=ORIGIN, follow_redirects=False
        ) as attendance,
    ):
        csrf = login(hr)
        html = hr.get("/employees/1").text
        assert "<script>" not in html and "&lt;script&gt;合成&lt;/script&gt;" in html
        for action in ("retire", "archive"):
            assert (
                hr.post(
                    f"/employees/92/{action}",
                    data={"csrf": csrf, "version": "1"},
                    headers={"Origin": ORIGIN},
                ).status_code
                == 404
            )
        csrf = login(hr, "a-viewer")
        attendance.cookies.update(hr.cookies)
        mutations = (
            (
                hr,
                "/employees",
                {"number": "DENIED", "name": "拒否", "department": "開発"},
            ),
            (
                hr,
                "/employees/1/edit",
                {"version": "1", "name": "拒否", "department": "開発"},
            ),
            (hr, "/employees/1/retire", {"version": "1"}),
            (hr, "/employees/1/archive", {"version": "1"}),
            (attendance, "/entries", {"employee_id": "1"}),
            (attendance, "/entries/1/out", {"version": "1"}),
            (attendance, "/entries/1/void", {"version": "1"}),
            (
                attendance,
                "/entries/1/correct",
                {
                    "version": "1",
                    "started": "2026-12-17T00:00:00Z",
                    "ended": "2026-12-17T08:00:00Z",
                },
            ),
        )
        for client, path, fields in mutations:
            assert (
                client.post(
                    path, data={"csrf": csrf, **fields}, headers={"Origin": ORIGIN}
                ).status_code
                == 403
            )
    with database.connection() as conn:
        assert (
            conn.execute(
                "SELECT tenant_id, local_id, name, department, status, archived, version "
                "FROM employees ORDER BY tenant_id, local_id"
            ).fetchall()
            == before
        )
        assert (
            conn.execute(
                "SELECT tenant_id, local_id, employee_id, started_at, ended_at, voided, version "
                "FROM attendance ORDER BY tenant_id, local_id"
            ).fetchall()
            == entries_before
        )
