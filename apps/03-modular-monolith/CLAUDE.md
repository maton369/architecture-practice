quality-tier: 1

stack: Rust 1.100.1 (edition 2024), Axum 0.8.9, rusqlite 0.44.0, SQLite, Argon2id, Docker Compose

[共通規約](../../AGENTS.md)と[Rust規約](../../docs/CODING_STANDARDS.md#rust)を適用する。
Docker内で依存導入・build・型検査・rustfmt・Clippy・nextest/doctest・coverage/benchmarkを行う。ホストへRust依存を入れない。
契約: .kiro/specs/commerce/。2026-12-17に要件・設計・実装順序を承認済み。その後のユーザー選択でGoをRustへ変更した（ADR 0005）。
全named宣言/test helperへ日本語Rustdoc、crate/moduleに役割・経路・副作用の概要を付ける。Goの識別子接頭辞やt.HelperをRustへ模倣しない。
SQLは[共通SQL規約](../../docs/SQL_STANDARDS.md)とrootの.sqlfluffに従い、make sql-check/sql-formatをDocker内で使う。生成DDLはmigrationから再生成する。
application/webへ任意SQLを渡さず、uowが同じTransactionのmodule公開APIを束縛する。private module・所有SQL・crate依存の越境を禁止する。
rusqlite/KDFは上限付きspawn_blockingへ閉じ、Tx/lockをawait越しに保持しない。unsafeを禁止し、Clippy警告をCIで失敗させる。
実password login必須。原始暗号は実装せずArgon2idとserver-side session、認証後もtenant/roleを強制する。
合成データ・同時1教材・AWS未承認。browserは一時contextと専用DBで操作。スクショフォルダはすべてGit除外。04以降の実装へ進まない。

SDDの段階判断はユーザーから委任済み。[共通運用](../../docs/SDD_WORKFLOW.md)に従ってagentがレビューし、段階ごとの確認待ちを挟まない。本人の承認/理解と区別する。
