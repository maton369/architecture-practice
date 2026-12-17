# Implementation Plan

2026-12-17、agentが既存制約とstack指定をレビューし、要件/設計/順序を採用した。ユーザー本人の新たな段階承認ではない。

- [x] 1. Python/Docker/uvの固定土台と拒否検査を作る
  - _Requirements: 1.4, 8.2, 8.3_
- [x] 2. 共有PG schema・migration・合成seed・poolをTDDで作る
  - _Requirements: 1.3, 2.1, 3.2, 5.1, 5.4, 7.1_
- [x] 3. password/session/role/CSRFを実KDFと実DBでTDD実装する
  - _Requirements: 5.1, 5.3, 6.1, 6.2, 6.3, 6.4_
- [x] 4. HRのCRUD/退職/論理削除をTDDで実装する
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 5.2, 5.4_
- [x] 5. Attendanceの出退勤/訂正/無効化と競合をTDD実装する
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 5.2, 5.4_
- [x] 6. 2appのHTTP/SSRと検索/filter/sort/pageを実装する
  - _Requirements: 1.1, 4.1, 4.2, 4.3, 4.4, 5.2, 5.3, 6.3_
- [x] 7. proxy/独立配置・停止・DB障害・schema互換性を検証する
  - _Requirements: 1.1, 1.2, 7.1, 7.2, 7.3_
- [x] 8. launcher/backup/restore/checkpoint/rollback/削除と再seedを確認する
  - _Requirements: 1.4, 7.4_
- [x] 9. 実コード教材・図/ER/ADR・自己監査と一時browserを仕上げる
  - _Requirements: 4.4, 8.1, 8.2, 8.3, 8.4_
- [x] 10. CIを追加しPRを作成する
  - 同一headの最終検査とmerge結果は[PR #26](https://github.com/maton369/architecture-practice/pull/26)を正とする。ここはコミット時点の実装/準備状態を記録する。
  - _Requirements: 8.2, 8.4_
