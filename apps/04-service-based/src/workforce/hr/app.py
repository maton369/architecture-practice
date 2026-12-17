"""HRの独立HTTP app。認証と社員操作だけを組み立て、Attendanceをimportしない."""

from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import Response

from workforce.common.db import Database
from workforce.common.web import (
    COOKIE,
    Web,
    base_app,
    form_dependency,
    integer,
    page_url,
    redirect,
    set_cookie,
)
from workforce.hr.service import HR


def create_app(database: Database) -> FastAPI:
    """既存poolを受け取り、同期routeへDB/KDFを閉じ込める."""
    web, hr = Web(database, "hr"), HR(database)
    app = base_app(web)

    @app.get("/")
    def home() -> Response:
        """単一入口から社員画面へ案内する."""
        return redirect("/employees")

    @app.get("/login")
    def login_page() -> Response:
        """login前の短命sessionを作り、固定passwordや個人profileを使わない."""
        session = web.identity.create_session()
        response = web.render("login.html", csrf=session.csrf)
        set_cookie(response, session)
        return response

    @app.post("/login")
    def login(
        request: Request,
        fields: Annotated[
            dict[str, str], Depends(form_dependency(web, {"username", "password"}))
        ],
    ) -> Response:
        """実KDFを通してsessionを回転し、成功後はPRGで社員画面へ戻る."""
        session = web.identity.login(
            request.cookies.get(COOKIE, ""),
            fields["csrf"],
            fields["username"],
            fields["password"],
            request.client.host if request.client else "local",
        )
        response = redirect("/employees")
        set_cookie(response, session)
        return response

    @app.post("/logout")
    def logout(
        request: Request,
        fields: Annotated[dict[str, str], Depends(form_dependency(web, set()))],
    ) -> Response:
        """共有sessionを失効させ、Cookieも消してloginへ戻る."""
        web.identity.logout(request.cookies.get(COOKIE, ""), fields["csrf"])
        response = redirect("/login")
        response.delete_cookie(COOKIE, path="/")
        return response

    @app.get("/employees")
    def employees(request: Request) -> Response:
        """社員の検索/filter/sort/pageを自社条件で取得し、同じ画面で詳細を示す."""
        query = web.query(request)
        items, total = hr.search(web.actor(request), query)
        return web.page(
            request,
            "employees.html",
            items=items,
            total=total,
            query=query,
            previous=page_url("/employees", query, max(1, query.page - 1)),
            following=page_url("/employees", query, query.page + 1),
        )

    @app.get("/employees/{local_id}")
    def employee(request: Request, local_id: int) -> Response:
        """詳細でもtenant条件を省略せず、別社専用IDは404にする."""
        item = hr.detail(web.actor(request), local_id)
        return web.page(request, "employee.html", item=item)

    @app.post("/employees")
    def create(
        request: Request,
        fields: Annotated[
            dict[str, str],
            Depends(form_dependency(web, {"number", "name", "department"})),
        ],
    ) -> Response:
        """登録可能な項目だけを受け取り、任意のtenant/statusを保存しない."""
        hr.create(
            web.authorize(request, fields),
            fields["number"],
            fields["name"],
            fields["department"],
        )
        return web.saved("/employees", fields)

    @app.post("/employees/{local_id}/edit")
    def edit(
        request: Request,
        local_id: int,
        fields: Annotated[
            dict[str, str],
            Depends(form_dependency(web, {"version", "name", "department"})),
        ],
    ) -> Response:
        """本人の権限とversionを確認し、更新後は一覧へ戻る."""
        hr.edit(
            web.authorize(request, fields),
            local_id,
            integer(fields["version"]),
            fields["name"],
            fields["department"],
        )
        return web.saved("/employees", fields)

    @app.post("/employees/{local_id}/retire")
    def retire(
        request: Request,
        local_id: int,
        fields: Annotated[dict[str, str], Depends(form_dependency(web, {"version"}))],
    ) -> Response:
        """退職の業務条件とlockはHRへ委ね、HTTPだけで確定しない."""
        hr.retire(web.authorize(request, fields), local_id, integer(fields["version"]))
        return web.saved("/employees", fields)

    @app.post("/employees/{local_id}/archive")
    def archive(
        request: Request,
        local_id: int,
        fields: Annotated[dict[str, str], Depends(form_dependency(web, {"version"}))],
    ) -> Response:
        """退職済みの論理削除を行い、打刻履歴は消さない."""
        hr.archive(web.authorize(request, fields), local_id, integer(fields["version"]))
        return web.saved("/employees", fields)

    return app
