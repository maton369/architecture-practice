//! 実password検証からActor失効までを、独立DBと注入clockで確認する。

use super::{Auth, Credentials, Proof};
use lab_core::Error;
use lab_db::Database;
use std::{
    net::IpAddr,
    sync::{
        Arc,
        atomic::{AtomicU64, Ordering},
    },
};

/// 普段のDB/passwordを使わず、各試験の終了時に専用fileを削除する。
struct Fixture {
    /// fileの寿命をAuth/DBより長く保持する。
    _directory: tempfile::TempDir,
    /// 実接続の認証service。
    auth: Auth,
    /// sleepなしで絶対期限を進める時計。
    now: Arc<AtomicU64>,
}

impl Fixture {
    /// seedの初期NULLを試験用passwordのhashへ置換する。
    fn new() -> Result<Self, Box<dyn std::error::Error>> {
        let directory = tempfile::tempdir()?;
        let db = Database::new(directory.path().join("commerce.sqlite"), false);
        db.initialize()?;
        let now = Arc::new(AtomicU64::new(1000));
        let clock = now.clone();
        let auth = Auth::new(db, Arc::new(move || clock.load(Ordering::SeqCst)))?;
        auth.set_password("a-editor", "synthetic-password")?;
        auth.set_password("a-viewer", "synthetic-password")?;
        Ok(Self {
            _directory: directory,
            auth,
            now,
        })
    }
}

/// IPはsocket由来の値を模し、passwordはログへ表示できるDebugを持たせない。
fn credentials(username: &str, password: &str) -> Result<Credentials, std::net::AddrParseError> {
    Ok(Credentials {
        username: username.to_owned(),
        password: password.to_owned(),
        ip: "127.0.0.1".parse::<IpAddr>()?,
    })
}

/// login成功でID/CSRFを回転し、logout後は取得済みActorも無効になる。
#[test]
fn rotates_and_revokes_session_and_actor() -> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::new()?;
    let pre = fixture.auth.create_session()?;
    let proof = Proof {
        id: pre.id(),
        csrf: pre.csrf(),
    };
    let logged = fixture
        .auth
        .login(proof, credentials("a-editor", "synthetic-password")?)?;
    assert_ne!(pre.id(), logged.id());
    assert_ne!(pre.csrf(), logged.csrf());
    assert!(fixture.auth.actor(pre.id()).is_err());
    let actor = fixture.auth.actor(logged.id())?;
    assert_eq!(actor.tenant()?, "A");
    assert_eq!(actor.require_edit(), Ok(()));
    fixture.auth.logout(Proof {
        id: logged.id(),
        csrf: logged.csrf(),
    })?;
    assert_eq!(actor.require_edit(), Err(Error::Unauthorized));
    assert!(fixture.auth.actor(logged.id()).is_err());
    Ok(())
}

/// 未知利用者も同じKDF経路/401契約にし、CSRF拒否ならhashを行わない。
#[test]
fn generic_failures_and_csrf_precede_hash() -> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::new()?;
    let pre = fixture.auth.create_session()?;
    for username in ["a-editor", "unknown-user"] {
        assert!(matches!(
            fixture.auth.login(
                Proof {
                    id: pre.id(),
                    csrf: pre.csrf()
                },
                credentials(username, "wrong")?
            ),
            Err(Error::Unauthorized)
        ));
    }
    assert_eq!(fixture.auth.hash_checks(), 2);
    assert!(matches!(
        fixture.auth.login(
            Proof {
                id: pre.id(),
                csrf: "forged"
            },
            credentials("a-editor", "synthetic-password")?
        ),
        Err(Error::Forbidden)
    ));
    assert_eq!(fixture.auth.hash_checks(), 2);
    Ok(())
}

/// viewerは編集不可で、期限後は既存Actorも認証済みsessionも利用できない。
#[test]
fn expires_and_preserves_role() -> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::new()?;
    let pre = fixture.auth.create_session()?;
    let logged = fixture.auth.login(
        Proof {
            id: pre.id(),
            csrf: pre.csrf(),
        },
        credentials("a-viewer", "synthetic-password")?,
    )?;
    let actor = fixture.auth.actor(logged.id())?;
    assert_eq!(actor.require_edit(), Err(Error::Forbidden));
    fixture.now.store(2801, Ordering::SeqCst);
    assert_eq!(actor.tenant(), Err(Error::Unauthorized));
    assert!(fixture.auth.actor(logged.id()).is_err());
    Ok(())
}

/// 失敗試行/clock/容量を有限にし、上限到達後のKDFを抑止する。
#[test]
fn limits_failed_logins_and_session_memory() -> Result<(), Box<dyn std::error::Error>> {
    let fixture = Fixture::new()?;
    let pre = fixture.auth.create_session()?;
    for _ in 0..5 {
        assert!(matches!(
            fixture.auth.login(
                Proof {
                    id: pre.id(),
                    csrf: pre.csrf()
                },
                credentials("a-editor", "wrong")?
            ),
            Err(Error::Unauthorized)
        ));
    }
    assert!(matches!(
        fixture.auth.login(
            Proof {
                id: pre.id(),
                csrf: pre.csrf()
            },
            credentials("a-editor", "wrong")?
        ),
        Err(Error::Limited)
    ));
    assert_eq!(fixture.auth.hash_checks(), 5);
    fixture.now.store(1061, Ordering::SeqCst);
    assert!(matches!(
        fixture.auth.login(
            Proof {
                id: pre.id(),
                csrf: pre.csrf()
            },
            credentials("a-editor", "wrong")?
        ),
        Err(Error::Unauthorized)
    ));
    for _ in 1..128 {
        fixture.auth.create_session()?;
    }
    assert!(matches!(fixture.auth.create_session(), Err(Error::Limited)));
    Ok(())
}
