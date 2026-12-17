//! 商品/在庫の公開DTOだけを同じsnapshotで合成し、filter後にsort/pageを切る。

use crate::ProductView;
use lab_core::Error;

/// 一覧の契約。raw SQLや任意sort式は入力にしない。
#[derive(Clone)]
pub struct CatalogSearch {
    /// 商品名の部分一致。最大100文字。
    pub query: String,
    /// 分類の完全一致。最大40文字。
    pub category: String,
    /// 在庫状態はall/in_stock/sold_outから選ぶ。
    pub availability: String,
    /// 販売状態はactive/stopped/allから選ぶ。
    pub archived: String,
    /// name/category/priceとasc/descの固定集合。
    pub sort: String,
    /// ページ番号は1〜1000。
    pub page: usize,
    /// 1〜50、画面既定20。
    pub size: usize,
}

/// filter後件数と現在page。取得前の全tenant件数は返さない。
pub struct CatalogPage {
    /// 最大50件。
    pub items: Vec<ProductView>,
    /// filter後の自社件数。
    pub total: usize,
}

impl CatalogSearch {
    /// 不明な条件を黙って既定へ戻さず、利用者へ400を返す。
    pub fn validate(&self) -> Result<(), Error> {
        if self.query.chars().count() > 100
            || self.category.chars().count() > 40
            || self
                .query
                .chars()
                .chain(self.category.chars())
                .any(char::is_control)
            || !["all", "in_stock", "sold_out"].contains(&self.availability.as_str())
            || !["active", "stopped", "all"].contains(&self.archived.as_str())
            || ![
                "name_asc",
                "name_desc",
                "category_asc",
                "category_desc",
                "price_asc",
                "price_desc",
            ]
            .contains(&self.sort.as_str())
            || !(1..=1000).contains(&self.page)
            || !(1..=50).contains(&self.size)
        {
            return Err(Error::Invalid);
        }
        Ok(())
    }

    /// cap100の範囲だけを合成するので、別projection/横断JOINを増やさない。
    pub(crate) fn apply(&self, mut items: Vec<ProductView>) -> CatalogPage {
        items.retain(|item| self.matches(item));
        items.sort_by(|left, right| {
            let order = match self.sort.as_str() {
                "category_asc" | "category_desc" => {
                    left.product.category.cmp(&right.product.category)
                }
                "price_asc" | "price_desc" => left.product.price.cmp(&right.product.price),
                _ => left.product.name.cmp(&right.product.name),
            };
            let order = if self.sort.ends_with("_desc") {
                order.reverse()
            } else {
                order
            };
            order.then(left.product.id.cmp(&right.product.id))
        });
        let total = items.len();
        let items = items
            .into_iter()
            .skip((self.page - 1) * self.size)
            .take(self.size)
            .collect();
        CatalogPage { items, total }
    }

    /// 検索と状態条件はpage切出し前に適用する。
    fn matches(&self, item: &ProductView) -> bool {
        item.product.name.contains(self.query.trim())
            && (self.category.is_empty() || item.product.category == self.category)
            && match self.archived.as_str() {
                "active" => !item.product.archived,
                "stopped" => item.product.archived,
                _ => true,
            }
            && match self.availability.as_str() {
                "in_stock" => item.stock.quantity > 0,
                "sold_out" => item.stock.quantity == 0,
                _ => true,
            }
    }
}
