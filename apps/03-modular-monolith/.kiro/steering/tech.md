---
inclusion: always
---

# Tech

## 技術スタック

- 言語・HTTP: Rust 1.100.1 / edition 2024、Axum 0.8.9、Tokio — [ADR 0005](../../docs/adr/0005-rust-backend.md)
- DB・Tx/境界: SQLite / rusqlite 0.44.0、private store、借用したScoped module API — [ADR 0005](../../docs/adr/0005-rust-backend.md)
- 認証: ローカルpassword、RustCrypto Argon2id、server-side session — [ADR 0003](../../docs/adr/0003-local-login.md)、[Rust差分](../../docs/adr/0005-rust-backend.md)
- 実行・開発: Docker必須、単一app/専用volume、固定toolchain — [ADR 0004](../../docs/adr/0004-docker-runtime.md)、[Rust差分](../../docs/adr/0005-rust-backend.md)

## 開発ツール

rustfmt、cargo check、Clippy（全target・警告0）、nextestと別途doctest、cargo-llvm-cov、cargo bench、ASTコメント/境界検査を使う。ツールの版と両Linux architectureのSHA-256はtools.lock.json、rustcはrust-toolchain.toml、依存はCargo.lockを正とする。cargo-chefはruntime imageの依存buildを分離する。導入済み設定と、実際に実行して成功した結果は演習記録で区別する。

## 技術的な制約

[共通規約](../../../../AGENTS.md)、[Rust規約](../../../../docs/CODING_STANDARDS.md#rust)、[共通ログイン契約](../../../../docs/COMMON.md#03以降のローカルログイン)を適用する。hostにRust依存を入れない。02を停止してから03だけを使う。単一binary・同一DB Tx。DB/KDFは上限付きspawn_blockingへ閉じる。runtimeは768MiB/1 CPU、開発検査は1536MiB/1 CPU/単一build job。開発image buildの一時メモリと稼働予算は区別する。外部API・外部認証・Kubernetesを増やさない。

## 費用の上限

対象外（理由: ローカルの既存Dockerだけを使い、AWS資源や有料serviceを作らない）。予算アラート・止める設定も対象外。将来配備は別の明示承認と料金の再確認が必要。

## 人が手で行う調査

- ビルド: make build。Cargo.lockと固定toolchainでDocker buildする。
- テスト: make test。対象を絞るときはlabctl tool経由でcargo nextest run -p lab-catalog、doctestはcargo test --docを別途使う。
- lint: make check。cargo clippy --workspace --all-targets --locked --offline -- -D warnings、AST違反fixtureも実行する。
- 型チェック: Docker内cargo check --workspace --all-targets --locked --offline。privacy/寿命違反はcompile_fail doctestでも確かめる。
- デバッグ: HTTP→application→uow→所有moduleの順に読む。実Txの途中故障と前後状態を一時DBで比べる。具体コマンドはdocs/code-tour.mdとdocs/debugging.mdへ記す。
- ログ: Compose logsのrequest ID・固定操作/statusだけを見る。password、Cookie、CSRFを記録しない。
- 定義・参照の検索: rgとDocker内cargo doc --no-depsで公開契約と呼出元を追う。
- 依存関係の調査: Docker内cargo tree、cargo metadata --no-deps。crate間矢印はdocs/architecture.mdに対応する。
- DB の確認: container内inspect/backup/restoreを使う。普段のDBと検証用DBを分け、認証hashを出力しない。
- 障害の再現: 専用合成DBで書込禁止・減算後故障・独立2接続の競合を試す。未実装手順は成功と記録しない。
