---
inclusion: always
---

# Tech

## 技術スタック

- Python 3.14 / FastAPI / Pydantic / Jinja2 — [ADR 0001](../../docs/adr/0001-python-postgres-services.md)
- Psycopg 3 / psycopg_pool / PostgreSQL 18 — [ADR 0001](../../docs/adr/0001-python-postgres-services.md)
- Argon2id / DB sessions — [ADR 0002](../../docs/adr/0002-identity-and-locking.md)
- Docker / Caddy / uv / Ruff / mypy / pytest / SQLFluff — [ADR 0001](../../docs/adr/0001-python-postgres-services.md)

## 開発ツール

Docker内のuv.lockで依存を固定し、Ruff lint/format、mypy strict、pytestのtable/実PG試験・coverage、SQLFluff、AST境界/SQL/docstring検査、secret scanをmake checkへまとめる。SQLは共通規約にPostgreSQL方言を明示する。

## 技術的な制約

01〜03のbackend stackを再利用しない。DB1台＋HR/Attendance2app＋入口proxy。原則メモリ合計1.5GiB以内、各serviceのpool上限4。DBの外部portは公開しない。runtimeとtest DB/credentialsを分ける。framework内のsync threadpoolとDBのstatement/lock timeoutを使い、HTTP終了が開始済み同期処理を即時停止するとは扱わない。

## 費用の上限

対象外（理由: ローカルの既存Dockerのみ。有料サービス/AWSを作らない）。予算アラートと止める設定も対象外。将来の配備は別途明示承認と料金の再確認が必要。

## 人が手で行う調査

- ビルド: make build。固定Docker imageとuv.lockを使う。
- テスト: make test。実PostgreSQLの専用test DBを使い、通常DBは渡さない。
- lint: make checkでRuff/SQLFluff/ASTの拒否を確認する。
- 型チェック: Docker内でmypy strictを実行する。
- デバッグ: HTTP→担当service→pool→社員行lock→保存の順に追う。
- ログ: request ID/service/tenant/statusだけを追い、入力本文・Cookie・passwordを出さない。
- 定義・参照の検索: rgでroute/service/SQLを調べ、Code Tourへ対応させる。
- 依存関係の調査: uv treeとAST import検査。hrとattendanceの直接依存を拒否する。
- DB の確認: Docker内psql/inspectでtable件数とpg_locks/poolの状態だけを確認する。
- 障害の再現: 専用DBでHR停止、DB停止、競合、互換migrationを再現して戻す。
