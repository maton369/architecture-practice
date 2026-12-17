//! 公開module APIだけを同じTxへ束縛し、実DBの業務整合性を試験する。

use super::Commerce;
use lab_catalog::Draft;
use lab_core::Error;
use lab_db::Database;
use lab_identity::{Actor, Auth, Credentials, Proof};
use std::sync::Arc;

/// 各testのDB/password/Actorを隔離し、普段のvolumeを読まない。
struct Fixture {
    /// DBのfile寿命を保持する。
    _directory: tempfile::TempDir,
    /// 同じDBを使う業務service。
    app: Commerce,
    /// 実KDF/所属確認を経たAのeditor。
    actor: Actor,
    /// 別role/tenantのActorを発行する認証service。
    auth: Auth,
}

impl Fixture {
    /// 最初のActorもテスト専用passwordの実検証で作る。
    fn new() -> Result<Self, Box<dyn std::error::Error>> {
        let directory = tempfile::tempdir()?;
        let db = Database::new(directory.path().join("test.sqlite"), false);
        db.initialize()?;
        let auth = Auth::new(db.clone(), Arc::new(|| 1000))?;
        let actor = login(&auth, "a-editor")?;
        Ok(Self {
            _directory: directory,
            app: Commerce::new(db, true),
            actor,
            auth,
        })
    }
}

/// 認証のshortcutを作らず、試験にだけ既知の合成passwordを渡す。
fn login(auth: &Auth, user: &str) -> Result<Actor, Box<dyn std::error::Error>> {
    auth.set_password(user, "test-only-password")?;
    let pre = auth.create_session()?;
    let session = auth.login(
        Proof {
            id: pre.id(),
            csrf: pre.csrf(),
        },
        Credentials {
            username: user.to_owned(),
            password: "test-only-password".to_owned(),
            ip: "127.0.0.1".parse()?,
        },
    )?;
    Ok(auth.actor(session.id())?)
}

/// 登録/参照/編集/販売停止と在庫のversion競合を確認する。
#[test]
fn product_crud_and_stock_versions() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let draft = Draft {
        sku: "NEW-1".to_owned(),
        name: "新商品".to_owned(),
        category: "教材".to_owned(),
        price: 500,
    };
    let product = f.app.create_product(&f.actor, &draft, 3)?;
    let read = f.app.product(&f.actor, product.id)?;
    assert_eq!(read.product.name, "新商品");
    assert_eq!(read.stock.quantity, 3);
    f.app
        .adjust_stock(&f.actor, product.id, (read.stock.version, 2))?;
    assert_eq!(
        f.app
            .adjust_stock(&f.actor, product.id, (read.stock.version, 9)),
        Err(Error::Conflict)
    );
    let changed =
        f.app
            .update_product(&f.actor, product.id, (product.version, "改名", "教材", 700))?;
    assert_eq!(changed.price, 700);
    assert_eq!(
        f.app
            .update_product(&f.actor, product.id, (product.version, "古い", "教材", 900)),
        Err(Error::Conflict)
    );
    f.app
        .archive_product(&f.actor, product.id, changed.version)?;
    assert!(f.app.product(&f.actor, product.id)?.product.archived);
    assert_eq!(
        f.app.create_product(&f.actor, &draft, 1),
        Err(Error::Conflict)
    );
    Ok(())
}

/// 他社IDとviewer更新を拒否し、不正入力は商品/在庫の片方も残さない。
#[test]
fn refuses_cross_tenant_role_and_invalid_creation() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    assert_eq!(f.app.product(&f.actor, 999), Err(Error::NotFound));
    let viewer = login(&f.auth, "a-viewer")?;
    let draft = Draft {
        sku: "TEST-1".to_owned(),
        name: "試験".to_owned(),
        category: "教材".to_owned(),
        price: 100,
    };
    assert_eq!(
        f.app.create_product(&viewer, &draft, 1),
        Err(Error::Forbidden)
    );
    assert_eq!(
        f.app.create_product(&f.actor, &draft, -1),
        Err(Error::Invalid)
    );
    let valid = f.app.create_product(&f.actor, &draft, 1)?;
    assert_eq!(f.app.product(&f.actor, valid.id)?.stock.quantity, 1);
    Ok(())
}

/// 注文snapshot・同key再送・異payload・取消し再送・履歴非表示を同じDBで確認する。
#[test]
fn order_lifecycle_and_idempotency() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let item = f.app.product(&f.actor, 1)?;
    let request = lab_orders::Request {
        product_id: 1,
        product_version: item.product.version,
        quantity: 2,
        key: "new-order-1".to_owned(),
    };
    let order = f.app.place_order(&f.actor, &request)?;
    assert_eq!(f.app.place_order(&f.actor, &request)?, order);
    assert_eq!(
        f.app.product(&f.actor, 1)?.stock.quantity,
        item.stock.quantity - 2
    );
    let changed = lab_orders::Request {
        quantity: 3,
        ..request.clone()
    };
    assert_eq!(f.app.place_order(&f.actor, &changed), Err(Error::Conflict));
    assert_eq!(
        f.app.hide_order(&f.actor, order.id, order.version),
        Err(Error::Conflict)
    );
    let cancelled = f.app.cancel_order(&f.actor, order.id, order.version)?;
    assert_eq!(
        f.app.cancel_order(&f.actor, order.id, order.version)?,
        cancelled
    );
    assert_eq!(
        f.app.product(&f.actor, 1)?.stock.quantity,
        item.stock.quantity
    );
    assert!(
        f.app
            .hide_order(&f.actor, order.id, cancelled.version)?
            .hidden
    );
    assert_eq!(f.app.place_order(&f.actor, &request)?.id, order.id);
    assert_eq!(f.app.order(&f.actor, 999), Err(Error::NotFound));
    Ok(())
}

/// reserve後の故障は実Txをrollbackし、同じkeyで成功をやり直せる。
#[test]
fn failure_rolls_back_stock_and_key() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let before = f.app.product(&f.actor, 1)?;
    let request = lab_orders::Request {
        product_id: 1,
        product_version: before.product.version,
        quantity: 1,
        key: "fault-order-1".to_owned(),
    };
    assert_eq!(
        f.app
            .place_with_hook(&f.actor, &request, || Err(Error::Unavailable)),
        Err(Error::Unavailable)
    );
    assert_eq!(f.app.product(&f.actor, 1)?, before);
    f.app.place_order(&f.actor, &request)?;
    let stopped = Commerce::new(f.app.db.clone(), false);
    assert_eq!(
        stopped.place_order(&f.actor, &request)?.id,
        f.app.place_order(&f.actor, &request)?.id
    );
    let fresh = lab_orders::Request {
        key: "stopped-new".to_owned(),
        ..request
    };
    assert_eq!(
        stopped.place_order(&f.actor, &fresh),
        Err(Error::Unavailable)
    );
    Ok(())
}

/// 実DBへ独立した2接続から同時注文し、残在庫1を二重に消費できない。
#[test]
fn concurrent_connections_do_not_oversell() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    f.app.adjust_stock(&f.actor, 1, (1, 1))?;
    let barrier = Arc::new(std::sync::Barrier::new(3));
    let mut handles = Vec::new();
    for key in ["parallel-1", "parallel-2"] {
        let app = f.app.clone();
        let actor = f.actor.clone();
        let barrier = barrier.clone();
        handles.push(std::thread::spawn(move || {
            barrier.wait();
            app.place_order(
                &actor,
                &lab_orders::Request {
                    product_id: 1,
                    product_version: 1,
                    quantity: 1,
                    key: key.to_owned(),
                },
            )
        }));
    }
    barrier.wait();
    let results = handles
        .into_iter()
        .map(|thread| thread.join().map_err(|_| "Worker panicked"))
        .collect::<Result<Vec<_>, _>>()?;
    assert_eq!(results.iter().filter(|result| result.is_ok()).count(), 1);
    assert_eq!(f.app.product(&f.actor, 1)?.stock.quantity, 0);
    Ok(())
}

/// 在庫返却が上限を超える場合は注文状態までrollbackし、履歴を変えない。
#[test]
fn cancellation_overflow_rolls_back_order() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let request = lab_orders::Request {
        product_id: 1,
        product_version: 1,
        quantity: 1,
        key: "overflow-order".to_owned(),
    };
    let order = f.app.place_order(&f.actor, &request)?;
    let stock = f.app.product(&f.actor, 1)?.stock;
    f.app.adjust_stock(&f.actor, 1, (stock.version, 10000))?;
    assert_eq!(
        f.app.cancel_order(&f.actor, order.id, order.version),
        Err(Error::Conflict)
    );
    assert_eq!(f.app.order(&f.actor, order.id)?, order);
    assert_eq!(f.app.product(&f.actor, 1)?.stock.quantity, 10000);
    Ok(())
}

/// 商品変更/停止後も確定snapshotを保ち、同じkeyはtenantごとに独立する。
#[test]
fn snapshots_and_keys_stay_with_their_tenant() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    let request = lab_orders::Request {
        product_id: 1,
        product_version: 1,
        quantity: 2,
        key: "shared-key".to_owned(),
    };
    let order = f.app.place_order(&f.actor, &request)?;
    let updated = f
        .app
        .update_product(&f.actor, 1, (1, "新しい名前", "分類", 999))?;
    f.app.archive_product(&f.actor, 1, updated.version)?;
    assert_eq!(f.app.place_order(&f.actor, &request)?, order);
    let other = login(&f.auth, "b-editor")?;
    let other_order = f.app.place_order(&other, &request)?;
    assert_ne!(order.name, other_order.name);
    assert_eq!(f.app.order(&other, order.id), Err(Error::NotFound));
    Ok(())
}

/// capは販売停止を含めて数え、filter/sort後のpageを正しく切る。
#[test]
fn product_cap_and_filtered_pages_are_bounded() -> Result<(), Box<dyn std::error::Error>> {
    let f = Fixture::new()?;
    for index in 0..74 {
        f.app.create_product(
            &f.actor,
            &Draft {
                sku: format!("CAP-{index}"),
                name: "cap".to_owned(),
                category: "cap".to_owned(),
                price: 1,
            },
            0,
        )?;
    }
    assert_eq!(
        f.app.create_product(
            &f.actor,
            &Draft {
                sku: "OVER-CAP".to_owned(),
                name: "over".to_owned(),
                category: "cap".to_owned(),
                price: 1
            },
            0
        ),
        Err(Error::Conflict)
    );
    let search = super::CatalogSearch {
        query: "cap".to_owned(),
        category: "cap".to_owned(),
        availability: "sold_out".to_owned(),
        archived: "active".to_owned(),
        sort: "name_asc".to_owned(),
        page: 2,
        size: 20,
    };
    let page = f.app.catalog(&f.actor, &search)?;
    assert_eq!(page.total, 74);
    assert_eq!(page.items.len(), 20);
    assert_eq!(page.items[0].product.id, 47);
    Ok(())
}

/// 非表示履歴は通常countから除外しても、明示検索とkey照会には残す。
#[test]
fn hidden_order_search_uses_snapshot_and_filtered_count() -> Result<(), Box<dyn std::error::Error>>
{
    let f = Fixture::new()?;
    let request = lab_orders::Request {
        product_id: 1,
        product_version: 1,
        quantity: 1,
        key: "hidden-search".to_owned(),
    };
    let order = f.app.place_order(&f.actor, &request)?;
    let cancelled = f.app.cancel_order(&f.actor, order.id, order.version)?;
    f.app.hide_order(&f.actor, order.id, cancelled.version)?;
    let mut search = lab_orders::Search {
        query: order.name,
        state: "cancelled".to_owned(),
        include_hidden: false,
        sort: "amount_desc".to_owned(),
        page: 1,
        size: 1,
    };
    assert_eq!(f.app.orders(&f.actor, &search)?.total, 0);
    search.include_hidden = true;
    let page = f.app.orders(&f.actor, &search)?;
    assert_eq!(page.total, 1);
    assert_eq!(page.items[0].id, order.id);
    Ok(())
}
