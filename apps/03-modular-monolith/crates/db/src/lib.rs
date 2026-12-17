//! 接続・migration・seedの特権的な組立て。業務照会は所有moduleへ残す。

use std::{path::Path, time::Duration};

use lab_core::Error;
use rusqlite::{Connection, OpenFlags, TransactionBehavior};

/// migrationの固定DDL。利用者入力からtable/column名を組み立てない。
const SCHEMA: &str = include_str!("../migrations/0001_commerce.sql");

/// 接続を使い回さず、blocking taskごとに同じfileへ短命な接続を開く。
#[derive(Clone)]
pub struct Database {
    /// 専用volume内のDB。webのリクエストで変更できない。
    path: std::path::PathBuf,
    /// 障害演習用の起動設定。HTTP入力から変更できない。
    readonly: bool,
}

impl Database {
    /// 起動設定だけを保持する。DB作成/migrationの副作用はまだ起こさない。
    pub fn new(path: impl AsRef<Path>, readonly: bool) -> Self {
        Self {
            path: path.as_ref().to_path_buf(),
            readonly,
        }
    }

    /// 専用DBを開き、全接続でFKと有限のwriter待機を有効にする。
    pub fn connect(&self) -> Result<Connection, Error> {
        let flags = if self.readonly {
            OpenFlags::SQLITE_OPEN_READ_ONLY
        } else {
            OpenFlags::SQLITE_OPEN_READ_WRITE | OpenFlags::SQLITE_OPEN_CREATE
        };
        let connection =
            Connection::open_with_flags(&self.path, flags).map_err(|_| Error::Unavailable)?;
        configure(&connection).map_err(|_| Error::Unavailable)?;
        Ok(connection)
    }

    /// 初回migration/seedを一つのTxで確定し、再起動で既存編集を上書きしない。
    pub fn initialize(&self) -> Result<(), Error> {
        let mut connection = self.connect()?;
        if self.readonly {
            return Ok(());
        }
        let tx = connection
            .transaction_with_behavior(TransactionBehavior::Immediate)
            .map_err(|_| Error::Unavailable)?;
        migrate(&tx).map_err(|_| Error::Unavailable)?;
        seed(&tx).map_err(|_| Error::Unavailable)?;
        tx.commit().map_err(|_| Error::Unavailable)
    }
    /// 停止後に実SQLite backup APIでsnapshotを作り、完成後だけ旧backupを置換する。
    pub fn backup(&self) -> Result<(), Error> {
        let temporary = self.path.with_extension("snapshot.tmp.sqlite");
        let source = Connection::open_with_flags(&self.path, OpenFlags::SQLITE_OPEN_READ_ONLY)
            .map_err(|_| Error::Unavailable)?;
        configure(&source).map_err(|_| Error::Unavailable)?;
        source
            .backup("main", &temporary, None::<fn(rusqlite::backup::Progress)>)
            .map_err(|_| Error::Unavailable)?;
        std::fs::rename(temporary, self.path.with_extension("backup.sqlite"))
            .map_err(|_| Error::Unavailable)
    }

    /// backupを検証してから復元し、欠落/破損backupで既存DBを上書きしない。
    pub fn restore(&self) -> Result<(), Error> {
        let path = self.path.with_extension("backup.sqlite");
        let source = Connection::open_with_flags(&path, OpenFlags::SQLITE_OPEN_READ_ONLY)
            .map_err(|_| Error::Unavailable)?;
        configure(&source).map_err(|_| Error::Unavailable)?;
        let version: i64 = source
            .pragma_query_value(None, "user_version", |row| row.get(0))
            .map_err(|_| Error::Unavailable)?;
        let integrity: String = source
            .query_row("PRAGMA integrity_check", [], |row| row.get(0))
            .map_err(|_| Error::Unavailable)?;
        let foreign_errors: i64 = source
            .query_row("SELECT count(*) FROM pragma_foreign_key_check", [], |row| {
                row.get(0)
            })
            .map_err(|_| Error::Unavailable)?;
        if version != 1 || integrity != "ok" || foreign_errors != 0 {
            return Err(Error::Unavailable);
        }
        drop(source);
        self.connect()?
            .restore("main", path, None::<fn(rusqlite::backup::Progress)>)
            .map_err(|_| Error::Unavailable)
    }

    /// inspectは固定の件数だけ。username/hash/salt/sessionや他の値を出力しない。
    pub fn inspect(&self) -> Result<String, Error> {
        let db = Connection::open_with_flags(&self.path, OpenFlags::SQLITE_OPEN_READ_ONLY)
            .map_err(|_| Error::Unavailable)?;
        let products: i64 = db
            .query_row("SELECT count(*) FROM catalog_products", [], |row| {
                row.get(0)
            })
            .map_err(|_| Error::Unavailable)?;
        let orders: i64 = db
            .query_row("SELECT count(*) FROM orders", [], |row| row.get(0))
            .map_err(|_| Error::Unavailable)?;
        let accounts: i64 = db
            .query_row(
                "SELECT count(password_hash) FROM identity_users",
                [],
                |row| row.get(0),
            )
            .map_err(|_| Error::Unavailable)?;
        Ok(format!(
            "products={products} orders={orders} initialized_accounts={accounts}"
        ))
    }
}

/// FKはSQLiteの接続単位設定なので、起動時一回だけでは済ませない。
pub fn configure(connection: &Connection) -> rusqlite::Result<()> {
    connection.pragma_update(None, "foreign_keys", true)?;
    // 単一writerが詰まってもblocking taskを無期限に占有しない。
    connection.busy_timeout(Duration::from_millis(500))
}

/// 対応していないschema版を既存DBへ重ねず、固定DDLだけを実行する。
pub fn migrate(connection: &Connection) -> rusqlite::Result<()> {
    let version: i64 = connection.pragma_query_value(None, "user_version", |row| row.get(0))?;
    if version > 1 {
        return Err(rusqlite::Error::InvalidQuery);
    }
    connection.execute_batch(SCHEMA)
}

/// credentialsを固定しない合成fixture。既存の編集/論理削除を再seedで戻さない。
pub fn seed(connection: &Connection) -> rusqlite::Result<()> {
    for tenant in ["A", "B"] {
        for role in ["editor", "viewer"] {
            let username = format!("{}-{role}", tenant.to_ascii_lowercase());
            connection.execute(
                "INSERT OR IGNORE INTO identity_users (username) VALUES (?1)",
                [&username],
            )?;
            connection.execute(
                "INSERT OR IGNORE INTO identity_memberships VALUES (?1,?2,?3)",
                (&username, tenant, role),
            )?;
        }
        for id in 1..=26 {
            let name = format!("店舗{tenant}の商品{id:02}");
            seed_product(connection, tenant, id, &name)?;
        }
        if tenant == "B" {
            seed_product(connection, tenant, 999, "B専用商品")?;
        }
        for id in 1..=2 {
            connection.execute("INSERT OR IGNORE INTO orders (tenant_id,local_id,request_key,product_id,product_version,quantity,product_name,unit_price,total,created_at) VALUES (?1,?2,?3,1,1,1,?4,100,100,?5)", (tenant,id,format!("seed-order-{id}"),format!("店舗{tenant}の過去商品"),1_767_225_600+id))?;
        }
        if tenant == "B" {
            connection.execute("INSERT OR IGNORE INTO orders (tenant_id,local_id,request_key,product_id,product_version,quantity,product_name,unit_price,total,created_at) VALUES ('B',999,'B-only',999,1,1,'B専用履歴',100,100,1767226599)", [])?;
        }
    }
    Ok(())
}

/// 商品と初期在庫を対で作るseed。通常業務の登録はapplicationのTxに任せる。
fn seed_product(
    connection: &Connection,
    tenant: &str,
    id: i64,
    name: &str,
) -> rusqlite::Result<()> {
    connection.execute("INSERT OR IGNORE INTO catalog_products (tenant_id,local_id,sku,name,category,price) VALUES (?1,?2,?3,?4,'文具',?5)", (tenant,id,format!("SKU-{id}"),name,100+id))?;
    connection.execute("INSERT OR IGNORE INTO inventory_stock (tenant_id,product_id,available_quantity) VALUES (?1,?2,10)", (tenant,id))?;
    Ok(())
}

/// 実migration/fixtureを使うstorage contractの試験。
#[cfg(test)]
mod tests;
