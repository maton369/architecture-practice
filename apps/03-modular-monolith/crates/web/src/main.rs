//! 起動・運用CLIの組立て。HTTP handlerへSQL接続や平文passwordを渡さない。

use lab_application::Commerce;
use lab_core::Error;
use lab_db::Database;
use lab_identity::Auth;
use lab_web::{WebState, router};
use std::{
    env,
    io::{Read, Write},
    net::{SocketAddr, TcpStream},
    path::PathBuf,
    process::ExitCode,
    sync::Arc,
    time::{Duration, Instant},
};

/// 環境設定は起動時だけ読み、requestから書換えできない。
struct Settings {
    /// 03専用のSQLite path。
    path: PathBuf,
    /// container内のbind。host公開はComposeの127.0.0.1へ限定する。
    bind: SocketAddr,
    /// 完全一致を要求するlocal origin。
    origin: String,
    /// 新規注文の起動時flag。
    checkout: bool,
    /// DB書込故障の演習設定。
    readonly: bool,
}

/// 不正なboolを既定値へ丸めず、起動を失敗にする。
fn flag(key: &str, fallback: bool) -> Result<bool, Error> {
    match env::var(key) {
        Ok(value) => value.parse().map_err(|_| Error::Invalid),
        Err(env::VarError::NotPresent) => Ok(fallback),
        Err(_) => Err(Error::Invalid),
    }
}

/// local origin/portを検査し、ログへ環境値を出さない。
fn settings() -> Result<Settings, Error> {
    let origin = env::var("PUBLIC_ORIGIN").unwrap_or_else(|_| "http://127.0.0.1:18003".to_owned());
    let port = origin
        .strip_prefix("http://127.0.0.1:")
        .ok_or(Error::Invalid)?
        .parse::<u16>()
        .map_err(|_| Error::Invalid)?;
    if port == 0 {
        return Err(Error::Invalid);
    }
    Ok(Settings {
        path: PathBuf::from(env::var("DATA_DIR").unwrap_or_else(|_| "/data".to_owned()))
            .join("commerce.sqlite"),
        bind: env::var("HTTP_BIND")
            .unwrap_or_else(|_| "0.0.0.0:8080".to_owned())
            .parse()
            .map_err(|_| Error::Invalid)?,
        origin,
        checkout: flag("CHECKOUT_ENABLED", true)?,
        readonly: flag("COMMERCE_READONLY", false)?,
    })
}

/// healthは固定localhostだけへ接続し、認証Cookie/response内容を表示しない。
fn health(bind: SocketAddr) -> Result<(), Error> {
    let address = SocketAddr::from(([127, 0, 0, 1], bind.port()));
    let mut stream = TcpStream::connect_timeout(&address, Duration::from_secs(2))
        .map_err(|_| Error::Unavailable)?;
    stream
        .set_read_timeout(Some(Duration::from_secs(2)))
        .map_err(|_| Error::Unavailable)?;
    stream
        .set_write_timeout(Some(Duration::from_secs(2)))
        .map_err(|_| Error::Unavailable)?;
    stream
        .write_all(b"GET /health HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
        .map_err(|_| Error::Unavailable)?;
    let mut bytes = Vec::new();
    stream
        .take(1025)
        .read_to_end(&mut bytes)
        .map_err(|_| Error::Unavailable)?;
    let text = std::str::from_utf8(&bytes).map_err(|_| Error::Unavailable)?;
    if bytes.len() > 1024
        || !text.starts_with("HTTP/1.1 200")
        || !text.ends_with("{\"status\":\"ok\"}")
    {
        return Err(Error::Unavailable);
    }
    Ok(())
}

/// 初回passwordはTTYの非表示入力からだけ受け、引数/env/固定credentialを使わない。
fn initialize_auth(db: Database) -> Result<(), Error> {
    db.initialize()?;
    let anchor = Instant::now();
    let auth = Auth::new(db, Arc::new(move || anchor.elapsed().as_secs()))?;
    for username in ["a-editor", "a-viewer", "b-editor", "b-viewer"] {
        let password = rpassword::prompt_password(format!("{username} password: "))
            .map_err(|_| Error::Unavailable)?;
        auth.set_password(username, &password)?;
    }
    Ok(())
}

/// ComposeのSIGTERMと対話Ctrl-Cの双方で有限のHTTP処理を待って停止する。
async fn shutdown() {
    match tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate()) {
        Ok(mut signal) => {
            tokio::select! {_=signal.recv()=>{},_=tokio::signal::ctrl_c()=>{}}
        }
        Err(_) => {
            eprintln!("shutdown signal unavailable");
        }
    }
}

/// 同期のDB/KDF初期化もblocking側へ閉じ、listenerを開く前に完了させる。
async fn serve(settings: Settings) -> Result<(), Error> {
    let db = Database::new(&settings.path, settings.readonly);
    let auth = tokio::task::spawn_blocking({
        let db = db.clone();
        move || {
            db.initialize()?;
            let anchor = Instant::now();
            Auth::new(db, Arc::new(move || anchor.elapsed().as_secs()))
        }
    })
    .await
    .map_err(|_| Error::Unavailable)??;
    let state = WebState::new(Commerce::new(db, settings.checkout), auth, settings.origin);
    let listener = tokio::net::TcpListener::bind(settings.bind)
        .await
        .map_err(|_| Error::Unavailable)?;
    axum::serve(
        listener,
        router(state).into_make_service_with_connect_info::<SocketAddr>(),
    )
    .with_graceful_shutdown(shutdown())
    .await
    .map_err(|_| Error::Unavailable)
}

/// mode以外の引数を受けず、unknown値やpassword引数をログへ出さない。
async fn run() -> Result<(), Error> {
    let args = env::args().skip(1).collect::<Vec<_>>();
    let mode = match args.as_slice() {
        [] => "serve",
        [flag, mode] if flag == "-mode" => mode,
        _ => return Err(Error::Invalid),
    };
    let settings = settings()?;
    match mode {
        "health" => health(settings.bind),
        "init-auth" => tokio::task::spawn_blocking(move || {
            initialize_auth(Database::new(settings.path, false))
        })
        .await
        .map_err(|_| Error::Unavailable)?,
        "smoke" => tokio::task::spawn_blocking(move || {
            lab_web::smoke(settings.path.parent().ok_or(Error::Invalid)?)
        })
        .await
        .map_err(|_| Error::Unavailable)?,
        "inspect" | "backup" | "restore" => {
            let mode = mode.to_owned();
            tokio::task::spawn_blocking(move || {
                let db = Database::new(settings.path, false);
                match mode.as_str() {
                    "backup" => db.backup(),
                    "restore" => db.restore(),
                    _ => {
                        println!("{}", db.inspect()?);
                        Ok(())
                    }
                }
            })
            .await
            .map_err(|_| Error::Unavailable)?
        }
        "serve" => serve(settings).await,
        _ => Err(Error::Invalid),
    }
}

/// 失敗は安全な固定文面と非zeroで報告し、秘密やSQLの詳細を残さない。
#[tokio::main(flavor = "multi_thread", worker_threads = 2)]
async fn main() -> ExitCode {
    match run().await {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("commerce: {error}");
            ExitCode::FAILURE
        }
    }
}
