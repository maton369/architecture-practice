//! 公開DTOからHTML contextを作る。SQLやpasswordをtemplateへ渡さない。

use crate::{
    WebState,
    input::{self, Input},
    security::{self, Failure},
};
use askama::Template;
use axum::{
    extract::{OriginalUri, Path, State},
    http::HeaderMap,
    response::{Html, IntoResponse, Response},
};
use lab_application::{CatalogSearch, OrderRecord, OrderSearch, ProductView};
use lab_core::Error;

/// ログイン画面はpasswordの保持fieldを持たない。
#[derive(Template)]
#[template(path = "login.html")]
struct LoginPage {
    /// 未認証sessionに結び付けるCSRF。
    csrf: String,
    /// 有限長の利用者名だけを保持する。
    username: String,
    /// 未知user/誤passwordで同じ安全な説明。
    message: String,
}

/// 商品と在庫を合成した行。冪等keyはformごとに発行する。
pub(super) struct ProductRow {
    /// 自店舗の公開DTO。
    item: ProductView,
    /// 注文formのkey。
    key: String,
}

/// 全business viewの有限なcontext。hash/password/session IDは含めない。
#[derive(Template)]
#[template(path = "management.html")]
pub(super) struct ManagementPage {
    /// products/orders/detailの固定集合。
    view: String,
    /// 認証済みusername。
    username: String,
    /// 認証済みtenant。
    tenant: String,
    /// editorだけが更新formを使える。
    editor: bool,
    /// 各formのCSRF。
    csrf: String,
    /// 新規注文停止時は操作を説明する。
    checkout: bool,
    /// 最大50件の商品。
    products: Vec<ProductRow>,
    /// 最大50件の注文。
    orders: Vec<OrderRecord>,
    /// 自店舗の注文詳細。
    detail: Option<OrderRecord>,
    /// filter後の件数。
    total: usize,
    /// 検索条件とpageの保持。
    query: Input,
    /// 作成失敗時の有効項目。passwordを持ち込まない。
    retained: Input,
    /// canonicalな一覧query。redirectは自originに限定する。
    return_query: String,
    /// 前page。空ならlinkを出さない。
    previous: String,
    /// 次page。上限時は空。
    next: String,
    /// POST成功後の固定通知。検索やpage操作で消す。
    feedback: String,
    /// 安全な操作結果/失敗説明。
    message: String,
}

/// typeを持つHTML contextのrender失敗を安全な503へ変換する。
fn html(value: &impl Template) -> Result<Response, Failure> {
    Ok(Html(value.render().map_err(|_| Error::Unavailable)?).into_response())
}

/// GET loginでは既存pre-sessionを再利用し、passwordは常に空にする。
pub(super) async fn login(
    State(state): State<WebState>,
    headers: HeaderMap,
) -> Result<Response, Failure> {
    let session = security::cookie(&headers)
        .ok()
        .and_then(|id| state.auth.session(&id).ok())
        .map(Ok)
        .unwrap_or_else(|| state.auth.create_session())?;
    let mut response = html(&LoginPage {
        csrf: session.csrf().to_owned(),
        username: String::new(),
        message: String::new(),
    })?;
    security::set_cookie(&mut response, &session)?;
    Ok(response)
}

/// 未知/誤passwordを区別せず、平文passwordをresponseへ再掲しない。
pub(super) fn login_failure(
    state: &WebState,
    id: &str,
    username: String,
    failure: Failure,
) -> Result<Response, Failure> {
    let session = state.auth.session(id)?;
    let username = if username.len() <= 40 {
        username
    } else {
        String::new()
    };
    let mut response = html(&LoginPage {
        csrf: session.csrf().to_owned(),
        username,
        message: "利用者名またはパスワードを確認してください。上限時は少し待ってください。"
            .to_owned(),
    })?;
    *response.status_mut() = failure.status;
    Ok(response)
}

/// 未知queryを拒否し、sort/state/pageを業務と同じ契約で検査する。
pub(super) fn query(raw: &str) -> Result<Input, Error> {
    let mut value = input::parse(
        raw,
        &[
            "notice",
            "view",
            "q",
            "category",
            "availability",
            "archived",
            "sort",
            "state",
            "hidden",
            "page",
            "size",
        ],
    )?;
    notice(&value.notice)?;
    value.view = input::default(value.view, "products");
    if !["products", "orders"].contains(&value.view.as_str()) {
        return Err(Error::Invalid);
    }
    value.sort = input::default(
        value.sort,
        if value.view == "products" {
            "name_asc"
        } else {
            "created_desc"
        },
    );
    value.availability = input::default(value.availability, "all");
    value.archived = input::default(value.archived, "active");
    value.page = input::default(value.page, "1");
    value.size = input::default(value.size, "20");
    if value.view == "products" {
        catalog_filter(&value)?.validate()?;
    } else {
        order_filter(&value)?.validate()?;
    }
    Ok(value)
}

/// canonical queryは値をencodeし、絶対URLや任意pathへredirectしない。
pub(super) fn encoded(value: &Input) -> Result<String, Error> {
    serde_urlencoded::to_string([
        ("view", &value.view),
        ("q", &value.q),
        ("category", &value.category),
        ("availability", &value.availability),
        ("archived", &value.archived),
        ("sort", &value.sort),
        ("state", &value.state),
        ("hidden", &value.hidden),
        ("page", &value.page),
        ("size", &value.size),
    ])
    .map_err(|_| Error::Invalid)
}

/// 商品filterは公開DTOの合成処理へ渡す。
fn catalog_filter(value: &Input) -> Result<CatalogSearch, Error> {
    Ok(CatalogSearch {
        query: value.q.clone(),
        category: value.category.clone(),
        availability: value.availability.clone(),
        archived: value.archived.clone(),
        sort: value.sort.clone(),
        page: value.page.parse().map_err(|_| Error::Invalid)?,
        size: value.size.parse().map_err(|_| Error::Invalid)?,
    })
}

/// 注文filterはsnapshot所有moduleへ渡す。
fn order_filter(value: &Input) -> Result<OrderSearch, Error> {
    if !["", "true"].contains(&value.hidden.as_str()) {
        return Err(Error::Invalid);
    }
    Ok(OrderSearch {
        query: value.q.clone(),
        state: value.state.clone(),
        include_hidden: value.hidden == "true",
        sort: value.sort.clone(),
        page: input::integer(&value.page)?,
        size: input::integer(&value.size)?,
    })
}

/// 初期contextは信頼済みActor/sessionからだけ身元を埋める。
fn base(state: &WebState, id: &str, query: Input) -> Result<ManagementPage, Error> {
    let actor = state.auth.actor(id)?;
    let session = state.auth.session(id)?;
    Ok(ManagementPage {
        view: query.view.clone(),
        username: actor.username()?.to_owned(),
        tenant: actor.tenant()?.to_owned(),
        editor: actor.require_edit().is_ok(),
        csrf: session.csrf().to_owned(),
        checkout: state.app.checkout_enabled(),
        products: Vec::new(),
        orders: Vec::new(),
        detail: None,
        total: 0,
        return_query: encoded(&query)?,
        feedback: notice(&query.notice)?.to_owned(),
        query,
        retained: Input::default(),
        previous: String::new(),
        next: String::new(),
        message: String::new(),
    })
}

/// 同じsnapshotの公開結果を最大50件のcontextへ入れる。
fn build(state: WebState, id: String, query: Input) -> Result<ManagementPage, Error> {
    let actor = state.auth.actor(&id)?;
    let mut page = base(&state, &id, query)?;
    if page.view == "products" {
        let result = state.app.catalog(&actor, &catalog_filter(&page.query)?)?;
        page.total = result.total;
        for item in result.items {
            page.products.push(ProductRow {
                item,
                key: lab_identity::random_token()?,
            });
        }
    } else {
        let result = state.app.orders(&actor, &order_filter(&page.query)?)?;
        page.total = usize::try_from(result.total).map_err(|_| Error::Unavailable)?;
        page.orders = result.items;
    }
    let current = input::integer(&page.query.page)?;
    if current > 1 {
        page.query.page = (current - 1).to_string();
        page.previous = format!("/commerce?{}", encoded(&page.query)?);
    }
    let size = input::integer(&page.query.size)?;
    if current < 1000 && (current * size) < page.total as i64 {
        page.query.page = (current + 1).to_string();
        page.next = format!("/commerce?{}", encoded(&page.query)?);
    }
    page.query.page = current.to_string();
    Ok(page)
}

/// 一覧は認証した店舗だけを表示し、空状態を401/403と混同しない。
pub(super) async fn management(
    State(state): State<WebState>,
    headers: HeaderMap,
    OriginalUri(uri): OriginalUri,
) -> Result<Response, Failure> {
    let id = security::cookie(&headers)?;
    let query = query(uri.query().unwrap_or(""))?;
    let page = state.run(move |state| build(state, id, query)).await?;
    html(&page)
}

/// 詳細は同じ管理shellを使い、他店舗IDの情報を含めない。
pub(super) async fn detail(
    State(state): State<WebState>,
    headers: HeaderMap,
    Path(id): Path<i64>,
) -> Result<Response, Failure> {
    let cookie = security::cookie(&headers)?;
    let page = state
        .run(move |state| {
            let actor = state.auth.actor(&cookie)?;
            let mut page = base(&state, &cookie, query("view=orders")?)?;
            page.view = "detail".to_owned();
            page.detail = Some(state.app.order(&actor, id)?);
            Ok(page)
        })
        .await?;
    html(&page)
}

/// 登録失敗時は有効な入力だけを保持し、古い値を黙って最新値へ置き換えない。
pub(super) async fn create_failure(
    state: &WebState,
    id: String,
    retained: Input,
    failure: Failure,
) -> Result<Response, Failure> {
    let query = query(&retained.return_query)?;
    let mut page = state.run(move |state| build(state, id, query)).await?;
    page.retained = retained;
    page.message = "保存できませんでした。入力と現在の状態を確認してください。".to_owned();
    let mut response = html(&page)?;
    *response.status_mut() = failure.status;
    Ok(response)
}

/// 通知に任意のmessageを許可せず、表示だけの固定集合として扱う。
fn notice(value: &str) -> Result<&'static str, Error> {
    match value {
        "" => Ok(""),
        "product-created" => Ok(
            "商品と在庫を登録しました。検索条件により一覧に表示されない場合は商品名で検索してください。",
        ),
        "product-updated" => Ok("商品を更新しました。"),
        "stock-adjusted" => Ok("在庫を補正しました。"),
        "product-archived" => Ok("商品を販売停止にしました。SKUと注文履歴は残っています。"),
        "order-hidden" => Ok("取消済み注文を通常の一覧から非表示にしました。"),
        _ => Err(Error::Invalid),
    }
}
