//! ローカル認証と上限付きsession。HTTPからActorを組み立てず、所属をDBで確認する。

use lab_core::{Error, token};
use lab_db::Database;
use std::{
    net::IpAddr,
    sync::{
        Arc, Mutex, MutexGuard,
        atomic::{AtomicBool, AtomicUsize, Ordering},
    },
};

/// 所属と有効性を共有するopaqueな操作主体。
mod actor;
/// 固定paramsと標準PHC形式の実KDF。
mod password;
/// session/試行数を有限に保つメモリ状態。
mod state;
/// identityだけが所有する固定SQL。
mod store;

pub use actor::Actor;

/// monotonic秒の関数。試験の期限をsleepで進めず注入する。
pub type Clock = Arc<dyn Fn() -> u64 + Send + Sync>;

/// Cookie由来IDとform由来CSRF。身元/roleとして直接信頼しない。
pub struct Proof<'a> {
    /// 上限付きregistryに存在することを検証する。
    pub id: &'a str,
    /// sessionに結び付けて照合する。
    pub csrf: &'a str,
}

/// passwordはDebug/Serializeへ渡さず、検証後は保持しない。
pub struct Credentials {
    /// 最大40byteのASCII username。未知利用者の結果は汎用401。
    pub username: String,
    /// trim/切捨てせず検証する平文。ログ/再表示/永続化は禁止。
    pub password: String,
    /// socketのpeer IP。Forwarded等のheaderから採らない。
    pub ip: IpAddr,
}

/// browserへ返すopaqueなID/CSRF。自動Debug表示を提供しない。
pub struct Session {
    /// HttpOnly Cookieへだけ返すopaque ID。
    id: String,
    /// 自originのHTML formへ返すtoken。
    csrf: String,
}

impl Session {
    /// Cookieへ使う。ログへ出力しない。
    pub fn id(&self) -> &str {
        &self.id
    }
    /// formへ使う。URLやCookieへ混ぜない。
    pub fn csrf(&self) -> &str {
        &self.csrf
    }
}

/// 複数handlerが同じ失効/上限を共有する認証service。
#[derive(Clone)]
pub struct Auth {
    /// 全cloneで共有し、handlerごとに別registryを作らない。
    inner: Arc<Inner>,
}

/// hash処理中にregistry lockを保持しないため、資源counterを分離する。
struct Inner {
    /// 認証tableの専用接続設定。
    db: Database,
    /// 上限付きメモリ。awaitを跨がない。
    state: Mutex<state::Registry>,
    /// 絶対期限用のmonotonic秒。
    clock: Clock,
    /// 未知利用者も検証する実hash。平文は保持しない。
    dummy: String,
    /// 同時KDFを最大2個に制限する。
    hashing: AtomicUsize,
    /// 検証経路の試験用。hash/passwordの値は収集しない。
    checks: AtomicUsize,
}

/// KDFの占有数をerror経路でも必ず返すRAII guard。
struct HashPermit<'a>(&'a AtomicUsize);

impl Drop for HashPermit<'_> {
    /// 失敗/panicでも占有数を解放し、恒久的な拒否を残さない。
    fn drop(&mut self) {
        self.0.fetch_sub(1, Ordering::SeqCst);
    }
}

impl Auth {
    /// startupのblocking経路でdummyを作り、HTTP task内で同期KDFを実行しない。
    pub fn new(db: Database, clock: Clock) -> Result<Self, Error> {
        let dummy = password::hash("dummy-not-a-valid-account")?;
        Ok(Self {
            inner: Arc::new(Inner {
                db,
                state: Mutex::new(state::Registry::default()),
                clock,
                dummy,
                hashing: AtomicUsize::new(0),
                checks: AtomicUsize::new(0),
            }),
        })
    }

    /// 初回の対話初期化と専用試験で使う。HTTP routeへ公開しない。
    pub fn set_password(&self, username: &str, password: &str) -> Result<(), Error> {
        token(username, 40)?;
        let _permit = self.permit()?;
        store::save(&self.inner.db, username, &password::hash(password)?)
    }

    /// GET login用の未認証session。最大数へ達したら追加しない。
    pub fn create_session(&self) -> Result<Session, Error> {
        self.registry()?.create((self.inner.clock)(), None)
    }

    /// 再読込でsession数を増やさず、期限内のID/CSRFを再利用する。
    pub fn session(&self, id: &str) -> Result<Session, Error> {
        self.registry()?.view(id, (self.inner.clock)())
    }

    /// password検証前にCSRF/入力/試行枠を確認し、成功時だけIDとCSRFを回転する。
    pub fn login(&self, proof: Proof<'_>, credentials: Credentials) -> Result<Session, Error> {
        self.check_csrf(&proof)?;
        token(&credentials.username, 40)?;
        password::validate(&credentials.password)?;
        let now = (self.inner.clock)();
        self.registry()?
            .admit(&credentials.username, &credentials.ip.to_string(), now)?;
        let _permit = self.permit()?;
        let account = store::find(&self.inner.db, &credentials.username)?;
        let encoded = account
            .as_ref()
            .and_then(|value| value.hash.as_deref())
            .unwrap_or(&self.inner.dummy);
        self.inner.checks.fetch_add(1, Ordering::SeqCst);
        let valid = password::verify(&credentials.password, encoded)?;
        let account = account
            .filter(|value| value.hash.is_some() && valid)
            .ok_or(Error::Unauthorized)?;
        self.finish_login(proof, account, now)
    }

    /// 同じpre-sessionへの並行loginも再確認し、先行成功後のsession固定を防ぐ。
    fn finish_login(
        &self,
        proof: Proof<'_>,
        account: store::Account,
        now: u64,
    ) -> Result<Session, Error> {
        if !["editor", "viewer"].contains(&account.role.as_str()) {
            return Err(Error::Forbidden);
        }
        let grant = Arc::new(actor::Grant {
            tenant: account.tenant,
            username: account.username.clone(),
            editor: account.role == "editor",
            expires: now + 1800,
            active: AtomicBool::new(true),
        });
        let mut registry = self.registry()?;
        registry.csrf(&proof, (self.inner.clock)())?;
        registry.revoke(proof.id);
        registry.succeeded(&account.username);
        registry.create(now, Some(grant))
    }

    /// HTTP入口の変更操作に使う。moduleの認可とは独立して照合する。
    pub fn check_csrf(&self, proof: &Proof<'_>) -> Result<(), Error> {
        if proof.id.len() != 64 {
            return Err(Error::Unauthorized);
        }
        self.registry()?.csrf(proof, (self.inner.clock)())
    }

    /// 旧IDと発行済みActorを失効させ、login画面用の新しい未認証sessionへ戻す。
    pub fn logout(&self, proof: Proof<'_>) -> Result<Session, Error> {
        let now = (self.inner.clock)();
        let mut registry = self.registry()?;
        registry.csrf(&proof, now)?;
        registry.revoke(proof.id);
        registry.create(now, None)
    }

    /// session確認後も現在のmembershipをDBで照合し、HTTP入力のtenant/roleを使わない。
    pub fn actor(&self, id: &str) -> Result<Actor, Error> {
        if id.len() != 64 {
            return Err(Error::Unauthorized);
        }
        let grant = self
            .registry()?
            .get(id, (self.inner.clock)())?
            .grant
            .clone()
            .ok_or(Error::Unauthorized)?;
        let actor = Actor {
            grant,
            clock: self.inner.clock.clone(),
        };
        actor.require_read()?;
        let account =
            store::find(&self.inner.db, &actor.grant.username)?.ok_or(Error::Forbidden)?;
        if account.tenant != actor.grant.tenant || (account.role == "editor") != actor.grant.editor
        {
            return Err(Error::Forbidden);
        }
        Ok(actor)
    }

    /// 経路の試験に使う計数。秘密値や実行時間の収集ではない。
    pub fn hash_checks(&self) -> usize {
        self.inner.checks.load(Ordering::SeqCst)
    }

    /// poisonを無視して継続せず、安全な503契約に変換する。
    fn registry(&self) -> Result<MutexGuard<'_, state::Registry>, Error> {
        self.inner.state.lock().map_err(|_| Error::Unavailable)
    }

    /// KDF用の有限枠。開始済み処理はtimeoutでabortできないことを前提にする。
    fn permit(&self) -> Result<HashPermit<'_>, Error> {
        self.inner
            .hashing
            .try_update(Ordering::SeqCst, Ordering::SeqCst, |used| {
                (used < 2).then_some(used + 1)
            })
            .map_err(|_| Error::Limited)?;
        Ok(HashPermit(&self.inner.hashing))
    }
}

/// session/CSRF/冪等keyに使えるCSPRNGの32byte。用途ごとに別に発行する。
pub fn random_token() -> Result<String, Error> {
    let mut bytes = [0u8; 32];
    getrandom::fill(&mut bytes).map_err(|_| Error::Unavailable)?;
    Ok(bytes.iter().map(|value| format!("{value:02x}")).collect())
}

/// 実認証とsession/Actor失効の試験。
#[cfg(test)]
mod auth_tests;
/// 実KDFの拒否側試験。
#[cfg(test)]
mod password_tests;
