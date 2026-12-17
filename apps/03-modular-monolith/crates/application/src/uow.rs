//! transactionを所有する唯一の業務経路。SQL実行口を渡さず、同じTxにAPIを束縛する。

use lab_core::Error;
use lab_db::Database;
use lab_identity::Actor;
use rusqlite::TransactionBehavior;

/// 読取snapshotと単一writerの開始方法を明示する。
pub(crate) enum Mode {
    /// 公開DTOの合成を同じsnapshotで読む。
    Read,
    /// 在庫/注文等の同時更新前にwriter権を得る。
    Write,
}

/// 所有moduleのAPIだけをcallbackへ渡す。Connectionは公開しない。
pub(crate) struct Scope<'a> {
    /// 商品公開API。
    pub(crate) catalog: lab_catalog::Api<'a>,
    /// 在庫公開API。
    pub(crate) inventory: lab_inventory::Api<'a>,
    /// 注文公開API。
    pub(crate) orders: lab_orders::Api<'a>,
}

/// HRTBでcallbackの戻り値TをScopeの借用寿命から独立させる。
pub(crate) fn within<T>(
    db: &Database,
    actor: &Actor,
    mode: Mode,
    operation: impl for<'scope> FnOnce(Scope<'scope>) -> Result<T, Error>,
) -> Result<T, Error> {
    actor.require_read()?;
    let mut connection = db.connect()?;
    let behavior = match mode {
        Mode::Read => TransactionBehavior::Deferred,
        Mode::Write => TransactionBehavior::Immediate,
    };
    let transaction = connection
        .transaction_with_behavior(behavior)
        .map_err(|_| Error::Unavailable)?;
    let result = operation(Scope {
        catalog: lab_catalog::Api::bind(&transaction, actor),
        inventory: lab_inventory::Api::bind(&transaction, actor),
        orders: lab_orders::Api::bind(&transaction, actor),
    })?;
    transaction.commit().map_err(|_| Error::Unavailable)?;
    Ok(result)
}
