---
inclusion: always
---

# Structure

## ディレクトリ構成

Cargo workspaceは単一binary内の依存/公開境界を表す。別deployや独立serviceではない。

- crates/core: 小さい共通の失敗/入力契約。業務entityを共有しない。
- crates/db: 接続・migration・seed・運用snapshot。
- crates/identity: KDF、membership、上限付きsession、不透明なActor。
- crates/catalog、inventory、orders: 各moduleの公開APIとprivate store。自分のSQLだけを所有する。
- crates/application: commerceの業務調整とprivate uow。raw ConnectionをHTTPへ渡さない。
- crates/web: Axum router・HTML・CLI組立て。
- crates/codecheck: 開発専用AST/依存/SQL所有権検査。runtimeへlinkしない。
- scripts: Docker内の検査/ER同期とtool導入。
- docs: ADR・構成/sequence/AWS図・Code Tour・演習・品質結果。
- .kiro: steeringと承認済みcommerceのrequirements/design/tasks。

## 命名と規約

Rustのsnake_case、private moduleと明示的な公開DTOを使う。他moduleのstoreやtableを直接参照しない。uowだけがTransactionのcommit/rollbackを所有し、Scopeはcallbackの借用寿命に限定する。Actorのfield/生成口を公開せず、各APIで有効性/roleとtenantを確認する。

日本語Rustdocに責務・呼出し経路・事前/事後条件・副作用・理由を必要な範囲で書く。Goの識別子から始まるコメントを強制しない。コンパイラーのmissing_docsは公開範囲、開発AST検査はprivate宣言/test helperまでを対象にする。テスト/検査の成功と本人の理解を区別する。
