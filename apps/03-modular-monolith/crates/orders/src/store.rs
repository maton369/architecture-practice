//! 注文所有SQL。snapshotと冪等keyを保持し、tenantを全照会へ適用する。

use crate::{Order, Page, Quote, Request, Search};
use lab_core::Error;
use rusqlite::{Connection, OptionalExtension, Row};

/// 固定SELECTの列順から公開snapshotを作る。
fn order(row: &Row<'_>) -> rusqlite::Result<Order> {
    Ok(Order {
        id: row.get(0)?,
        request: Request {
            key: row.get(1)?,
            product_id: row.get(2)?,
            product_version: row.get(3)?,
            quantity: row.get(4)?,
        },
        name: row.get(5)?,
        price: row.get(6)?,
        total: row.get(7)?,
        state: row.get(8)?,
        hidden: row.get(9)?,
        version: row.get(10)?,
        created_at: row.get(11)?,
    })
}
/// 別店舗IDの存在は返さず、自店舗詳細だけを取得する。
pub(super) fn get(db: &Connection, tenant: &str, id: i64) -> Result<Order, Error> {
    db.query_row("SELECT local_id,request_key,product_id,product_version,quantity,product_name,unit_price,total,state,hidden,version,created_at FROM orders WHERE tenant_id=?1 AND local_id=?2", (tenant,id), order).optional().map_err(|_| Error::Unavailable)?.ok_or(Error::NotFound)
}
/// 非表示履歴も成功済みkeyとして返し、再予約を防ぐ。
pub(super) fn find_key(db: &Connection, tenant: &str, key: &str) -> Result<Option<Order>, Error> {
    db.query_row("SELECT local_id,request_key,product_id,product_version,quantity,product_name,unit_price,total,state,hidden,version,created_at FROM orders WHERE tenant_id=?1 AND request_key=?2", (tenant,key), order).optional().map_err(|_| Error::Unavailable)
}
/// IMMEDIATE Tx内で採番し、snapshotとpayloadを同じ行へ保存する。
pub(super) fn create(
    db: &Connection,
    tenant: &str,
    request: &Request,
    quote: &Quote,
) -> Result<Order, Error> {
    let id: i64 = db
        .query_row(
            "SELECT coalesce(max(local_id),0)+1 FROM orders WHERE tenant_id=?1",
            [tenant],
            |row| row.get(0),
        )
        .map_err(|_| Error::Unavailable)?;
    db.execute("INSERT INTO orders (tenant_id,local_id,request_key,product_id,product_version,quantity,product_name,unit_price,total,created_at) VALUES (?1,?2,?3,?4,?5,?6,?7,?8,?9,?10)", (tenant,id,&request.key,request.product_id,request.product_version,request.quantity,&quote.name,quote.price,quote.price*request.quantity,quote.created_at)).map_err(|_| Error::Unavailable)?;
    get(db, tenant, id)
}
/// 同じTx内での公開APIの状態/version照合後に取消しへ遷移する。
pub(super) fn cancel(db: &Connection, tenant: &str, id: i64) -> Result<(), Error> {
    db.execute("UPDATE orders SET state='cancelled',version=version+1 WHERE tenant_id=?1 AND local_id=?2 AND state='ordered'", (tenant,id)).map_err(|_| Error::Unavailable)?;
    Ok(())
}
/// 物理削除せず、冪等記録とsnapshotを保持する。
pub(super) fn hide(db: &Connection, tenant: &str, id: i64) -> Result<(), Error> {
    db.execute("UPDATE orders SET hidden=1,version=version+1 WHERE tenant_id=?1 AND local_id=?2 AND state='cancelled'", (tenant,id)).map_err(|_| Error::Unavailable)?;
    Ok(())
}
/// sortを利用者文字列のSQL連結にせず、固定CASEと値bindで選択する。
pub(super) fn search(db: &Connection, tenant: &str, search: &Search) -> Result<Page, Error> {
    let total = db.query_row("SELECT count(*) FROM orders WHERE tenant_id=?1 AND instr(product_name,?2)>0 AND (?3='' OR state=?3) AND (?4 OR hidden=0)", (tenant,&search.query,&search.state,search.include_hidden), |row| row.get(0)).map_err(|_| Error::Unavailable)?;
    let mut query = db.prepare("SELECT local_id,request_key,product_id,product_version,quantity,product_name,unit_price,total,state,hidden,version,created_at FROM orders WHERE tenant_id=?1 AND instr(product_name,?2)>0 AND (?3='' OR state=?3) AND (?4 OR hidden=0) ORDER BY CASE WHEN ?5='created_desc' THEN created_at END DESC,CASE WHEN ?5='created_asc' THEN created_at END ASC,CASE WHEN ?5='amount_desc' THEN total END DESC,CASE WHEN ?5='amount_asc' THEN total END ASC,local_id ASC LIMIT ?6 OFFSET ?7").map_err(|_| Error::Unavailable)?;
    let items = query
        .query_map(
            (
                tenant,
                &search.query,
                &search.state,
                search.include_hidden,
                &search.sort,
                search.size,
                (search.page - 1) * search.size,
            ),
            order,
        )
        .map_err(|_| Error::Unavailable)?
        .collect::<rusqlite::Result<Vec<_>>>()
        .map_err(|_| Error::Unavailable)?;
    Ok(Page { items, total })
}
