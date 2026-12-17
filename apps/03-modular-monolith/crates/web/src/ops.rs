//! CLIの専用smoke。通常DB/passwordを使わず、実Auth/業務/SQLiteを短時間で確かめる。

use lab_application::{Commerce, OrderRequest};
use lab_core::Error;
use lab_db::Database;
use lab_identity::{Auth, Credentials, Proof, random_token};
use std::{path::Path, sync::Arc, time::Instant};

/// 通常volume内に専用一時directoryを作り、成功時は削除まで確認する。
pub fn smoke(parent: &Path) -> Result<(), Error> {
    let directory = tempfile::Builder::new()
        .prefix("smoke-")
        .tempdir_in(parent)
        .map_err(|_| Error::Unavailable)?;
    let db = Database::new(directory.path().join("smoke.sqlite"), false);
    db.initialize()?;
    let (auth, session) = authenticate(db.clone())?;
    let actor = auth.actor(session.id())?;
    let app = Commerce::new(db, true);
    let before = app.product(&actor, 1)?.stock.quantity;
    let request = OrderRequest {
        product_id: 1,
        product_version: 1,
        quantity: 1,
        key: random_token()?,
    };
    let order = app.place_order(&actor, &request)?;
    if app.place_order(&actor, &request)?.id != order.id
        || app.product(&actor, 1)?.stock.quantity != before - 1
    {
        return Err(Error::Unavailable);
    }
    app.cancel_order(&actor, order.id, order.version)?;
    app.cancel_order(&actor, order.id, order.version)?;
    if app.product(&actor, 1)?.stock.quantity != before {
        return Err(Error::Unavailable);
    }
    auth.logout(Proof {
        id: session.id(),
        csrf: session.csrf(),
    })?;
    if actor.require_read() != Err(Error::Unauthorized) {
        return Err(Error::Unavailable);
    }
    directory.close().map_err(|_| Error::Unavailable)?;
    println!("smoke: isolated login/order/replay/cancel/logout passed; temporary database removed");
    Ok(())
}

/// 一時DBへだけ生成passwordを設定し、実KDFを通ったsessionを作る。
fn authenticate(db: Database) -> Result<(Auth, lab_identity::Session), Error> {
    let anchor = Instant::now();
    let auth = Auth::new(db, Arc::new(move || anchor.elapsed().as_secs()))?;
    let password = random_token()?;
    auth.set_password("a-editor", &password)?;
    let pre = auth.create_session()?;
    let session = auth.login(
        Proof {
            id: pre.id(),
            csrf: pre.csrf(),
        },
        Credentials {
            username: "a-editor".to_owned(),
            password,
            ip: std::net::IpAddr::from([127, 0, 0, 1]),
        },
    )?;
    Ok((auth, session))
}
