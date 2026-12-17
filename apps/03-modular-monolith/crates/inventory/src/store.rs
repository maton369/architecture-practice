//! 在庫所有SQL。全照会/条件付き更新へtenantを含める。

use crate::Stock;
use lab_core::Error;
use rusqlite::{Connection, OptionalExtension, Row};

/// 在庫行だけを公開DTOへ変換する。
fn stock(row: &Row<'_>) -> rusqlite::Result<Stock> {
    Ok(Stock {
        product_id: row.get(0)?,
        quantity: row.get(1)?,
        version: row.get(2)?,
    })
}
/// 自社の商品IDから現在庫を照会する。
pub(super) fn get(db: &Connection, tenant: &str, id: i64) -> Result<Stock, Error> {
    db.query_row("SELECT product_id,available_quantity,version FROM inventory_stock WHERE tenant_id=?1 AND product_id=?2", (tenant,id), stock).optional().map_err(|_| Error::Unavailable)?.ok_or(Error::NotFound)
}
/// 商品capと同じ上限を確認し、途中打切りを成功にしない。
pub(super) fn list(db: &Connection, tenant: &str) -> Result<Vec<Stock>, Error> {
    let mut query = db.prepare("SELECT product_id,available_quantity,version FROM inventory_stock WHERE tenant_id=?1 ORDER BY product_id LIMIT 101").map_err(|_| Error::Unavailable)?;
    let items = query
        .query_map([tenant], stock)
        .map_err(|_| Error::Unavailable)?
        .collect::<rusqlite::Result<Vec<_>>>()
        .map_err(|_| Error::Unavailable)?;
    if items.len() > 100 {
        return Err(Error::Unavailable);
    }
    Ok(items)
}
/// 商品のFKを同じTxで満たす初期在庫を保存する。
pub(super) fn initialize(
    db: &Connection,
    tenant: &str,
    id: i64,
    quantity: i64,
) -> Result<(), Error> {
    db.execute(
        "INSERT INTO inventory_stock (tenant_id,product_id,available_quantity) VALUES (?1,?2,?3)",
        (tenant, id, quantity),
    )
    .map_err(|_| Error::Unavailable)?;
    Ok(())
}
/// 範囲とversionをDB条件にも含め、更新0件を成功と扱わない。
pub(super) fn set(
    db: &Connection,
    tenant: &str,
    current: &Stock,
    next: i64,
) -> Result<Stock, Error> {
    let changed = db.execute("UPDATE inventory_stock SET available_quantity=?1,version=version+1 WHERE tenant_id=?2 AND product_id=?3 AND version=?4 AND ?1 BETWEEN 0 AND 10000", (next,tenant,current.product_id,current.version)).map_err(|_| Error::Unavailable)?;
    if changed != 1 {
        return Err(Error::Conflict);
    }
    get(db, tenant, current.product_id)
}
