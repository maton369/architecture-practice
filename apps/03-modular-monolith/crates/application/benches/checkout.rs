//! 実DBの注文/取消しを有限回計測する。方式間の性能比較や本番性能の証拠にはしない。

use lab_application::{Commerce, OrderRequest};
use lab_db::Database;
use lab_identity::{Auth, Credentials, Proof};
use std::{hint::black_box, sync::Arc, time::Instant};

/// KDF/setupを計測外へ置き、業務Txの一組を100回実行する。
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let db = Database::new(directory.path().join("bench.sqlite"), false);
    db.initialize()?;
    let auth = Auth::new(db.clone(), Arc::new(|| 1000))?;
    auth.set_password("a-editor", "benchmark-only-password")?;
    let pre = auth.create_session()?;
    let session = auth.login(
        Proof {
            id: pre.id(),
            csrf: pre.csrf(),
        },
        Credentials {
            username: "a-editor".to_owned(),
            password: "benchmark-only-password".to_owned(),
            ip: "127.0.0.1".parse()?,
        },
    )?;
    let actor = auth.actor(session.id())?;
    let app = Commerce::new(db, true);
    let start = Instant::now();
    for index in 0..100 {
        let order = app.place_order(
            &actor,
            &OrderRequest {
                product_id: 1,
                product_version: 1,
                quantity: 1,
                key: format!("benchmark-{index}"),
            },
        )?;
        black_box(app.cancel_order(&actor, order.id, order.version)?);
    }
    println!(
        "checkout_cancel iterations=100 total_ms={} mean_us={}",
        start.elapsed().as_millis(),
        start.elapsed().as_micros() / 100
    );
    Ok(())
}
