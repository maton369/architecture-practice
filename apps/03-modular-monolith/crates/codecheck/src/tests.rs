//! 宣言の説明とSQL/依存境界の拒否側fixture。文字列内の例は実装命令ではない。

use super::check_source;

/// private関数とtest/helperの説明漏れも公開APIと同じく検出する。
#[test]
fn requires_documented_declarations() -> Result<(), Box<dyn std::error::Error>> {
    let cases = [
        (
            "private function",
            "//! 処理経路の概要。\nfn hidden() {}",
            true,
        ),
        (
            "test helper",
            "//! 処理経路の概要。\n#[test] fn helper() {}",
            true,
        ),
        (
            "method",
            "//! 処理経路の概要。\n/// 小さい契約型。\nstruct A; impl A { fn act() {} }",
            true,
        ),
        ("missing overview", "/// 処理の契約。\nfn valid() {}", true),
        (
            "documented",
            "//! 処理経路の概要。\n/// 安全な操作の契約。\nfn valid() {}",
            false,
        ),
    ];
    for (name, source, rejected) in cases {
        assert_eq!(
            !check_source("core", source)?.is_empty(),
            rejected,
            "{name}"
        );
    }
    Ok(())
}

/// SQLの所有者と危険な迂回をfixtureで検査し、通常の文字列を誤検出しない。
#[test]
fn enforces_boundaries_without_keyword_false_positives() -> Result<(), Box<dyn std::error::Error>> {
    let cases = [
        (
            "web",
            "//! HTTPの処理経路。\nuse rusqlite::Connection;",
            true,
        ),
        (
            "catalog",
            "//! 商品の処理経路。\nuse lab_inventory::Api;",
            true,
        ),
        (
            "core",
            "//! 共通の処理経路。\n#[allow(dead_code)]\n/// 無効化する契約。\nfn hidden() {}",
            true,
        ),
        (
            "application",
            "//! 調整の処理経路。\n/// 照会する契約。\nfn list() { db.execute(\"DELETE FROM orders\", []); }",
            true,
        ),
        (
            "web",
            "//! HTTPの処理経路。\n/// 表示する契約。\nfn show() { let text = \"Connectionという説明\"; }",
            false,
        ),
    ];
    for (owner, source, rejected) in cases {
        assert_eq!(
            !check_source(owner, source)?.is_empty(),
            rejected,
            "{owner}: {source}"
        );
    }
    Ok(())
}

/// 文字列値やSQL commentの見せ掛けを避け、実際のtable参照を所有者と照合する。
#[test]
fn checks_owned_tables_in_fixed_sql() {
    let cases = [
        (
            "catalog",
            "SELECT name FROM catalog_products WHERE tenant_id=?1",
            true,
        ),
        (
            "catalog",
            "SELECT 'FROM orders' FROM catalog_products -- JOIN orders",
            true,
        ),
        ("catalog", "SELECT * FROM \"orders\"", false),
        ("inventory", "UPDATE catalog_products SET version=2", false),
        (
            "orders",
            "SELECT * FROM orders JOIN inventory_stock USING (tenant_id)",
            false,
        ),
        ("orders", "SELECT * FROM orders WHERE tenant_id=?1", true),
        ("application", "SELECT * FROM orders", false),
        ("db", "CREATE TABLE orders (id INTEGER)", true),
    ];
    for (owner, sql, valid) in cases {
        assert_eq!(
            super::check_sql(owner, sql).is_empty(),
            valid,
            "{owner}: {sql}"
        );
    }
}

/// Tx確定をmoduleへ持ち込むと、単一uowの原子性を壊すので拒否する。
#[test]
fn rejects_module_owned_commit_or_rollback() {
    for command in ["COMMIT", "ROLLBACK", "BEGIN IMMEDIATE", "SAVEPOINT hidden"] {
        assert!(!super::check_sql("orders", command).is_empty(), "{command}");
    }
}

/// 日本語Rustdocに書いたcommitの責務を、実SQLのCOMMITと混同しない。
#[test]
fn treats_documentation_as_explanation() -> Result<(), syn::Error> {
    let source = "//! 商品の処理経路。\n/// commitはuowだけが所有する。\nfn read() {}";
    assert!(super::check_source("catalog", source)?.is_empty());
    Ok(())
}

/// uow以外のTx束縛と、文字列連結で所有table検査を迂回するSQLを拒否する。
#[test]
fn rejects_binding_outside_uow_and_dynamic_sql() -> Result<(), syn::Error> {
    let cases = [
        (
            "application",
            "//! 調整の処理経路。\n/// 不正な束縛。\nfn bad(){ Foo::bind(&tx,&actor); }",
            true,
        ),
        (
            "uow",
            "//! Txを所有する経路。\n/// 公開APIを束縛する。\nfn good(){ lab_catalog::Api::bind(&tx,&actor); }",
            false,
        ),
        (
            "catalog",
            "//! 商品SQLの経路。\n/// 動的SQLは拒否する。\nfn bad(){ db.execute(&format!(\"DELETE FROM {}\",table),[]); }",
            true,
        ),
        (
            "orders",
            "//! 注文SQLの経路。\n/// moduleで確定しない。\nfn bad(){ tx.commit(); }",
            true,
        ),
    ];
    for (owner, source, rejected) in cases {
        assert_eq!(
            !super::check_source(owner, source)?.is_empty(),
            rejected,
            "{owner}"
        );
    }
    Ok(())
}
