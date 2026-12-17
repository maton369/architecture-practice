"""Attendanceの独立HTTP app。HRへ通信せず、共有DBで主体と社員を検証する."""

from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import Response

from workforce.attendance.service import Attendance
from workforce.common.db import Database
from workforce.common.web import (
    Web,
    base_app,
    form_dependency,
    integer,
    page_url,
)


def create_app(database: Database) -> FastAPI:
    """固有のpoolからrouteとsession照合を組み立てる."""
    web, attendance = Web(database, "attendance"), Attendance(database)
    app = base_app(web)

    @app.get("/attendance")
    def entries(request: Request) -> Response:
        """氏名/部署/日付と打刻状態で検索し、上限付きのpageを表示する."""
        query = web.query(request)
        items, total = attendance.search(web.actor(request), query)
        return web.page(
            request,
            "entries.html",
            items=items,
            total=total,
            query=query,
            previous=page_url("/attendance", query, max(1, query.page - 1)),
            following=page_url("/attendance", query, query.page + 1),
        )

    @app.get("/entries/{local_id}")
    def entry(request: Request, local_id: int) -> Response:
        """同じ社員/時刻の表示部品で、自社打刻の詳細を示す."""
        item = attendance.detail(web.actor(request), local_id)
        return web.page(request, "entry.html", item=item)

    @app.post("/entries")
    def clock_in(
        request: Request,
        fields: Annotated[
            dict[str, str], Depends(form_dependency(web, {"employee_id"}))
        ],
    ) -> Response:
        """server時刻で出勤し、利用者が任意の状態/時刻を確定できなくする."""
        attendance.clock_in(
            web.authorize(request, fields), integer(fields["employee_id"])
        )
        return web.saved("/attendance", fields)

    @app.post("/entries/{local_id}/out")
    def clock_out(
        request: Request,
        local_id: int,
        fields: Annotated[dict[str, str], Depends(form_dependency(web, {"version"}))],
    ) -> Response:
        """version付きで未終了を一度だけ閉じる."""
        attendance.clock_out(
            web.authorize(request, fields), local_id, integer(fields["version"])
        )
        return web.saved("/attendance", fields)

    @app.post("/entries/{local_id}/correct")
    def correct(
        request: Request,
        local_id: int,
        fields: Annotated[
            dict[str, str],
            Depends(form_dependency(web, {"version", "started", "ended"})),
        ],
    ) -> Response:
        """timezone付きの訂正時刻を受け取り、業務の区間/状態検証へ渡す."""
        attendance.correct(
            web.authorize(request, fields),
            local_id,
            integer(fields["version"]),
            datetime.fromisoformat(fields["started"]),
            datetime.fromisoformat(fields["ended"]),
        )
        return web.saved("/attendance", fields)

    @app.post("/entries/{local_id}/void")
    def void(
        request: Request,
        local_id: int,
        fields: Annotated[dict[str, str], Depends(form_dependency(web, {"version"}))],
    ) -> Response:
        """確認formの送信後、終了済み打刻を無効化する."""
        attendance.void(
            web.authorize(request, fields), local_id, integer(fields["version"])
        )
        return web.saved("/attendance", fields)

    return app
