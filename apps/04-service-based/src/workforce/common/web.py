"""FastAPIの入口制約・safe error・SSRを担当し、業務SQLを持たない.

同期routeのDB処理はFastAPIのthreadpoolへ委ねる。ASGIでのbody読取は上限付きにし、
Cookie由来の主体とCSRFを検証してから業務serviceへ渡す。
"""

import json
import logging
import secrets
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from jinja2 import Environment, FileSystemLoader, select_autoescape
from psycopg_pool import PoolTimeout
from pydantic import ValidationError

from workforce.common.contracts import Actor, Rejected
from workforce.common.db import Database
from workforce.common.identity import Identity, Session
from workforce.common.query import JST, Query

ORIGIN = "http://127.0.0.1:18004"
COOKIE = "wf04_session"
ERRORS = {
    400: "入力を確認してください。",
    401: "ログインしてください。",
    403: "この操作は許可されていません。",
    404: "対象が見つかりません。",
    409: "状態または更新競合を確認してください。",
    429: "少し待って再試行してください。",
    503: "現在処理できません。復旧後に再試行してください。",
}
LOGGER = logging.getLogger("workforce.request")


def show_time(value: datetime | None) -> str:
    """保存された瞬間をJST表示し、未終了を利用者へ分かる形にする."""
    return (
        value.astimezone(JST).strftime("%Y-%m-%d %H:%M:%S JST") if value else "未終了"
    )


def integer(value: str) -> int:
    """formのID/versionを正の整数に限定し、巨大値をDBへ送らない."""
    if not value.isascii() or not value.isdecimal() or not 1 <= len(value) <= 9:
        raise Rejected(400)
    result = int(value)
    if result < 1:
        raise Rejected(400)
    return result


class Web:
    """appごとのidentityとtemplate環境を保持し、任意HTMLやredirectを受け取らない."""

    def __init__(self, database: Database, service: str) -> None:
        """所有serviceのtemplateと共通baseだけを探索し、HTMLをautoescapeする."""
        self.identity = Identity(database)
        self.service = service
        root = Path(__file__).resolve().parents[1]
        self.templates = Environment(
            loader=FileSystemLoader(
                [str(root / service / "templates"), str(root / "common/templates")]
            ),
            autoescape=select_autoescape(["html"]),
        )
        self.templates.filters["jst"] = show_time

    def actor(self, request: Request) -> Actor:
        """CookieをDBで認証し、query/headerのtenantは採用しない."""
        actor = self.identity.actor(request.cookies.get(COOKIE, ""))
        request.state.tenant = actor.tenant
        return actor

    def query(self, request: Request) -> Query:
        """未知fieldと重複queryを拒否し、値の型/長さ/page上限を検証する."""
        if len(request.url.query) > 2048:
            raise Rejected(400)
        if len(request.query_params.multi_items()) != len(request.query_params):
            raise Rejected(400)
        return Query.model_validate(dict(request.query_params))

    async def form(self, request: Request, keys: set[str]) -> dict[str, str]:
        """bodyを8KiBまでstream読取し、UTF8/重複/未知fieldを確認する."""
        if (
            request.headers.get("content-type", "").split(";")[0]
            != "application/x-www-form-urlencoded"
        ):
            raise Rejected(400)
        body = bytearray()
        async for part in request.stream():
            body.extend(part)
            if len(body) > 8192:
                raise Rejected(400)
        pairs = parse_qsl(
            body.decode("utf-8", errors="strict"),
            strict_parsing=True,
            keep_blank_values=True,
            max_num_fields=20,
            errors="strict",
        )
        fields = dict(pairs)
        if len(pairs) != len(fields) or set(fields) - {"return_query"} != keys | {
            "csrf"
        }:
            raise Rejected(400)
        Query.model_validate(
            dict(parse_qsl(fields.get("return_query", ""), max_num_fields=20))
        )
        return fields

    def authorize(self, request: Request, fields: dict[str, str]) -> Actor:
        """同期route内でCSRFと主体をDB照合し、asyncのbody読取から分離する."""
        self.identity.check_csrf(request.cookies.get(COOKIE, ""), fields["csrf"])
        return self.actor(request)

    def render(self, template: str, **context: object) -> HTMLResponse:
        """固定名のtemplateへ検証済み値を渡し、HTML文脈のescapeを維持する."""
        return HTMLResponse(self.templates.get_template(template).render(**context))

    def page(self, request: Request, template: str, **context: object) -> HTMLResponse:
        """認証済み主体とCSRFをSSRへ渡し、bodyやcookieをlogへ出さない."""
        actor = self.actor(request)
        csrf = self.identity.lookup(request.cookies.get(COOKIE, ""))["csrf"]
        return self.render(
            template, actor=actor, csrf=csrf, return_query=request.url.query, **context
        )

    def saved(self, path: str, fields: dict[str, str]) -> RedirectResponse:
        """保存結果の固定通知と、検証済み検索条件だけをPRGの遷移先へ渡す."""
        query = Query.model_validate(dict(parse_qsl(fields.get("return_query", ""))))
        query.notice = "saved"
        return redirect(path, urlencode(query.model_dump()))


def set_cookie(response: Response, session: Session) -> None:
    """ローカルHTTPのCookie設定を固定する。公開時のTLS/Secureとは区別する."""
    response.set_cookie(
        COOKIE, session.token, httponly=True, samesite="lax", max_age=1800, path="/"
    )


def form_dependency(
    web: Web, keys: set[str]
) -> Callable[[Request], Awaitable[dict[str, str]]]:
    """routeごとの許可fieldを固定し、上限付きbody読取だけをasync依存へ置く."""

    async def read(request: Request) -> dict[str, str]:
        """同期routeへ検証済みのfield集合を渡し、DBはまだ呼ばない."""
        return await web.form(request, keys)

    return read


def redirect(path: str, query: str = "") -> RedirectResponse:
    """PRGの行先を固定の自app画面へ限定し、外部redirectを作らない."""
    if path not in {"/employees", "/attendance", "/login"}:
        raise ValueError("Invalid redirect")
    return RedirectResponse(path + ("?" + query if query else ""), status_code=303)


def page_url(path: str, query: Query, page: int) -> str:
    """検索条件を保持して次/前pageを作り、値をURLとしてencodeする."""
    fields = query.model_dump()
    fields["page"] = page
    return path + "?" + urlencode(fields)


def base_app(web: Web) -> FastAPI:
    """入口制約とsafe errorを接続し、保護されない自動docsを増やさない."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.identity = web.identity

    @app.exception_handler(Rejected)
    async def rejected(request: Request, exc: Rejected) -> Response:
        """安全な固定文だけを返し、他tenant/SQL/認証値の存在を漏らさない."""
        return HTMLResponse(
            ERRORS.get(exc.status, "処理できません。")
            + '<p><a href="/login">ログインへ</a></p>',
            status_code=exc.status,
        )

    @app.middleware("http")
    async def guard(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Origin拒否時は下流へ進めず、例外を処理してから共通headerを付ける."""
        request_id = secrets.token_hex(8)
        try:
            if (
                request.method not in {"GET", "HEAD", "OPTIONS"}
                and request.headers.get("origin") != ORIGIN
            ):
                raise Rejected(403)
            response = await call_next(request)
        except Rejected as exc:
            response = await rejected(request, exc)
        except (ValidationError, ValueError, UnicodeError):
            response = await rejected(request, Rejected(400))
        except (psycopg.Error, PoolTimeout):
            response = await rejected(request, Rejected(503))
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; script-src 'none'; style-src 'self' 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
                "X-Frame-Options": "DENY",
                "X-Request-ID": request_id,
            }
        )
        metadata = {
            "request_id": request_id,
            "service": web.service,
            "tenant": getattr(request.state, "tenant", None),
            "status": response.status_code,
        }
        # 任意のURL/pathやbodyを含めず、固定のmetadataだけを相関可能なJSONにする。
        LOGGER.info(json.dumps(metadata), extra=metadata)
        return response

    @app.get("/health")
    def health() -> dict[str, str]:
        """processのHTTP入口だけを示し、DB停止の影響は業務操作で別に確認する."""
        return {"status": "ok"}

    return app
