//! 商品公開API。actorで認可した店舗だけを自分のstoreへ渡す。
//!
//! ```compile_fail
//! use lab_catalog::store;
//! ```

use lab_core::{Error, bounded_text, token};
use lab_identity::Actor;
use rusqlite::{Connection, Transaction};

/// 商品SQLはcrate外からimportできない。
mod store;

/// 商品snapshotの公開契約。認証情報や在庫は混ぜない。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Product {
    /// tenant内のID。別店舗と重複してよい。
    pub id: i64,
    /// 販売停止後も再利用しないSKU。
    pub sku: String,
    /// 現在の商品名。注文確定済みsnapshotは変更しない。
    pub name: String,
    /// 最大40文字の分類。
    pub category: String,
    /// 最小通貨単位の整数円。
    pub price: i64,
    /// 論理削除/販売停止。履歴の参照と取消しは維持する。
    pub archived: bool,
    /// 楽観lockの期待値。
    pub version: i64,
}

/// 商品登録の入力。公開fieldでもAPI内で再検証する。
pub struct Draft {
    /// ASCII英数字/hyphenの不変SKU。
    pub sku: String,
    /// trim後1〜100文字。
    pub name: String,
    /// trim後1〜40文字。
    pub category: String,
    /// 1〜1,000,000円。
    pub price: i64,
}

/// 編集ではSKU/tenantを入力契約へ含めず、mass assignmentを避ける。
pub struct Edit<'a> {
    /// 現在のversionと一致する必要がある。
    pub version: i64,
    /// 新しい商品名。
    pub name: &'a str,
    /// 新しい分類。
    pub category: &'a str,
    /// 新しい整数円の単価。
    pub price: i64,
}

/// 同じTxを借用する公開API。SQL実行口/Connection accessorを提供しない。
pub struct Api<'a> {
    /// commitはuowだけが所有する。moduleは借用だけを保持する。
    connection: &'a Connection,
    /// HTTP入力から生成できない認証済み主体。
    actor: &'a Actor,
}

impl<'a> Api<'a> {
    /// callback内だけのTxとActorへ束縛する。外へ持ち出せない寿命を持つ。
    pub fn bind(transaction: &'a Transaction<'_>, actor: &'a Actor) -> Self {
        Self {
            connection: transaction,
            actor,
        }
    }

    /// 登録上限と入力契約を確認し、自分の商品tableだけへ書く。
    pub fn create(&self, draft: &Draft) -> Result<Product, Error> {
        self.actor.require_edit()?;
        token(&draft.sku, 20)?;
        let clean = Draft {
            sku: draft.sku.clone(),
            name: bounded_text(&draft.name, 100)?,
            category: bounded_text(&draft.category, 40)?,
            price: draft.price,
        };
        validate_price(clean.price)?;
        store::create(self.connection, self.actor.tenant()?, &clean)
    }

    /// 自店舗のIDだけを読める。別店舗の存在は404へ畳む。
    pub fn get(&self, id: i64) -> Result<Product, Error> {
        store::get(self.connection, self.actor.tenant()?, id)
    }

    /// 公開DTOを最大100件返し、在庫との合成はapplicationが行う。
    pub fn list_bounded(&self) -> Result<Vec<Product>, Error> {
        store::list(self.connection, self.actor.tenant()?)
    }

    /// SKUとtenantを変えず、期待version一致時だけ現在の商品を編集する。
    pub fn update(&self, id: i64, edit: &Edit<'_>) -> Result<Product, Error> {
        self.actor.require_edit()?;
        let clean = Edit {
            version: edit.version,
            name: &bounded_text(edit.name, 100)?,
            category: &bounded_text(edit.category, 40)?,
            price: edit.price,
        };
        validate_price(clean.price)?;
        store::update(self.connection, self.actor.tenant()?, id, &clean)
    }

    /// 販売停止でもSKU/過去注文のFKを消さない。
    pub fn archive(&self, id: i64, version: i64) -> Result<Product, Error> {
        self.actor.require_edit()?;
        let tenant = self.actor.tenant()?;
        let product = store::get(self.connection, tenant, id)?;
        if product.version != version {
            return Err(Error::Conflict);
        }
        store::archive(self.connection, tenant, id)?;
        store::get(self.connection, tenant, id)
    }
}

/// 浮動小数を契約へ入れず、整数円の範囲を明示する。
fn validate_price(price: i64) -> Result<(), Error> {
    if !(1..=1_000_000).contains(&price) {
        return Err(Error::Invalid);
    }
    Ok(())
}
