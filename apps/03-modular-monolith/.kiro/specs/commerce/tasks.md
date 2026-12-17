# Implementation Plan

2026-12-17、要件・Go/SQLite・設計と10段階の実装順序をユーザー承認済み。その後ユーザーがRust＋Axum＋rusqliteを選択した。以下はその順序と受入条件の対応。本人の操作/理解は実装と分ける。

- [x] 1. Docker・Rustの固定土台と違反fixtureを用意する
  - _Requirements: 1.2, 7.1, 8.2, 8.3_

- [x] 2. 実SQLiteのmigration・seed・制約とER同期を実装する
  - _Requirements: 1.4, 2.1, 2.2, 2.5, 2.6, 3.5, 6.1, 6.4, 8.3_

- [x] 3. identityのKDF・Actor・session・rateをTDDで実装する
  - _Requirements: 6.2, 6.3, 6.5, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6_

- [x] 4. catalog CRUDとinventoryの条件付き操作をTDDで実装する
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.6, 3.5_

- [x] 5. ordersとuow・commerceの原子性・冪等性・故障をTDDで実装する
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.5, 3.1, 3.2, 3.3, 3.4, 3.5, 4.1, 4.2, 4.3, 4.4, 4.5, 7.3_

- [x] 6. 公開APIによる一覧の合成とbounded pageを実装する
  - _Requirements: 5.2, 5.3, 5.4, 6.4_

- [x] 7. HTTP保護・login/logout・3画面をTDDで実装する
  - _Requirements: 5.1, 5.5, 6.2, 6.3, 6.5, 7.3, 9.5, 9.6_

- [x] 8. 起動・保持・復旧・撤収と実TCP smokeを確認する
  - _Requirements: 7.1, 7.2, 7.4, 7.5_

- [x] 9. 一時DBとMCPで機能とUI/UXを実操作する
  - _Requirements: 5.5, 9.6_

- [x] 10. 実コード教材・品質記録・CIと自己レビューを仕上げる
  - _Requirements: 1.2, 7.5, 8.1, 8.2, 8.3, 8.4_


実装タスクの完了と本人のQ01/Q09演習は別。hosted CIの結果は本変更PRのChecksで追跡し、未実施を合格にしない。

- [x] 11. 事業設定と委任されたSDD判断を教材へ反映する
  - 2026-12-17の追加指示。文具卸の事業仮説、GTM6手順・13図・市場/採算をlearning-sampleで整理し、既存要件へ対応させる。機能・DB・AWSは増やさない。
  - agentが要件/設計/tasksをレビューし、sample形式/計算、事業用modeでの拒否、文書参照、既存Docker検査を確認する。段階ごとのユーザー確認を不要とする委任を共通規約へ記録する。
  - _Requirements: 8.1, 8.4_

- [x] 12. 簡易事業計画へ公式代替調査と継続/撤退の判断を補う
  - 追加指示により、無料公開資料の確認、販売/検証の順序、CAC条件、未実施を一枚の事業計画へまとめる。面談・広告・実販売は行わず、実行コードは変更しない。
  - 既存の13図・市場/採算のsample検査、文書参照、既存Docker検査を実行する。事業化の実証と学習上の続行を分ける。
  - _Requirements: 8.1, 8.4_

- [x] 13. SQLの可読性規約と実toolによる強制を追加する
  - 日本語の責務/判断コメント、レイアウト、命名、制約、適用履歴を共通規約に集約し、03の初期DDLと生成物へ適用する。02のdigest付きmigrationと実データは変更しない。
  - Docker内の固定SQLFluffをcheck/formatとCIへ接続し、違反・parse失敗・inline抑制の拒否を確認する。整形前後のSQL tokenと実SQLiteのschema metadata・版番号の一致、既存検査を確認する。
  - _Requirements: 7.1, 8.1, 8.2, 8.4_
