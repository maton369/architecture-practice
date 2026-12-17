//! HTTPの変更操作。共通防御の後、認証済み主体でapplicationを呼ぶ。

use crate::{
    WebState,
    input::{Input, integer},
    security::{self, Failure},
    views,
};
use axum::{
    extract::{ConnectInfo, Path, Request, State},
    response::{IntoResponse, Redirect, Response},
};
use lab_application::{Commerce, OrderRequest, ProductDraft};
use lab_core::{Error, bounded_text, token};
use lab_identity::{Actor, Credentials, Proof};

/// redirect先を閉じたquery契約から作り、保存後に不正redirectで失敗しないよう先に検査する。
fn return_location(value: &str) -> Result<String, Error> {
    Ok(format!(
        "/commerce?{}",
        views::encoded(&views::query(value)?)?
    ))
}

/// 認証・roleの拒否時は業務serviceを呼ばない。
async fn change<T: Send + 'static>(
    state: &WebState,
    id: String,
    work: impl FnOnce(&Commerce, &Actor) -> Result<T, Error> + Send + 'static,
) -> Result<T, Failure> {
    state
        .run(move |state| {
            let actor = state.auth.actor(&id)?;
            actor.require_edit()?;
            work(&state.app, &actor)
        })
        .await
}

/// loginだけは未認証sessionを使い、成功時にCookie/CSRFを回転する。
pub(super) async fn login(
    State(state): State<WebState>,
    ConnectInfo(peer): ConnectInfo<std::net::SocketAddr>,
    request: Request,
) -> Result<Response, Failure> {
    let (input, id) = security::form(&state, request, &["csrf", "username", "password"]).await?;
    let username = input.username.clone();
    let saved = id.clone();
    let result = state
        .run(move |state| {
            state.auth.login(
                Proof {
                    id: &id,
                    csrf: &input.csrf,
                },
                Credentials {
                    username: input.username,
                    password: input.password,
                    ip: peer.ip(),
                },
            )
        })
        .await;
    match result {
        Ok(session) => security::session_response(&session, "/commerce"),
        Err(failure) => views::login_failure(&state, &saved, username, failure),
    }
}

/// logoutは変更操作なのでOrigin/CSRFを省略せず、既存Actorも失効する。
pub(super) async fn logout(
    State(state): State<WebState>,
    request: Request,
) -> Result<Response, Failure> {
    let (input, id) = security::form(&state, request, &["csrf"]).await?;
    let session = state
        .run(move |state| {
            state.auth.actor(&id)?;
            state.auth.logout(Proof {
                id: &id,
                csrf: &input.csrf,
            })
        })
        .await?;
    security::session_response(&session, "/login")
}

/// 価格/数量の範囲もHTTPで検査し、業務側の検査を省略しない。
fn draft(input: &Input) -> Result<(ProductDraft, i64), Error> {
    token(&input.sku, 20)?;
    let price = integer(&input.price)?;
    let quantity = integer(&input.quantity)?;
    if !(1..=1_000_000).contains(&price) || !(0..=10000).contains(&quantity) {
        return Err(Error::Invalid);
    }
    Ok((
        ProductDraft {
            sku: input.sku.clone(),
            name: bounded_text(&input.name, 100)?,
            category: bounded_text(&input.category, 40)?,
            price,
        },
        quantity,
    ))
}

/// 作成失敗では有効項目だけを保持する。passwordがあるformはこの経路へ渡さない。
fn retain(mut input: Input) -> Input {
    if token(&input.sku, 20).is_err() {
        input.sku.clear();
    }
    input.name = bounded_text(&input.name, 100).unwrap_or_default();
    input.category = bounded_text(&input.category, 40).unwrap_or_default();
    if !matches!(integer(&input.price), Ok(1..=1_000_000)) {
        input.price.clear();
    }
    if !matches!(integer(&input.quantity), Ok(0..=10000)) {
        input.quantity.clear();
    }
    input
}

/// 商品と在庫の登録を一つのapplication操作へ渡す。
pub(super) async fn create(
    State(state): State<WebState>,
    request: Request,
) -> Result<Response, Failure> {
    let (input, id) = security::form(
        &state,
        request,
        &[
            "csrf",
            "return_query",
            "sku",
            "name",
            "category",
            "price",
            "quantity",
        ],
    )
    .await?;
    let location = return_location(&input.return_query)?;
    let saved = id.clone();
    let result = match draft(&input) {
        Ok((draft, quantity)) => {
            change(&state, id, move |app, actor| {
                app.create_product(actor, &draft, quantity)
            })
            .await
        }
        Err(error) => Err(error.into()),
    };
    match result {
        Ok(_) => Ok(Redirect::to(&format!("{location}&notice=product-created")).into_response()),
        Err(failure) => views::create_failure(&state, saved, retain(input), failure).await,
    }
}

/// 更新bodyにSKU/tenant/roleを許可せず、期待version付きで編集する。
pub(super) async fn update(
    State(state): State<WebState>,
    Path(id): Path<i64>,
    request: Request,
) -> Result<Response, Failure> {
    let (input, cookie) = security::form(
        &state,
        request,
        &[
            "csrf",
            "return_query",
            "name",
            "category",
            "price",
            "version",
        ],
    )
    .await?;
    let location = return_location(&input.return_query)?;
    let price = integer(&input.price)?;
    let version = integer(&input.version)?;
    let name = bounded_text(&input.name, 100)?;
    let category = bounded_text(&input.category, 40)?;
    change(&state, cookie, move |app, actor| {
        app.update_product(actor, id, (version, &name, &category, price))
    })
    .await?;
    Ok(Redirect::to(&format!("{location}&notice=product-updated")).into_response())
}

/// 販売停止は確認formからだけ実行する。
pub(super) async fn archive(
    State(state): State<WebState>,
    Path(id): Path<i64>,
    request: Request,
) -> Result<Response, Failure> {
    let (input, cookie) =
        security::form(&state, request, &["csrf", "return_query", "version"]).await?;
    let location = return_location(&input.return_query)?;
    let version = integer(&input.version)?;
    change(&state, cookie, move |app, actor| {
        app.archive_product(actor, id, version)
    })
    .await?;
    Ok(Redirect::to(&format!("{location}&notice=product-archived")).into_response())
}

/// 在庫versionを商品versionと取り違えないよう、別formで渡す。
pub(super) async fn stock(
    State(state): State<WebState>,
    Path(id): Path<i64>,
    request: Request,
) -> Result<Response, Failure> {
    let (input, cookie) = security::form(
        &state,
        request,
        &["csrf", "return_query", "version", "quantity"],
    )
    .await?;
    let location = return_location(&input.return_query)?;
    let version = integer(&input.version)?;
    let quantity = integer(&input.quantity)?;
    change(&state, cookie, move |app, actor| {
        app.adjust_stock(actor, id, (version, quantity))
    })
    .await?;
    Ok(Redirect::to(&format!("{location}&notice=stock-adjusted")).into_response())
}

/// 注文失敗後も同じkey/payloadを明示再送でき、確定済みなら同じ詳細へ戻す。
pub(super) async fn order(
    State(state): State<WebState>,
    request: Request,
) -> Result<Response, Failure> {
    let (input, cookie) = security::form(
        &state,
        request,
        &[
            "csrf",
            "return_query",
            "product_id",
            "product_version",
            "quantity",
            "key",
        ],
    )
    .await?;
    return_location(&input.return_query)?;
    let order = OrderRequest {
        product_id: integer(&input.product_id)?,
        product_version: integer(&input.product_version)?,
        quantity: integer(&input.quantity)?,
        key: input.key.clone(),
    };
    order.validate()?;
    let saved = cookie.clone();
    match change(&state, cookie, move |app, actor| {
        app.place_order(actor, &order)
    })
    .await
    {
        Ok(order) => Ok(Redirect::to(&format!("/orders/{}", order.id)).into_response()),
        Err(failure)
            if [
                axum::http::StatusCode::CONFLICT,
                axum::http::StatusCode::SERVICE_UNAVAILABLE,
            ]
            .contains(&failure.status) =>
        {
            views::create_failure(&state, saved, input, failure).await
        }
        Err(failure) => Err(failure),
    }
}

/// 取消しは在庫返却と一体で、再送でも二重返却しない。
pub(super) async fn cancel(
    State(state): State<WebState>,
    Path(id): Path<i64>,
    request: Request,
) -> Result<Response, Failure> {
    let (input, cookie) =
        security::form(&state, request, &["csrf", "return_query", "version"]).await?;
    let version = integer(&input.version)?;
    return_location(&input.return_query)?;
    change(&state, cookie, move |app, actor| {
        app.cancel_order(actor, id, version)
    })
    .await?;
    Ok(Redirect::to(&format!("/orders/{id}")).into_response())
}

/// 非表示にしてもkey/詳細を保持する。注文中は業務境界で拒否する。
pub(super) async fn hide(
    State(state): State<WebState>,
    Path(id): Path<i64>,
    request: Request,
) -> Result<Response, Failure> {
    let (input, cookie) =
        security::form(&state, request, &["csrf", "return_query", "version"]).await?;
    let version = integer(&input.version)?;
    let location = return_location(&input.return_query)?;
    change(&state, cookie, move |app, actor| {
        app.hide_order(actor, id, version)
    })
    .await?;
    Ok(Redirect::to(&format!("{location}&notice=order-hidden")).into_response())
}
