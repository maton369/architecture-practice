# ADR 0002: HTMLフォームとNode標準SQLite

- 状態: accepted（2026-12-15設計承認）。2026-12-15。quality-tier: 1。

## 背景

画面やDB導入が学習の中心を隠さず、M4/16GBで1教材ずつ動かせる構成が必要。

## 検討した選択肢

- Honoのescape付きHTMLフォーム: 2画面とPOSTで処理を追える。SPAの部分更新は扱わない。
- React SPA: UI状態を学べるが別のbuild/API/UI契約が増えるため採らない。
- Node標準SQLite: 追加のnative addon/DBサービスなしでSQLとTxを追える。同期APIがevent loopを占有する点が制約。
- better-sqlite3/PostgreSQL: addonのbuildまたはDBサービスが増える。今回の層の学習には不要。

## 決定

Hono html helperとDatabaseSyncを使う。APIの存在はLinux/Dockerでも検証する。[HTML helper](https://hono.dev/docs/helpers/html)・[Node 26.12.1 SQLite](https://nodejs.org/download/release/v26.12.1/docs/api/sqlite.html)を2026-12-15に確認。SQLはparameter化、migrationからER図を生成する。テーブルはtenant-qualifiedなキーを持つ。

## 影響

小さな同期queryに限定する。大規模・長いquery・HAは再現しない。SQLを3層で隠さず、repositoryの条件とserviceの業務判断を両方読めるようにする。AWSでは同じNodeコンテナ/SQLiteと専用EBSを参照し、RDSへ自動置換しない。
