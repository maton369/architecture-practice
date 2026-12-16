# Implementation Plan

設計と実装順序: 2026-12-15ユーザー承認済み（「この設計と実装順序で進める」）。以下は承認済み順序を受入条件へ対応させたもの。人間の理解確認は実装作業の完了と分ける。

- [x] 1. Dockerと型・lint・コメント・依存検査の土台を作りkickoff gateを通す
  - _Requirements: 7.1, 7.3, 8.4, 9.4_
- [x] 2. 契約・migration・seed・repositoryを実SQLiteのRedから作る
  - _Requirements: 1.2, 1.3, 4.1, 4.5, 5.2, 5.4_
- [x] 3. 入力・CRUD・状態遷移・versionのserviceをRedから実装する
  - _Requirements: 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 2.5, 5.1, 5.3_
- [x] 4. 2画面とHTTP境界をRedから実装しG01〜G06を検証する
  - _Requirements: 1.1, 3.1, 3.2, 3.3, 3.4, 4.2, 4.3, 4.4, 6.1, 6.2, 6.3, 6.4, 9.1_
- [x] 5. Compose起動・データ保持・snapshot・故障復旧を実行する
  - _Requirements: 8.1, 8.2, 8.3, 9.2_
- [x] 6. ER図・Code Tour・変更演習・Q01〜Q10の証拠をまとめる
  - _Requirements: 7.2, 7.4, 9.3, 9.4_
- [x] 7. 復旧imageの識別と停止前の検査を修正し、最新ソースをPR・CIへ記録する
  - _Requirements: 8.3, 9.2, 9.4_

- [x] 8. localhost公開の不具合を修正し、host疎通をsmokeの前提にする
  - _Requirements: 8.1, 9.1, 9.2_
