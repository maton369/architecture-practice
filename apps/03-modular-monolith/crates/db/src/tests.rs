//! 実SQLiteによるmigration・tenant複合key・数量/状態制約・rollbackの試験。

use rusqlite::{Connection, TransactionBehavior};

use super::{configure, migrate, seed};

/// middlewareやmockなしの実DBを各caseに作り、試験間の状態共有を避ける。
fn database() -> Result<Connection, Box<dyn std::error::Error>> {
    let connection = Connection::open_in_memory()?;
    configure(&connection)?;
    migrate(&connection)?;
    seed(&connection)?;
    Ok(connection)
}

/// migration/seedの再実行でschema/fixtureを増殖させず、A/Bの同じIDを分離する。
#[test]
fn migration_and_seed_are_repeatable() -> Result<(), Box<dyn std::error::Error>> {
    let connection = database()?;
    migrate(&connection)?;
    seed(&connection)?;
    let a: String = connection.query_row(
        "SELECT name FROM catalog_products WHERE tenant_id=?1 AND local_id=?2",
        ("A", 1),
        |row| row.get(0),
    )?;
    let b: String = connection.query_row(
        "SELECT name FROM catalog_products WHERE tenant_id=?1 AND local_id=?2",
        ("B", 1),
        |row| row.get(0),
    )?;
    assert_ne!(a, b);
    let users: i64 =
        connection.query_row("SELECT count(*) FROM identity_users", [], |row| row.get(0))?;
    assert_eq!(users, 4);
    let hashes: i64 = connection.query_row(
        "SELECT count(password_hash) FROM identity_users",
        [],
        |row| row.get(0),
    )?;
    assert_eq!(hashes, 0, "seed must not embed fixed credentials");
    Ok(())
}

/// DBへ直接書き込んでもtenant、数値、snapshot、状態の制約を迂回できない。
#[test]
fn rejects_broken_invariants_at_storage_boundary() -> Result<(), Box<dyn std::error::Error>> {
    let connection = database()?;
    let cases = [
        (
            "negative stock",
            "UPDATE inventory_stock SET available_quantity=-1 WHERE tenant_id='A' AND product_id=1",
        ),
        (
            "stock overflow",
            "UPDATE inventory_stock SET available_quantity=10001 WHERE tenant_id='A' AND product_id=1",
        ),
        (
            "price range",
            "UPDATE catalog_products SET price=0 WHERE tenant_id='A' AND local_id=1",
        ),
        (
            "float money",
            "UPDATE catalog_products SET price=1.5 WHERE tenant_id='A' AND local_id=1",
        ),
        (
            "zero version",
            "UPDATE catalog_products SET version=0 WHERE tenant_id='A' AND local_id=1",
        ),
        (
            "cross tenant FK",
            "INSERT INTO inventory_stock VALUES ('A', 999, 1, 1)",
        ),
        (
            "snapshot mismatch",
            "UPDATE orders SET total=total+1 WHERE tenant_id='A' AND local_id=1",
        ),
        (
            "hide live order",
            "UPDATE orders SET hidden=1 WHERE tenant_id='A' AND local_id=1",
        ),
        (
            "duplicate key",
            "UPDATE orders SET request_key='seed-order-1' WHERE tenant_id='A' AND local_id=2",
        ),
    ];
    for (name, sql) in cases {
        assert!(connection.execute(sql, []).is_err(), "{name}");
    }
    Ok(())
}

/// 同じTxの途中で所有moduleの一方が失敗した場合を実DBで確かめる。
#[test]
fn unfinished_transaction_rolls_back() -> Result<(), Box<dyn std::error::Error>> {
    let mut connection = database()?;
    let before: i64 = connection.query_row(
        "SELECT available_quantity FROM inventory_stock WHERE tenant_id='A' AND product_id=1",
        [],
        |row| row.get(0),
    )?;
    {
        let tx = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        tx.execute("UPDATE inventory_stock SET available_quantity=available_quantity-1 WHERE tenant_id='A' AND product_id=1", [])?;
        // rusqliteのTransactionはcommitされずDropするとrollbackする。
    }
    let after: i64 = connection.query_row(
        "SELECT available_quantity FROM inventory_stock WHERE tenant_id='A' AND product_id=1",
        [],
        |row| row.get(0),
    )?;
    assert_eq!(before, after);
    Ok(())
}

/// 停止中のsnapshotから復旧でき、read-only故障は通常DBを破壊しない。
#[test]
fn backup_restore_and_readonly_fault() -> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("commerce.sqlite");
    let db = super::Database::new(&path, false);
    db.initialize()?;
    db.backup()?;
    db.connect()?.execute(
        "UPDATE catalog_products SET name='変更後' WHERE tenant_id='A' AND local_id=1",
        [],
    )?;
    db.restore()?;
    let name: String = db.connect()?.query_row(
        "SELECT name FROM catalog_products WHERE tenant_id='A' AND local_id=1",
        [],
        |row| row.get(0),
    )?;
    assert_ne!(name, "変更後");
    let readonly = super::Database::new(&path, true);
    assert!(
        readonly
            .connect()?
            .execute("UPDATE catalog_products SET price=1", [])
            .is_err()
    );
    Ok(())
}
