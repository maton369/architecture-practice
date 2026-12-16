---
inclusion: always
---

# Tech

## 技術スタック

2026-12-15ユーザーが別stackとDocker必須を選択し、designと実装順序を承認した。

- 言語・HTTP: TypeScript 6.0.3、Node 26.12.1、Hono 4.13.27、Node adapter 2.1.12、Zod 4.6.7。[ADR 0001](../../docs/adr/0001-typescript-hono.md)。
- 画面・DB: Hono html helperとNode標準SQLite、明示SQL、2画面。[ADR 0002](../../docs/adr/0002-html-and-sqlite.md)。
- 開発/実行環境: 固定digestのDocker、開発/本番のmulti-stage、Compose、localhost:18002。[ADR 0003](../../docs/adr/0003-docker-development.md)。
- 合成identity: DBのmembershipとメモリsessionで認可試験を行う。[ADR 0002](../../docs/adr/0002-html-and-sqlite.md)。外部認証や本番の認証基盤は作らない。

## 開発ツール

Docker内でtsc、ESLint recommendedTypeChecked、独自ASTのコメント/依存検査、Prettier、node:test、gitleaks、migration由来ER同期、Python/Ruffを実行する。React/JSXを使わないのでhooks/JSX a11yルールは対象外。HTMLはlabel・見出し・table・キーボード操作をHTTP/ソースと後続の目視で確認する。全named宣言とtest helperの日本語TSDoc、named export/enum禁止を設定で強制する。

## 技術的な制約

M4/16GB・arm64、同時稼働1教材。appは512MiB/1CPU、開発検査は一時的1GiB/1CPUが上限。実測と予算を区別する。ホストへnpm依存を入れず、依存取得はDocker buildのみ。実行時の業務通信はlocalhost/02専用bridge内で完結する。公開先は127.0.0.1。外向き通信の強制遮断は保証しない。hostのbrowser自動操作とAWS配備は禁止。

## 費用の上限

- 予算アラート: 対象外（理由: 調査0円・クラウド/外部API/課金なし）。
- 止める設定: 当該appのmake down、専用資源の破棄はmake destroy。別教材は自動停止/削除しない。

## 人が手で行う調査

- ビルド: make build。Docker内のtscで成果物を作る。
- テスト: make test。個別指定はtools compose内のnode --test --test-name-patternを使う。
- lint: make lint。型付きESLintと独自AST規約。
- 型チェック: make typecheck。type strippingだけで済ませない。
- デバッグ: make build後のsource mapとDocker内node --inspectを必要時だけ使う。debug portの公開は別途localhostに限定する。
- ログ: make up後にCompose logsをrequest_id/tenant_idで追う。氏名・本文・session値を出さない。
- 定義・参照の検索: rgとTypeScript LSPで呼出し元/先を調べる。LSPは補助で、make checkを正とする。
- 依存関係の調査: eslint.config.mjsのlayersとdocsのimport図を照合する。
- DB の確認: make inspectで自社ごとの合成件数/状態を確認し、migrationとERを比較する。
- 障害の再現: 退職済み部署変更、stale version、read-only DBの保存失敗と解除を使う。
