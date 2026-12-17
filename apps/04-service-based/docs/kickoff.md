# 04 キックオフ

2026-12-17。ユーザーの「04に進む」と「04以前の技術スタック以外」により開始。product-kickoff / kiro-sdd / quality-tier / dev-tips / readable-code / human-maintainabilityを適用する。SDDの段階判断は[委任運用](../../../docs/SDD_WORKFLOW.md)に従ってagentが行う。本人の承認・理解の証拠とはしない。[Issue #25](https://github.com/maton369/architecture-practice/issues/25)で追跡する。

## 題材と最小の価値

架空の小さな事業所の「在籍・打刻ノート」。人事担当が在籍社員を管理し、勤怠担当が代理で出退勤を記録する。viewerは自社の記録だけを確認する。退職と出勤が同時でも矛盾せず、サービス停止と共有DB停止の違いを観察することが教材の価値。給与・実労務・実個人情報は扱わない。事業需要の検証は対象外で、価格・市場規模・顧客の実証を作らない。

## 引き継ぐ範囲と判断

- 既存の[04計画](../../../docs/architectures/04-service-based.md)の粗粒度HR/Attendanceと共有PostgreSQL。HTTP入口は18004、業務2画面＋ログイン、合成tenant A/Bのeditor/viewer。
- Go/TypeScript/Rust/SQLiteを避け、Python＋FastAPI＋Psycopg＋PostgreSQLを採用。SSRはJinja2、入口はCaddy。選定と比較は[ADR 0001](adr/0001-python-postgres-services.md)。
- 同時1教材、Docker必須、実行時の通信はCompose内とlocalhostだけ。依存/イメージ取得は構築時だけ。画像はGit除外。AWSは既存図/Terraformを参照し、作成/配備しない。
- 社員のCRUDは登録/一覧・詳細/編集/退職・論理削除。打刻のCRUD相当は出勤/一覧・詳細/退勤・閉じた記録の訂正/閉じた記録の無効化。給与計算や承認workflowは追加しない。
- 退職前に未終了の打刻を閉じる。両サービスで社員行→打刻行の順にlockし、出勤が先なら退職を409、退職が先なら出勤を409とする。終了済みの履歴は退職後も残す。
- shared DBが結合点。サービスの相互importやHTTP依存を作らず、共通のidentityとschemaへ依存する。RLS/DBのサービス別権限分離は05以降と区別する。

## 調査と段階判断

2026-12-17、[PostgreSQL 18の行ロック](https://www.postgresql.org/docs/18/explicit-locking.html)、[partial index](https://www.postgresql.org/docs/18/indexes-partial.html)、[Psycopg pool](https://www.psycopg.org/psycopg3/docs/advanced/pool.html)、[FastAPI release notes](https://fastapi.tiangolo.com/release-notes/)、[Argon2 API](https://argon2-cffi.readthedocs.io/en/stable/api.html)を読み取り専用で確認した。ロックはTx終了までの実DB動作、未終了1件はpartial unique index、接続再利用は上限付きpoolで確かめる。企業の採用構成をそのまま複製しない。

agentは、既存の共通CRUD/tenant/login契約と追加のstack指定を照合し、[要件](../.kiro/specs/workforce/requirements.md) → [設計](../.kiro/specs/workforce/design.md) → [tasks](../.kiro/specs/workforce/tasks.md)へ進むと判断した。学習用の既存運用に従い、GitHub Projectsやクラウド設定は増やさない。実装・検査の成功は実行後に記録し、仕様作成時点では完了としない。
