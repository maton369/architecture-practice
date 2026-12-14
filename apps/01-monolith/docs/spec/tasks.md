# Tasks

- [x] 実SQLiteを使う貸出・返却・所有者・競合のテストを先に用意する。初回失敗は環境不足であり、業務上のRedの証拠とは扱わない。Requirements: R1, R2, R3
- [x] storeと業務serviceを実装してGreen、TxとSQL制約を確認する。Requirements: R1, R2
- [x] HTTPの正常・拒否・故障テストを追加し、2画面と防御を実装する。Requirements: R1, R3, R4
- [x] 単一プロダクトの起動管理、Docker代替、削除、復元と静的検査を用意する。Requirements: R5, R6
- [x] 実行検証とCode Tour・図・演習・品質証拠・未確認の記録を更新する。Requirements: R6
- [x] CLAUDE規約をAGENTSへ反映し、可読性lint/formatterを強化。既存の振る舞いを維持するリファクタリング後、静的検査と実DB/HTTP試験を実施。Tier 1の未達も明記する。Requirements: R2, R4, R6
- [x] 蔵書CRUDの実DBテストを先に用意し、未実装APIによるRed→Greenを確認。入力・永続化・履歴保護・独立DB接続間の競合も確認。Requirements: R7, R8, R9
- [x] HTTPからCRUD、権限・CSRF・入力・不存在・履歴あり拒否のRed（CRUDルート404）→Greenを確認し、3画面へまとめる。Requirements: R1, R3, R4, R7, R8, R9
- [x] 実HTTP smoke・静的検査・既存テストを通し、README・図・Code Tour・演習と品質記録を更新。Requirements: R5, R6, R7, R8, R9
