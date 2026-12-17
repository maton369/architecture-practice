//! 在庫公開API。非負/上限・versionを自分のtableで守り、商品SQLを参照しない。
//!
//! ```compile_fail
//! use lab_inventory::store;
//! ```

use lab_core::Error;
use lab_identity::Actor;
use rusqlite::{Connection, Transaction};

/// 在庫だけの固定SQL。
mod store;

/// 商品IDに対する現在庫。商品の名前/価格は持たない。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Stock {
    /// tenant内の商品ID。
    pub product_id: i64,
    /// 0〜10,000個の現在庫。
    pub quantity: i64,
    /// 補正の楽観lock値。
    pub version: i64,
}

/// 同じTxに束縛するAPI。commit/rollbackやraw SQLを公開しない。
pub struct Api<'a> {
    /// uowが所有するDBの借用。
    connection: &'a Connection,
    /// 各操作時に失効とroleを再確認する主体。
    actor: &'a Actor,
}

impl<'a> Api<'a> {
    /// TxとActorの寿命より長く在庫APIを保持できないよう束縛する。
    pub fn bind(transaction: &'a Transaction<'_>, actor: &'a Actor) -> Self {
        Self {
            connection: transaction,
            actor,
        }
    }
    /// 自社在庫だけを読む。別店舗の商品IDで照会しない。
    pub fn get(&self, id: i64) -> Result<Stock, Error> {
        store::get(self.connection, self.actor.tenant()?, id)
    }
    /// 商品公開DTOとの合成用に最大100個返す。
    pub fn list_bounded(&self) -> Result<Vec<Stock>, Error> {
        store::list(self.connection, self.actor.tenant()?)
    }
    /// 商品作成と同じTx内で初期在庫を登録する。
    pub fn initialize(&self, id: i64, quantity: i64) -> Result<(), Error> {
        self.actor.require_edit()?;
        validate(quantity)?;
        store::initialize(self.connection, self.actor.tenant()?, id, quantity)
    }
    /// 利用者の補正値には、画面で見た在庫versionの一致を要求する。
    pub fn adjust(&self, id: i64, adjustment: (i64, i64)) -> Result<Stock, Error> {
        self.actor.require_edit()?;
        validate(adjustment.1)?;
        let current = self.get(id)?;
        if current.version != adjustment.0 {
            return Err(Error::Conflict);
        }
        store::set(
            self.connection,
            self.actor.tenant()?,
            &current,
            adjustment.1,
        )
    }
    /// 注文確定用。数量は1〜99、在庫不足時はTx全体を失敗にする。
    pub fn reserve(&self, id: i64, quantity: i64) -> Result<(), Error> {
        self.change(id, quantity.checked_neg().ok_or(Error::Invalid)?, quantity)
    }
    /// 取消し用。返却が上限を超えた場合も部分更新を残さない。
    pub fn release(&self, id: i64, quantity: i64) -> Result<(), Error> {
        self.change(id, quantity, quantity)
    }
    /// 数量範囲と現在庫を同じTxで照合し、更新結果を確認する。
    fn change(&self, id: i64, delta: i64, quantity: i64) -> Result<(), Error> {
        self.actor.require_edit()?;
        if !(1..=99).contains(&quantity) {
            return Err(Error::Invalid);
        }
        let current = self.get(id)?;
        let next = current.quantity + delta;
        if !(0..=10000).contains(&next) {
            return Err(Error::Conflict);
        }
        store::set(self.connection, self.actor.tenant()?, &current, next)?;
        Ok(())
    }
}

/// 補正/初期在庫の範囲。注文数量の契約とは分ける。
fn validate(quantity: i64) -> Result<(), Error> {
    if !(0..=10000).contains(&quantity) {
        return Err(Error::Invalid);
    }
    Ok(())
}
