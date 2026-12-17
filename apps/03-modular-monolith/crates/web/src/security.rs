//! HTTPの共通防御。Origin/本文上限/入力契約/CSRFを業務呼出しより先に検査する。

use crate::{
    WebState,
    input::{self, Input},
};
use askama::Template;
use axum::{
    body::to_bytes,
    extract::Request,
    http::{HeaderMap, StatusCode, header},
    response::{Html, IntoResponse, Redirect, Response},
};
use lab_core::Error;
use lab_identity::{Proof, Session};

/// SQLや入力値を含めず、固定の安全な失敗をHTTPへ変換する。
pub(super) struct Failure {
    /// 拒否/競合/一時障害を区別するstatus。
    pub(super) status: StatusCode,
    /// coreの安全なmessageだけを持つ。
    message: String,
}

/// エラーでも自動escapeと通常のnavigationを維持する。
#[derive(Template)]
#[template(path = "error.html")]
struct ErrorPage<'a> {
    /// 固定の安全な説明。
    message: &'a str,
    /// 適切なHTTP status。
    status: u16,
}

impl From<Error> for Failure {
    /// エラー詳細ではなく契約のstatus/messageだけを外へ返す。
    fn from(error: Error) -> Self {
        let status = match error {
            Error::Invalid => StatusCode::BAD_REQUEST,
            Error::Unauthorized => StatusCode::UNAUTHORIZED,
            Error::Forbidden => StatusCode::FORBIDDEN,
            Error::NotFound => StatusCode::NOT_FOUND,
            Error::Conflict => StatusCode::CONFLICT,
            Error::Limited => StatusCode::TOO_MANY_REQUESTS,
            Error::Unavailable => StatusCode::SERVICE_UNAVAILABLE,
        };
        Self {
            status,
            message: error.to_string(),
        }
    }
}
impl IntoResponse for Failure {
    /// template失敗の詳細も返さず、固定文面へ戻す。
    fn into_response(self) -> Response {
        match (ErrorPage {
            message: &self.message,
            status: self.status.as_u16(),
        })
        .render()
        {
            Ok(html) => (self.status, Html(html)).into_response(),
            Err(_) => (
                StatusCode::SERVICE_UNAVAILABLE,
                "処理を完了できませんでした",
            )
                .into_response(),
        }
    }
}

/// Cookieはsidだけを認証serviceへ渡す。重複/異常長を成功扱いにしない。
pub(super) fn cookie(headers: &HeaderMap) -> Result<String, Error> {
    let mut found = None;
    for header in headers.get_all(header::COOKIE) {
        for pair in header.to_str().map_err(|_| Error::Unauthorized)?.split(';') {
            if let Some(("sid", value)) = pair.trim().split_once('=') {
                if found.is_some()
                    || value.len() != 64
                    || !value.bytes().all(|ch| ch.is_ascii_hexdigit())
                {
                    return Err(Error::Unauthorized);
                }
                found = Some(value.to_owned());
            }
        }
    }
    found.ok_or(Error::Unauthorized)
}

/// 全POST handlerが使う入口。8KiB超を読込/parse前の上限として適用する。
pub(super) async fn form(
    state: &WebState,
    request: Request,
    allowed: &[&str],
) -> Result<(Input, String), Failure> {
    let headers = request.headers();
    if headers.get_all(header::ORIGIN).iter().count() != 1
        || headers
            .get(header::ORIGIN)
            .and_then(|value| value.to_str().ok())
            != Some(state.origin.as_str())
    {
        return Err(Error::Forbidden.into());
    }
    if headers.contains_key("x-tenant-id") || headers.contains_key("x-role") {
        return Err(Error::Forbidden.into());
    }
    if headers
        .get(header::CONTENT_TYPE)
        .and_then(|value| value.to_str().ok())
        .and_then(|value| value.split(';').next())
        != Some("application/x-www-form-urlencoded")
    {
        return Err(Error::Invalid.into());
    }
    let id = cookie(headers)?;
    let body = to_bytes(request.into_body(), 8192)
        .await
        .map_err(|_| Failure {
            status: StatusCode::PAYLOAD_TOO_LARGE,
            message: "入力は8KiB以内にしてください".to_owned(),
        })?;
    let raw = std::str::from_utf8(&body).map_err(|_| Error::Invalid)?;
    let input = input::parse(raw, allowed)?;
    state.auth.check_csrf(&Proof {
        id: &id,
        csrf: &input.csrf,
    })?;
    Ok((input, id))
}

/// sessionはHTTP-only、用途別CSRFと同じ値をCookieへ載せない。
pub(super) fn session_response(session: &Session, location: &str) -> Result<Response, Failure> {
    let mut response = Redirect::to(location).into_response();
    set_cookie(&mut response, session)?;
    Ok(response)
}

/// localhost HTTPではSecureを設定せず、一般公開HTTPSとの差はADRに残す。
pub(super) fn set_cookie(response: &mut Response, session: &Session) -> Result<(), Failure> {
    let value = format!(
        "sid={}; Path=/; HttpOnly; SameSite=Strict; Max-Age=1800",
        session.id()
    );
    response.headers_mut().insert(
        header::SET_COOKIE,
        value.parse().map_err(|_| Error::Unavailable)?,
    );
    Ok(())
}
