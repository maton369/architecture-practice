//! HTTP/HTML入口。認証/業務の同期処理を上限付きblocking taskへ閉じる。

use axum::{
    Router,
    http::{HeaderValue, StatusCode, header},
    middleware::{self, Next},
    response::{IntoResponse, Response},
    routing::{get, post},
};
use lab_application::Commerce;
use lab_core::Error;
use lab_identity::Auth;
use std::{sync::Arc, time::Duration};
use tokio::sync::Semaphore;
use tower_http::timeout::TimeoutLayer;

/// 通常DBを変更しないCLIの専用演習。
mod ops;
pub use ops::smoke;

/// 外部入力のallowlistと厳密なdecode。
mod input;
/// 変更操作を認証済み業務APIへ渡す。
mod mutations;
/// origin/CSRF/本文上限と安全なerror。
mod security;
/// サーバー生成の3種類の画面。
mod views;

/// 全handlerで同じsession/業務設定と同時実行枠を共有する。
#[derive(Clone)]
pub struct WebState {
    /// SQL実行口を持たない業務service。
    app: Commerce,
    /// 同一registryの認証service。
    auth: Auth,
    /// POSTで完全一致を要求する固定local origin。
    origin: String,
    /// DB/KDFのblocking taskを最大4個に制限する。
    slots: Arc<Semaphore>,
}

impl WebState {
    /// runtime/testの組立て口。DB Connectionを受け取らない。
    pub fn new(app: Commerce, auth: Auth, origin: String) -> Self {
        Self {
            app,
            auth,
            origin,
            slots: Arc::new(Semaphore::new(4)),
        }
    }
    /// timeoutで待受futureが落ちても、permitは実blocking処理の完了まで保持する。
    async fn run<T: Send + 'static>(
        &self,
        work: impl FnOnce(Self) -> Result<T, Error> + Send + 'static,
    ) -> Result<T, security::Failure> {
        let permit = self
            .slots
            .clone()
            .try_acquire_owned()
            .map_err(|_| security::Failure::from(Error::Limited))?;
        let services = self.clone();
        tokio::task::spawn_blocking(move || {
            let _permit = permit;
            work(services)
        })
        .await
        .map_err(|_| security::Failure::from(Error::Unavailable))?
        .map_err(Into::into)
    }
}

/// routeを登録し終えてから保護layerを付け、全responseに安全headerを適用する。
pub fn router(state: WebState) -> Router {
    Router::new()
        .route(
            "/",
            get(|| async { axum::response::Redirect::to("/login") }),
        )
        .route(
            "/health",
            get(|| async {
                (
                    [(header::CONTENT_TYPE, "application/json")],
                    "{\"status\":\"ok\"}",
                )
            }),
        )
        .route(
            "/style.css",
            get(|| async {
                (
                    [(header::CONTENT_TYPE, "text/css; charset=utf-8")],
                    include_str!("../templates/style.css"),
                )
            }),
        )
        .route("/login", get(views::login).post(mutations::login))
        .route("/logout", post(mutations::logout))
        .route("/commerce", get(views::management))
        .route("/orders/{id}", get(views::detail))
        .route("/products", post(mutations::create))
        .route("/products/{id}", post(mutations::update))
        .route("/products/{id}/archive", post(mutations::archive))
        .route("/products/{id}/stock", post(mutations::stock))
        .route("/orders", post(mutations::order))
        .route("/orders/{id}/cancel", post(mutations::cancel))
        .route("/orders/{id}/hide", post(mutations::hide))
        .fallback(|| async { security::Failure::from(Error::NotFound) })
        .with_state(state)
        .layer(TimeoutLayer::with_status_code(
            StatusCode::REQUEST_TIMEOUT,
            Duration::from_secs(8),
        ))
        .layer(middleware::from_fn(headers))
}

/// ログはserver乱数・固定操作種別・statusだけ。本文/query/Cookieを出さない。
async fn headers(request: axum::extract::Request, next: Next) -> Response {
    let id = match lab_identity::random_token() {
        Ok(id) => id,
        Err(error) => return security::Failure::from(error).into_response(),
    };
    let operation = if request.method() == axum::http::Method::POST {
        "change"
    } else {
        "read"
    };
    let mut response = next.run(request).await;
    for (name, value) in [
        (
            "content-security-policy",
            "default-src 'none'; style-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
        ),
        ("x-content-type-options", "nosniff"),
        ("referrer-policy", "same-origin"),
        ("cache-control", "no-store"),
        ("x-frame-options", "DENY"),
    ] {
        response.headers_mut().insert(
            axum::http::HeaderName::from_static(name),
            HeaderValue::from_static(value),
        );
    }
    if let Ok(value) = HeaderValue::from_str(&id) {
        response.headers_mut().insert("x-request-id", value);
    }
    eprintln!(
        "request_id={id} operation={operation} status={}",
        response.status().as_u16()
    );
    response
}

/// 実routerを通すHTTP contractの試験。
#[cfg(test)]
mod tests;
