# Implementation Plan

- [x] 1. 共通の資源契約とテナント境界を更新する
  - `docs/COMMON.md`に主要resourceのCRUD相当、search/filter/sort/pagination、validation/error/persistence/domain operation、共通の学習完了条件を集約する。
  - `docs/TENANCY.md`に全25教材向けの合成identity・tenant context・越境拒否のbaselineを追加し、05/06/07/11の方式別仕様と試験を維持する。
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 4.1, 4.5_

- [x] 2. 25教材の機能対応表と調査根拠を作成する
  - `docs/CAPABILITIES.md`を新設し、全25教材の主要資源・tenant boundary・固有の学習差分と、要求された全patternの教材、学ぶ理由、最小演習、代償を一元化する。
  - `docs/SOURCES.md`に公式指針・企業報告・サンプルを区別して出典を追加し、未確認の採用例や調査限界を明記する。
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 5.3_

- [x] 3. 全25の個別学習計画へ共通要件と固有演習を反映する
  - 各計画にtenant-awareな主資源、共通resource操作との差分、domain operation、tenantを強制する層、パターンの適用理由・代償、正常/異常演習、主要処理シーケンス、本人が説明する完了条件を追加する。
  - 共通説明を重複させず、01のtenant対応は未実装の将来差分として記す。既存の11節、3 Mermaid図、AWS図・Terraform対応、ドメイン、実装状態は正確に保つ。
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 3.2, 3.3, 3.4, 3.5, 4.1, 4.2, 4.3, 4.4, 5.3, 5.5_

- [x] 4. 全体計画と制約・優先順位・状況表示を更新する
  - `docs/PLAN.md`から新しい対応表と共通契約へリンクし、各projectの前提関係と優先順位を反映する。既存の優先度や25ドメインを変える場合は根拠と影響を明示する。
  - MacBook M4/16GB、local-first、外部API/SaaS禁止、AWS図のみ・実リソース承認制、同時稼働1教材、最小依存、個別停止/削除を保持する。
  - 01の既存実装と新しいtenant要件の未達、02〜25の未実装を分けて表示する。
  - _Requirements: 4.2, 4.3, 4.4, 4.5, 5.1, 5.2, 5.3, 5.4, 5.5, 6.1, 6.2, 6.3, 6.5, 7.5_

- [x] 5. 計画網羅性検査の負例テストを先に追加する
  - `scripts/test_plan_checks.py`に、25件のproject row、pattern割当、tenant boundary、異常系/完了条件の欠落や重複を検知するテストを追加する。
  - 新しい計画検査が失敗することを確認し、テストを先に成立させる。
  - _Requirements: 5.3, 7.1, 7.2_

- [x] 6. 計画構造検査を拡張する
  - `scripts/check_plan.py`に、対応表とpattern inventory、各個別計画の共通必須要件、01の未実装表示、リンクと制約を検証する無通信の構造検査を追加する。
  - 既存の25計画、11節、3図、Terraform境界・対応の検査を保持する。依存追加やAWS/Terraform実行は行わない。
  - _Requirements: 5.1, 5.2, 5.3, 6.4, 7.1, 7.2, 7.4_

- [x] 7. 計画の重複・不足を検証し結果を記録する
  - 要求された全pattern、25 project row、資料リンク、正常/異常演習、学習完了条件を人手で照合し、重複・不足・アーキテクチャとの不整合を解決または残課題として記録する。
  - plan checker、対応Pythonテスト、既存rootの計画検査・Python lint/format/testを実行し、未実施・対象外・人間の学習未確認を区別して`docs/VALIDATION.md`を更新する。
  - アプリの`make check`、AWS操作、アプリ・依存・インフラ変更を行わない。
  - _Requirements: 5.3, 5.4, 5.5, 6.4, 6.5, 7.2, 7.3, 7.4, 7.5_

- [x] 8. 03〜25のローカルログインを共通契約と個別計画へ反映する
  - 2026-12-17ユーザー指示済み。password検証・session/認可・CLI/worker・最小画面・実装時の試験を共通化し、既存01/02の範囲は維持する。
  - 個別計画の参照欠落を検出する負例を先に追加し、Red→Greenを確認する。アプリの認証実装を先回りせず、03の要件案と状態を正確に記録する。
  - _Requirements: 8.1, 8.2, 8.3, 8.4_
