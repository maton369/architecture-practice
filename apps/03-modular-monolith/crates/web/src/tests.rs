//! HTTP入口から認証・拒否・HTML escape・原子性を確認する。

use super::{WebState, router};
use axum::{
    Router,
    body::{Body, to_bytes},
    extract::ConnectInfo,
    http::{Request, StatusCode, header},
};
use lab_application::Commerce;
use lab_db::Database;
use lab_identity::Auth;
use std::{
    net::SocketAddr,
    sync::{
        Arc,
        atomic::{AtomicU64, Ordering},
    },
};
use tower::ServiceExt;

/// synthetic DBを普通のvolumeから分離する。
struct Fixture {
    /// 終了時にDBを削除する。
    _directory: tempfile::TempDir,
    /// 実handlerを通るrouter。
    router: Router,
    /// 拒否後にhashを始めていないことを計数する。
    auth: Auth,
    /// HTTPでもsleepなしに期限境界を検査する。
    now: Arc<AtomicU64>,
}

impl Fixture {
    /// passwordは試験内だけの値で、通常初期化の値を読まない。
    fn new() -> Result<Self, Box<dyn std::error::Error>> {
        let directory = tempfile::tempdir()?;
        let db = Database::new(directory.path().join("http.sqlite"), false);
        db.initialize()?;
        let now = Arc::new(AtomicU64::new(1000));
        let clock = now.clone();
        let auth = Auth::new(db.clone(), Arc::new(move || clock.load(Ordering::SeqCst)))?;
        auth.set_password("a-editor", "synthetic-http-password")?;
        auth.set_password("b-viewer", "synthetic-http-password")?;
        let state = WebState::new(
            Commerce::new(db, true),
            auth.clone(),
            "http://127.0.0.1:18003".to_owned(),
        );
        Ok(Self {
            _directory: directory,
            router: router(state),
            auth,
            now,
        })
    }
}

/// 実値を失敗messageへ含めず、HTML formのCSRFだけを抽出する。
fn csrf(html: &str) -> Result<String, Box<dyn std::error::Error>> {
    html.split("name=\"csrf\" value=\"")
        .nth(1)
        .and_then(|part| part.split('"').next())
        .map(str::to_owned)
        .ok_or("CSRF field missing".into())
}

/// responseのsession値はassert失敗やlogへ出力しない。
async fn get_session(router: &Router) -> Result<(String, String), Box<dyn std::error::Error>> {
    let response = router
        .clone()
        .oneshot(Request::builder().uri("/login").body(Body::empty())?)
        .await?;
    let cookie = response
        .headers()
        .get(header::SET_COOKIE)
        .ok_or("Cookie missing")?
        .to_str()?
        .split(';')
        .next()
        .ok_or("Cookie missing")?
        .to_owned();
    let html = response_text(response).await?;
    Ok((cookie, csrf(&html)?))
}

/// POSTはsocket IPと固定originを明示し、外部serviceへ接続しない。
fn post(
    path: &str,
    cookie: &str,
    body: String,
) -> Result<Request<Body>, Box<dyn std::error::Error>> {
    Ok(Request::builder()
        .method("POST")
        .uri(path)
        .header(header::COOKIE, cookie)
        .header(header::ORIGIN, "http://127.0.0.1:18003")
        .header(header::CONTENT_TYPE, "application/x-www-form-urlencoded")
        .extension(ConnectInfo("127.0.0.1:35000".parse::<SocketAddr>()?))
        .body(Body::from(body))?)
}

/// 実loginの成功とCookie回転を確認してから、合成sessionをtestへ渡す。
async fn login_as(router: &Router, user: &str) -> Result<String, Box<dyn std::error::Error>> {
    let (cookie, token) = get_session(router).await?;
    let body = serde_urlencoded::to_string([
        ("csrf", token.as_str()),
        ("username", user),
        ("password", "synthetic-http-password"),
    ])?;
    let response = router
        .clone()
        .oneshot(post("/login", &cookie, body)?)
        .await?;
    assert_eq!(response.status(), StatusCode::SEE_OTHER);
    let logged = response
        .headers()
        .get(header::SET_COOKIE)
        .ok_or("Cookie missing")?
        .to_str()?
        .split(';')
        .next()
        .ok_or("Cookie missing")?
        .to_owned();
    assert!(logged != cookie);
    Ok(logged)
}

/// 大きなresponseでも上限を付けて読み、秘密のheaderを表示しない。
async fn response_text(
    response: axum::response::Response,
) -> Result<String, Box<dyn std::error::Error>> {
    Ok(String::from_utf8(
        to_bytes(response.into_body(), 2 * 1024 * 1024)
            .await?
            .to_vec(),
    )?)
}

/// login・Cookie回転・店舗越境・logout失効を実routerで検証する。
#[tokio::test]
async fn login_rotate_authorize_and_logout() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let logged = login_as(&f.router, "a-editor").await?;
    let response = f
        .router
        .clone()
        .oneshot(
            Request::builder()
                .uri("/commerce")
                .header(header::COOKIE, &logged)
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(response.status(), StatusCode::OK);
    assert!(response.headers().contains_key("content-security-policy"));
    let html = response_text(response).await?;
    assert!(html.contains("店舗Aの商品"));
    assert!(!html.contains("B専用"));
    let response = f
        .router
        .clone()
        .oneshot(
            Request::builder()
                .uri("/orders/999")
                .header(header::COOKIE, &logged)
                .body(Body::empty())?,
        )
        .await?;
    assert_eq!(response.status(), StatusCode::NOT_FOUND);
    let body = serde_urlencoded::to_string([("csrf", csrf(&html)?.as_str())])?;
    assert_eq!(
        f.router
            .clone()
            .oneshot(post("/logout", &logged, body)?)
            .await?
            .status(),
        StatusCode::SEE_OTHER
    );
    assert_eq!(
        f.router
            .oneshot(
                Request::builder()
                    .uri("/commerce")
                    .header(header::COOKIE, &logged)
                    .body(Body::empty())?
            )
            .await?
            .status(),
        StatusCode::UNAUTHORIZED
    );
    Ok(())
}

/// Origin/CSRF/本文上限/未知field/不正UTF8を拒否してKDFを始めない。
#[tokio::test]
async fn rejects_before_authentication_work() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let (cookie, token) = get_session(&f.router).await?;
    let bodies = [
        ("csrf=forged".to_owned(), StatusCode::FORBIDDEN),
        (format!("csrf={token}&unknown=yes"), StatusCode::BAD_REQUEST),
        ("x".repeat(8193), StatusCode::PAYLOAD_TOO_LARGE),
        (
            format!("csrf={token}&username=%FF&password=value"),
            StatusCode::BAD_REQUEST,
        ),
    ];
    for (body, expected) in bodies {
        assert_eq!(
            f.router
                .clone()
                .oneshot(post("/login", &cookie, body)?)
                .await?
                .status(),
            expected
        );
    }
    let mut request = post("/login", &cookie, format!("csrf={token}"))?;
    request.headers_mut().remove(header::ORIGIN);
    assert_eq!(
        f.router.oneshot(request).await?.status(),
        StatusCode::FORBIDDEN
    );
    assert_eq!(f.auth.hash_checks(), 0);
    Ok(())
}

/// 同じ実sessionでformを送り、秘密値をassertの診断に出さない。
async fn submit(
    router: &Router,
    cookie: &str,
    path: &str,
    fields: &[(&str, &str)],
) -> Result<StatusCode, Box<dyn std::error::Error>> {
    let body = serde_urlencoded::to_string(fields)?;
    Ok(router
        .clone()
        .oneshot(post(path, cookie, body)?)
        .await?
        .status())
}

/// 一覧queryも実HTTPの入力契約を通し、上限/検索/sortを確認する。
async fn fetch(
    router: &Router,
    cookie: &str,
    path: &str,
) -> Result<(StatusCode, String), Box<dyn std::error::Error>> {
    let response = router
        .clone()
        .oneshot(
            Request::builder()
                .uri(path)
                .header(header::COOKIE, cookie)
                .body(Body::empty())?,
        )
        .await?;
    let status = response.status();
    Ok((status, response_text(response).await?))
}

/// 拒否側の経路と最小form項目を、試験手順から分けて読む。
type MutationCase = (&'static str, Vec<(&'static str, &'static str)>);

/// 商品/在庫/注文の全変更経路へ別店舗専用IDを渡す。
fn cross_tenant_cases() -> [MutationCase; 6] {
    [
        (
            "/products/999",
            vec![
                ("version", "1"),
                ("name", "changed"),
                ("category", "test"),
                ("price", "1"),
            ],
        ),
        (
            "/products/999/stock",
            vec![("version", "1"), ("quantity", "1")],
        ),
        ("/products/999/archive", vec![("version", "1")]),
        ("/orders/999/cancel", vec![("version", "1")]),
        ("/orders/999/hide", vec![("version", "1")]),
        (
            "/orders",
            vec![
                ("product_id", "999"),
                ("product_version", "1"),
                ("quantity", "1"),
                ("key", "forbidden-order"),
            ],
        ),
    ]
}

/// 他社専用IDへの全変更経路と不正fieldは404/400で、DB bytesを変えない。
#[tokio::test]
async fn cross_tenant_mutations_preserve_storage() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let cookie = login_as(&f.router, "a-editor").await?;
    let token = csrf(&fetch(&f.router, &cookie, "/commerce").await?.1)?;
    let before = std::fs::read(f._directory.path().join("http.sqlite"))?;
    for (path, extra) in cross_tenant_cases() {
        let mut fields = vec![("csrf", token.as_str())];
        fields.extend(extra);
        assert_eq!(
            submit(&f.router, &cookie, path, &fields).await?,
            StatusCode::NOT_FOUND
        );
    }
    assert_eq!(
        submit(
            &f.router,
            &cookie,
            "/products",
            &[("csrf", &token), ("tenant", "B")]
        )
        .await?,
        StatusCode::BAD_REQUEST
    );
    let after = std::fs::read(f._directory.path().join("http.sqlite"))?;
    assert!(before == after, "Rejected operations changed the database");
    Ok(())
}

/// XSS文字列はHTMLとして実行可能な形で返さず、CRUDを画面入口から扱える。
#[tokio::test]
async fn product_crud_escapes_html_and_rejects_stale_version()
-> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let cookie = login_as(&f.router, "a-editor").await?;
    let token = csrf(&fetch(&f.router, &cookie, "/commerce").await?.1)?;
    let fields = [
        ("csrf", token.as_str()),
        ("sku", "XSS-1"),
        ("name", "<img src=x onerror=alert(1)>"),
        ("category", "教材"),
        ("price", "999"),
        ("quantity", "2"),
    ];
    assert_eq!(
        submit(&f.router, &cookie, "/products", &fields).await?,
        StatusCode::SEE_OTHER
    );
    let path = "/commerce?view=products&archived=all&size=50";
    let html = fetch(&f.router, &cookie, path).await?.1;
    assert!(!html.contains("<img src=x"));
    assert!(html.contains("onerror=alert(1)"));
    let update = [
        ("csrf", token.as_str()),
        ("name", "更新済み"),
        ("category", "教材"),
        ("price", "1000"),
        ("version", "1"),
    ];
    assert_eq!(
        submit(&f.router, &cookie, "/products/27", &update).await?,
        StatusCode::SEE_OTHER
    );
    assert_eq!(
        submit(&f.router, &cookie, "/products/27", &update).await?,
        StatusCode::CONFLICT
    );
    assert_eq!(
        submit(
            &f.router,
            &cookie,
            "/products/27/archive",
            &[("csrf", &token), ("version", "2")]
        )
        .await?,
        StatusCode::SEE_OTHER
    );
    Ok(())
}

/// viewerの更新拒否と、filter後page/未知sortの扱いを実入口で確認する。
#[tokio::test]
async fn viewer_and_query_limits_are_enforced() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let cookie = login_as(&f.router, "b-viewer").await?;
    let token = csrf(&fetch(&f.router, &cookie, "/commerce").await?.1)?;
    assert_eq!(
        submit(
            &f.router,
            &cookie,
            "/products/1/archive",
            &[("csrf", &token), ("version", "1")]
        )
        .await?,
        StatusCode::FORBIDDEN
    );
    for query in ["size=51", "page=0", "page=1001", "sort=DROP", "tenant=A"] {
        assert_eq!(
            fetch(&f.router, &cookie, &format!("/commerce?{query}"))
                .await?
                .0,
            StatusCode::BAD_REQUEST
        );
    }
    let query = serde_urlencoded::to_string([
        ("q", "店舗Bの商品2"),
        ("size", "1"),
        ("page", "2"),
        ("sort", "price_asc"),
    ])?;
    let (status, html) = fetch(&f.router, &cookie, &format!("/commerce?{query}")).await?;
    assert_eq!(status, StatusCode::OK);
    assert!(html.contains("店舗Bの商品21"));
    assert!(!html.contains("店舗Bの商品20</h3>"));
    assert!(html.contains("7件"));
    assert!(html.contains("page=1"));
    Ok(())
}

/// MCP専用の一時DBを最大15分公開する。通常runtimeと個人profileは使わない。
#[tokio::test]
#[ignore = "manual UI review on an isolated synthetic database"]
async fn ui_review_server() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    f.auth.set_password("a-viewer", "synthetic-http-password")?;
    f.auth.set_password("b-editor", "synthetic-http-password")?;
    let listener = tokio::net::TcpListener::bind("0.0.0.0:8080").await?;
    axum::serve(
        listener,
        f.router.into_make_service_with_connect_info::<SocketAddr>(),
    )
    .with_graceful_shutdown(async {
        tokio::time::sleep(std::time::Duration::from_secs(900)).await;
    })
    .await?;
    Ok(())
}

/// 保存後の検索条件を維持しつつ、同じpageに新商品がなくても結果を伝える。
#[tokio::test]
async fn creation_confirms_success_without_losing_search() -> Result<(), Box<dyn std::error::Error>>
{
    let f = Fixture::new()?;
    let cookie = login_as(&f.router, "a-editor").await?;
    let token = csrf(&fetch(&f.router, &cookie, "/commerce").await?.1)?;
    let fields = [
        ("csrf", token.as_str()),
        ("sku", "NOTICE-1"),
        ("name", "最後に並ぶ商品"),
        ("category", "教材"),
        ("price", "500"),
        ("quantity", "2"),
        ("return_query", "q=店舗A&page=2"),
    ];
    let response = f
        .router
        .clone()
        .oneshot(post(
            "/products",
            &cookie,
            serde_urlencoded::to_string(fields)?,
        )?)
        .await?;
    assert_eq!(response.status(), StatusCode::SEE_OTHER);
    let location = response
        .headers()
        .get(header::LOCATION)
        .ok_or("Location missing")?
        .to_str()?;
    let html = fetch(&f.router, &cookie, location).await?.1;
    assert!(html.contains("商品と在庫を登録しました"));
    assert!(location.contains("page=2"));
    Ok(())
}

/// runtimeのsmokeは通常DBを使わず、成功後に一時DBを削除する。
#[test]
fn isolated_smoke_does_not_leave_a_database() -> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    super::smoke(directory.path())?;
    assert!(directory.path().read_dir()?.next().is_none());
    Ok(())
}

/// read-only起動設定でも読取はでき、変更は503で通常DBを変えずに拒否する。
#[tokio::test]
async fn readonly_fault_is_visible_at_http_boundary() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let path = f._directory.path().join("http.sqlite");
    let app = Commerce::new(Database::new(&path, true), true);
    let router = super::router(WebState::new(
        app,
        f.auth.clone(),
        "http://127.0.0.1:18003".to_owned(),
    ));
    let cookie = login_as(&router, "a-editor").await?;
    let (status, html) = fetch(&router, &cookie, "/commerce").await?;
    assert_eq!(status, StatusCode::OK);
    let token = csrf(&html)?;
    let before = std::fs::read(&path)?;
    assert_eq!(
        submit(
            &router,
            &cookie,
            "/products/1/archive",
            &[("csrf", &token), ("version", "1")]
        )
        .await?,
        StatusCode::SERVICE_UNAVAILABLE
    );
    assert!(
        before == std::fs::read(&path)?,
        "Readonly failure changed the database"
    );
    assert_eq!(
        fetch(&router, &cookie, "/commerce").await?.0,
        StatusCode::OK
    );
    Ok(())
}

/// 新規注文だけを停止し、成功済みkeyの再送と取消しを入口でも維持する。
#[tokio::test]
async fn checkout_flag_preserves_replay_and_cancel() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let app = Commerce::new(
        Database::new(f._directory.path().join("http.sqlite"), false),
        false,
    );
    let router = super::router(WebState::new(
        app,
        f.auth.clone(),
        "http://127.0.0.1:18003".to_owned(),
    ));
    let cookie = login_as(&router, "a-editor").await?;
    let html = fetch(&router, &cookie, "/commerce").await?.1;
    assert!(html.contains("新規注文は停止中"));
    let token = csrf(&html)?;
    let mut fields = vec![
        ("csrf", token.as_str()),
        ("product_id", "1"),
        ("product_version", "1"),
        ("quantity", "1"),
        ("key", "new-stopped"),
    ];
    assert_eq!(
        submit(&router, &cookie, "/orders", &fields).await?,
        StatusCode::SERVICE_UNAVAILABLE
    );
    fields[4] = ("key", "seed-order-1");
    assert_eq!(
        submit(&router, &cookie, "/orders", &fields).await?,
        StatusCode::SEE_OTHER
    );
    assert_eq!(
        submit(
            &router,
            &cookie,
            "/orders/1/cancel",
            &[("csrf", &token), ("version", "1")]
        )
        .await?,
        StatusCode::SEE_OTHER
    );
    Ok(())
}

/// 初期化で受理する128 Unicode文字のpasswordをHTML側で短く切らない。
#[tokio::test]
async fn login_input_can_hold_the_backend_unicode_limit() -> Result<(), Box<dyn std::error::Error>>
{
    let f = Fixture::new()?;
    let response = f
        .router
        .oneshot(Request::builder().uri("/login").body(Body::empty())?)
        .await?;
    let html = response_text(response).await?;
    let field = html
        .split("name=\"password\"")
        .nth(1)
        .ok_or("Password input missing")?;
    let maximum = field
        .split("maxlength=\"")
        .nth(1)
        .and_then(|part| part.split('"').next())
        .ok_or("Password limit missing")?
        .parse::<usize>()?;
    let valid_password = "🦀".repeat(128);
    assert!(
        valid_password.encode_utf16().count() <= maximum,
        "HTML prevents a backend-valid password"
    );
    Ok(())
}

/// 期限切れと偽造sessionはHTTPの読取/変更で拒否し、DBにもKDFにも副作用を残さない。
#[tokio::test]
async fn expired_and_forged_sessions_cannot_read_or_write() -> Result<(), Box<dyn std::error::Error>>
{
    let f = Fixture::new()?;
    let cookie = login_as(&f.router, "a-editor").await?;
    let token = csrf(&fetch(&f.router, &cookie, "/commerce").await?.1)?;
    let before = std::fs::read(f._directory.path().join("http.sqlite"))?;
    let checks = f.auth.hash_checks();
    f.now.store(2800, Ordering::SeqCst);
    for (case, cookie) in [
        ("期限切れ", cookie),
        ("偽造", format!("sid={}", "0".repeat(64))),
    ] {
        assert_eq!(
            fetch(&f.router, &cookie, "/commerce").await?.0,
            StatusCode::UNAUTHORIZED,
            "{case}"
        );
        assert_eq!(
            submit(
                &f.router,
                &cookie,
                "/products/1/archive",
                &[("csrf", &token), ("version", "1")]
            )
            .await?,
            StatusCode::UNAUTHORIZED,
            "{case}"
        );
    }
    assert_eq!(f.auth.hash_checks(), checks);
    assert!(before == std::fs::read(f._directory.path().join("http.sqlite"))?);
    Ok(())
}

/// 未知/誤passwordは同じHTTP失敗で、同じ利用者の6回目は実KDF前に429にする。
#[tokio::test]
async fn failed_login_rate_limit_applies_at_http_boundary() -> Result<(), Box<dyn std::error::Error>>
{
    let f = Fixture::new()?;
    let (cookie, token) = get_session(&f.router).await?;
    let before = std::fs::read(f._directory.path().join("http.sqlite"))?;
    for username in [
        "unknown-user",
        "a-editor",
        "a-editor",
        "a-editor",
        "a-editor",
        "a-editor",
    ] {
        assert_eq!(
            submit(
                &f.router,
                &cookie,
                "/login",
                &[
                    ("csrf", &token),
                    ("username", username),
                    ("password", "wrong")
                ]
            )
            .await?,
            StatusCode::UNAUTHORIZED
        );
    }
    assert_eq!(f.auth.hash_checks(), 6);
    assert_eq!(
        submit(
            &f.router,
            &cookie,
            "/login",
            &[
                ("csrf", &token),
                ("username", "a-editor"),
                ("password", "wrong")
            ]
        )
        .await?,
        StatusCode::TOO_MANY_REQUESTS
    );
    assert_eq!(f.auth.hash_checks(), 6);
    assert!(before == std::fs::read(f._directory.path().join("http.sqlite"))?);
    Ok(())
}
