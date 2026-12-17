//! 商品が所有するSQL。inventory/ordersへJOINせず、tenantを全照会へ含める。

use crate::{Draft, Edit, Product};
use lab_core::Error;
use rusqlite::{Connection, OptionalExtension, Row};

/// DBの自社商品行を認証情報なしの公開DTOへ変換する。
fn product(row: &Row<'_>) -> rusqlite::Result<Product> {
    Ok(Product {
        id: row.get(0)?,
        sku: row.get(1)?,
        name: row.get(2)?,
        category: row.get(3)?,
        price: row.get(4)?,
        archived: row.get(5)?,
        version: row.get(6)?,
    })
}

/// WHEREにtenantを必須とし、他社IDと存在しないIDを区別しない。
pub(super) fn get(db: &Connection, tenant: &str, id: i64) -> Result<Product, Error> {
    db.query_row("SELECT local_id,sku,name,category,price,archived,version FROM catalog_products WHERE tenant_id=?1 AND local_id=?2", (tenant,id), product).optional().map_err(|_| Error::Unavailable)?.ok_or(Error::NotFound)
}

/// 合成に必要なbounded DTO。cap違反のDBを黙って途中まで表示しない。
pub(super) fn list(db: &Connection, tenant: &str) -> Result<Vec<Product>, Error> {
    let mut query = db.prepare("SELECT local_id,sku,name,category,price,archived,version FROM catalog_products WHERE tenant_id=?1 ORDER BY local_id LIMIT 101").map_err(|_| Error::Unavailable)?;
    let products = query
        .query_map([tenant], product)
        .map_err(|_| Error::Unavailable)?
        .collect::<rusqlite::Result<Vec<_>>>()
        .map_err(|_| Error::Unavailable)?;
    if products.len() > 100 {
        return Err(Error::Unavailable);
    }
    Ok(products)
}

/// cap/SKU確認と採番はuowのIMMEDIATE Tx内なので、別接続の登録と競合しない。
pub(super) fn create(db: &Connection, tenant: &str, draft: &Draft) -> Result<Product, Error> {
    let products = list(db, tenant)?;
    if products.len() >= 100 || products.iter().any(|product| product.sku == draft.sku) {
        return Err(Error::Conflict);
    }
    let id = products.iter().map(|product| product.id).max().unwrap_or(0) + 1;
    db.execute("INSERT INTO catalog_products (tenant_id,local_id,sku,name,category,price) VALUES (?1,?2,?3,?4,?5,?6)", (tenant,id,&draft.sku,&draft.name,&draft.category,draft.price)).map_err(|_| Error::Unavailable)?;
    get(db, tenant, id)
}

/// version照合と更新を同じTxで行い、SKU/tenantはSETへ含めない。
pub(super) fn update(
    db: &Connection,
    tenant: &str,
    id: i64,
    edit: &Edit<'_>,
) -> Result<Product, Error> {
    if get(db, tenant, id)?.version != edit.version {
        return Err(Error::Conflict);
    }
    let changed = db.execute("UPDATE catalog_products SET name=?1,category=?2,price=?3,version=version+1 WHERE tenant_id=?4 AND local_id=?5 AND version=?6", (edit.name,edit.category,edit.price,tenant,id,edit.version)).map_err(|_| Error::Unavailable)?;
    if changed != 1 {
        return Err(Error::Conflict);
    }
    get(db, tenant, id)
}

/// 原子性/存在/versionの確認は同じTxの公開APIで済ませる。
pub(super) fn archive(db: &Connection, tenant: &str, id: i64) -> Result<(), Error> {
    db.execute("UPDATE catalog_products SET archived=1,version=version+1 WHERE tenant_id=?1 AND local_id=?2", (tenant,id)).map_err(|_| Error::Unavailable)?;
    Ok(())
}
