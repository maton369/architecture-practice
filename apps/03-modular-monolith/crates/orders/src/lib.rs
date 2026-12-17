//! 注文公開API。確定snapshot・冪等payload・状態遷移を所有し、在庫SQLを読まない。
//!
//! ```compile_fail
//! use lab_orders::store;
//! ```

use lab_core::{Error, bounded_text, token};
use lab_identity::Actor;
use rusqlite::{Connection, Transaction};

/// 注文だけの固定SQL。
mod store;

/// 再送時にも比較する注文payload。現在価格は含めない。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Request {
    /// 自店舗の商品ID。
    pub product_id: i64,
    /// 画面で提示された商品version。
    pub product_version: i64,
    /// 1〜99個。
    pub quantity: i64,
    /// tenant内で一意、履歴を隠しても再利用しない。
    pub key: String,
}

impl Request {
    /// 公開APIを直接呼ばれても範囲とkeyの形式を守る。
    pub fn validate(&self) -> Result<(), Error> {
        token(&self.key, 64)?;
        if self.product_id < 1 || self.product_version < 1 || !(1..=99).contains(&self.quantity) {
            return Err(Error::Invalid);
        }
        Ok(())
    }
}

/// 商品公開DTOからapplicationが組み立てる確定snapshot。clientの価格を使わない。
pub struct Quote {
    /// 注文時の商品名。
    pub name: String,
    /// 注文時の整数円単価。
    pub price: i64,
    /// serverのUTC epoch秒。
    pub created_at: i64,
}

/// 注文履歴の公開契約。商品編集後もsnapshotは変化しない。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Order {
    /// tenant内の注文ID。
    pub id: i64,
    /// 保存済み冪等payload。
    pub request: Request,
    /// 注文時の商品名。
    pub name: String,
    /// 注文時の整数円単価。
    pub price: i64,
    /// 単価×数量。後から価格を再計算しない。
    pub total: i64,
    /// ordered/cancelledのDB制約で守る状態。
    pub state: String,
    /// 取消済み履歴の一覧非表示。物理削除ではない。
    pub hidden: bool,
    /// 状態操作の期待version。
    pub version: i64,
    /// UTC epoch秒。
    pub created_at: i64,
}

/// 注文検索は自分のsnapshotだけに対して行う。
#[derive(Clone)]
pub struct Search {
    /// 商品snapshot名の部分一致。最大100文字。
    pub query: String,
    /// 空、ordered、cancelledの固定集合。
    pub state: String,
    /// 取消済みの非表示履歴も含む場合だけtrue。
    pub include_hidden: bool,
    /// 並び順はcreated_desc/created_asc/amount_desc/amount_ascから選ぶ。
    pub sort: String,
    /// ページ番号は1〜1000。
    pub page: i64,
    /// 1〜50、画面既定20。
    pub size: i64,
}

impl Search {
    /// 不正なfilterを空検索へ変えず、HTTPと同じ400契約にする。
    pub fn validate(&self) -> Result<(), Error> {
        if self.query.chars().count() > 100
            || self.query.chars().any(char::is_control)
            || !["", "ordered", "cancelled"].contains(&self.state.as_str())
            || !["created_desc", "created_asc", "amount_desc", "amount_asc"]
                .contains(&self.sort.as_str())
            || !(1..=1000).contains(&self.page)
            || !(1..=50).contains(&self.size)
        {
            return Err(Error::Invalid);
        }
        Ok(())
    }
}

/// ページ本体とfilter後の件数。別tenantのcountを含めない。
pub struct Page {
    /// 最大50件の自店舗履歴。
    pub items: Vec<Order>,
    /// 同じtenant/検索条件の件数。
    pub total: i64,
}

/// uowの同じTxを借用し、自分で確定/rollbackしない。
pub struct Api<'a> {
    /// SQL実行口は外へ返さない。
    connection: &'a Connection,
    /// 各操作で確認する信頼済み主体。
    actor: &'a Actor,
}

impl<'a> Api<'a> {
    /// callbackの寿命とTxの寿命へAPIを結び付ける。
    pub fn bind(transaction: &'a Transaction<'_>, actor: &'a Actor) -> Self {
        Self {
            connection: transaction,
            actor,
        }
    }
    /// 自店舗のIDからだけ詳細を得る。
    pub fn get(&self, id: i64) -> Result<Order, Error> {
        store::get(self.connection, self.actor.tenant()?, id)
    }
    /// flagや現在価格より先に、過去の成功keyを確認する。
    pub fn find_key(&self, key: &str) -> Result<Option<Order>, Error> {
        token(key, 64)?;
        store::find_key(self.connection, self.actor.tenant()?, key)
    }
    /// snapshotと冪等payloadを一つの注文行として保存する。
    pub fn create(&self, request: &Request, quote: &Quote) -> Result<Order, Error> {
        self.actor.require_edit()?;
        request.validate()?;
        bounded_text(&quote.name, 100)?;
        if !(1..=1_000_000).contains(&quote.price) || quote.created_at < 0 {
            return Err(Error::Invalid);
        }
        store::create(self.connection, self.actor.tenant()?, request, quote)
    }
    /// 取消し再送で二重の在庫返却を誘発しない。
    pub fn cancel(&self, id: i64, version: i64) -> Result<Order, Error> {
        self.actor.require_edit()?;
        let current = self.get(id)?;
        if current.state == "cancelled" {
            return Ok(current);
        }
        if current.version != version {
            return Err(Error::Conflict);
        }
        store::cancel(self.connection, self.actor.tenant()?, id)?;
        self.get(id)
    }
    /// 注文中は非表示にできない。key/snapshotを消さずversionを更新する。
    pub fn hide(&self, id: i64, version: i64) -> Result<Order, Error> {
        self.actor.require_edit()?;
        let current = self.get(id)?;
        if current.state != "cancelled" || current.version != version {
            return Err(Error::Conflict);
        }
        store::hide(self.connection, self.actor.tenant()?, id)?;
        self.get(id)
    }
    /// sortは固定CASE、検索値はbind。現在の商品tableへJOINしない。
    pub fn search(&self, search: &Search) -> Result<Page, Error> {
        search.validate()?;
        store::search(self.connection, self.actor.tenant()?, search)
    }
}
