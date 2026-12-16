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

- [x] 9. 具体的な3層構成図を追加し、SQL・HTTP境界の規約を監査して拒否の観測・実driver/HTTP試験とHTML escapeの強制を補う
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 7.3, 7.4, 9.1, 9.4_

- [x] 10. MCPで実form・desktop/狭幅を確認し、切替403を修正してUI/UXの観測・改善仮説・画像を記録する
  - _Requirements: 1.1, 1.2, 6.1, 6.3, 7.4, 9.4_

- [x] 11. 初回案内・登録の修正導線・一覧の操作案内をTDDで改善し、共通必須機能を実UIの証拠へ対応させる
  - _Requirements: 1.1, 1.2, 2.2, 2.4, 3.1, 3.2, 3.3, 4.1, 4.2, 4.3, 6.5, 6.6, 6.7, 9.1, 9.4_
