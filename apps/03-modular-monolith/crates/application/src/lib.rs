//! commerceのユースケース調整。公開module APIだけを同じTxで呼び、SQLを書かない。

use lab_catalog::{Draft, Edit, Product};
use lab_core::Error;
use lab_db::Database;
use lab_identity::Actor;
use lab_inventory::Stock;
use lab_orders::{Order, Quote, Request, Search};
use std::{
    collections::HashMap,
    time::{SystemTime, UNIX_EPOCH},
};
use uow::Mode;

/// 商品/在庫のbounded公開DTO合成。
mod catalog_search;
pub use lab_catalog::Draft as ProductDraft;
pub use lab_orders::{Order as OrderRecord, Request as OrderRequest, Search as OrderSearch};

/// transaction所有者とScopeはwebからアクセスできない。
mod uow;
pub use catalog_search::{CatalogPage, CatalogSearch};

/// 画面用の読取合成。所有moduleのentityを共有巨大型へ移さない。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ProductView {
    /// 商品公開DTO。
    pub product: Product,
    /// 在庫公開DTO。
    pub stock: Stock,
}

/// 同一binaryに配置する業務service。HTTP handlerはこの入口を使う。
#[derive(Clone)]
pub struct Commerce {
    /// 接続設定はuowにだけ渡す。
    db: Database,
    /// 新規注文だけを停止する起動時flag。
    checkout_enabled: bool,
}

impl Commerce {
    /// flagは認可の代替にしない。scope/Txは操作ごとに作る。
    pub fn new(db: Database, checkout_enabled: bool) -> Self {
        Self {
            db,
            checkout_enabled,
        }
    }
    /// 起動時flagの表示用。認可の判定には使わない。
    pub fn checkout_enabled(&self) -> bool {
        self.checkout_enabled
    }

    /// 商品と初期在庫を同時に確定し、どちらかの失敗で両方を戻す。
    pub fn create_product(
        &self,
        actor: &Actor,
        draft: &Draft,
        quantity: i64,
    ) -> Result<Product, Error> {
        actor.require_edit()?;
        uow::within(&self.db, actor, Mode::Write, |scope| {
            let product = scope.catalog.create(draft)?;
            scope.inventory.initialize(product.id, quantity)?;
            Ok(product)
        })
    }
    /// 商品と在庫を同じsnapshotから読む。
    pub fn product(&self, actor: &Actor, id: i64) -> Result<ProductView, Error> {
        uow::within(&self.db, actor, Mode::Read, |scope| {
            Ok(ProductView {
                product: scope.catalog.get(id)?,
                stock: scope.inventory.get(id)?,
            })
        })
    }
    /// 画面の期待versionと編集可能な項目だけをmoduleへ渡す。
    pub fn update_product(
        &self,
        actor: &Actor,
        id: i64,
        change: (i64, &str, &str, i64),
    ) -> Result<Product, Error> {
        actor.require_edit()?;
        uow::within(&self.db, actor, Mode::Write, |scope| {
            scope.catalog.update(
                id,
                &Edit {
                    version: change.0,
                    name: change.1,
                    category: change.2,
                    price: change.3,
                },
            )
        })
    }
    /// 販売停止。過去注文とSKUを削除しない。
    pub fn archive_product(&self, actor: &Actor, id: i64, version: i64) -> Result<Product, Error> {
        actor.require_edit()?;
        uow::within(&self.db, actor, Mode::Write, |scope| {
            scope.catalog.archive(id, version)
        })
    }
    /// 在庫補正も注文と同じwriter境界を通す。
    pub fn adjust_stock(
        &self,
        actor: &Actor,
        id: i64,
        adjustment: (i64, i64),
    ) -> Result<Stock, Error> {
        actor.require_edit()?;
        uow::within(&self.db, actor, Mode::Write, |scope| {
            scope.inventory.adjust(id, adjustment)
        })
    }
    /// cap100の公開DTOを結合し、filter/sort後に最大50件返す。
    pub fn catalog(&self, actor: &Actor, search: &CatalogSearch) -> Result<CatalogPage, Error> {
        search.validate()?;
        uow::within(&self.db, actor, Mode::Read, |scope| {
            let stock: HashMap<_, _> = scope
                .inventory
                .list_bounded()?
                .into_iter()
                .map(|item| (item.product_id, item))
                .collect();
            let items = scope
                .catalog
                .list_bounded()?
                .into_iter()
                .map(|product| {
                    let inventory = stock.get(&product.id).ok_or(Error::Unavailable)?.clone();
                    Ok(ProductView {
                        product,
                        stock: inventory,
                    })
                })
                .collect::<Result<Vec<_>, Error>>()?;
            Ok(search.apply(items))
        })
    }
    /// 冪等再送を先に照会し、新規だけflag/商品version/在庫を検査する。
    pub fn place_order(&self, actor: &Actor, request: &Request) -> Result<Order, Error> {
        self.place_with_hook(actor, request, || Ok(()))
    }
    /// 故障注入はprivateなfn引数だけ。HTTP query/headerから選べない。
    fn place_with_hook(
        &self,
        actor: &Actor,
        request: &Request,
        after_reserve: fn() -> Result<(), Error>,
    ) -> Result<Order, Error> {
        actor.require_edit()?;
        request.validate()?;
        uow::within(&self.db, actor, Mode::Write, |scope| {
            if let Some(existing) = scope.orders.find_key(&request.key)? {
                return if existing.request == *request {
                    Ok(existing)
                } else {
                    Err(Error::Conflict)
                };
            }
            if !self.checkout_enabled {
                return Err(Error::Unavailable);
            }
            let product = scope.catalog.get(request.product_id)?;
            if product.archived || product.version != request.product_version {
                return Err(Error::Conflict);
            }
            scope.inventory.reserve(product.id, request.quantity)?;
            after_reserve()?;
            let seconds = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map_err(|_| Error::Unavailable)?
                .as_secs();
            let created_at = i64::try_from(seconds).map_err(|_| Error::Unavailable)?;
            scope.orders.create(
                request,
                &Quote {
                    name: product.name,
                    price: product.price,
                    created_at,
                },
            )
        })
    }
    /// 取消し済み再送なら在庫を増やさず、初回だけ在庫と注文を同時更新する。
    pub fn cancel_order(&self, actor: &Actor, id: i64, version: i64) -> Result<Order, Error> {
        actor.require_edit()?;
        uow::within(&self.db, actor, Mode::Write, |scope| {
            let order = scope.orders.get(id)?;
            if order.state == "cancelled" {
                return Ok(order);
            }
            if order.version != version {
                return Err(Error::Conflict);
            }
            scope
                .inventory
                .release(order.request.product_id, order.request.quantity)?;
            scope.orders.cancel(id, version)
        })
    }
    /// 取消済み履歴だけを非表示にする。keyを再利用させない。
    pub fn hide_order(&self, actor: &Actor, id: i64, version: i64) -> Result<Order, Error> {
        actor.require_edit()?;
        uow::within(&self.db, actor, Mode::Write, |scope| {
            scope.orders.hide(id, version)
        })
    }
    /// 別店舗IDはmoduleで404。hiddenは自社詳細から確認できる。
    pub fn order(&self, actor: &Actor, id: i64) -> Result<Order, Error> {
        uow::within(&self.db, actor, Mode::Read, |scope| scope.orders.get(id))
    }
    /// 自社注文snapshotだけで検索/状態filter/sort/pageを行う。
    pub fn orders(&self, actor: &Actor, search: &Search) -> Result<lab_orders::Page, Error> {
        uow::within(&self.db, actor, Mode::Read, |scope| {
            scope.orders.search(search)
        })
    }
}

/// 実DBを使うmodule横断の契約試験。
#[cfg(test)]
mod tests;
