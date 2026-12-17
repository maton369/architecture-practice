# 03 キックオフ

2026-12-16。02の[PR #16](https://github.com/maton369/architecture-practice/pull/16)を、同一headの[CI全3ジョブ成功](https://github.com/maton369/architecture-practice/actions/runs/49759462161)後にマージし、03のproduct-kickoffへ進んだ。2026-12-17の「03以降はログイン必須」も反映し、同日にユーザーが要件とGo＋SQLiteでの設計着手を承認した。その後、設計・実装順序も承認された。さらにユーザーがRust＋Axum＋rusqliteを選択したため、[ADR 0005](adr/0005-rust-backend.md)に変更を記録し、Go試作を撤去してDocker/Rustの実装へ置き換えた。[Issue #17](https://github.com/maton369/architecture-practice/issues/17)で追跡する。

## 引き継ぐ決定

- ECのモジュラーモノリス。目的・ドメイン・Tier 1・共通必須機能は[個別計画](../../../docs/architectures/03-modular-monolith.md)、[共通契約](../../../docs/COMMON.md)、[機能対応](../../../docs/CAPABILITIES.md)を引き継ぐ。
- 実顧客に対するbusiness-validationは対象外。2026-12-17の追加指示により、[文具卸の事業仮説とGTM/採算](discovery/README.md)を学習サンプルとして後から補足した。題材の選定と顧客の実証を区別する。
- 合成データ、ローカル、Docker必須、M4/16GB、同時起動1教材。実データ・実利用者の認証情報・外部API・有料調査・AWS配備は使わない。
- 01は簡素な基準教材、02は閉じた水平3層、03は業務モジュールの公開境界を比較する。01/02の業務コードを共有ライブラリとしてimportしない。
- 全教材のscreenshotsフォルダをGit除外とする。画面確認は一時DB・MCPの一時contextで実施し、公開教材は画像へのリンクに依存しない。

## 今回具体化した要件案

正本は[commerce要件](../.kiro/specs/commerce/requirements.md)。当初の提案を具体化し、2026-12-17にログイン要件を含む44条件の承認を受けた。商品100件capなど、後続の設計で新たに提案した事項は要件承認と区別する。

| 論点 | 最小案と理由 |
|---|---|
| 誰が操作するか | tenantは店舗A/B。各店舗の合成editor/viewerが利用者名/passwordでログイン。editorが代理注文と管理、viewerが自店舗を閲覧。顧客アカウントを増やさない |
| 商品のCRUD | 登録・詳細表示・編集・販売停止。販売停止後もSKUと履歴を保持し、注文時の商品名/単価は注文へ確定保存する |
| 注文のCRUD相当 | 作成・一覧/詳細・取消し・取消済み履歴の非表示。確定した数量/金額の直接編集や物理削除をせず、取消しで在庫を一度だけ戻す |
| 在庫の操作 | 商品ごとの在庫表示・version付き補正、注文時の減算、取消し時の加算。独立した在庫画面は作らない |
| 画面 | 商品/注文の一覧を切り替える管理画面と注文詳細の業務2種類＋ログイン画面1枚。商品登録・編集・在庫補正の小さいformを管理画面へ含める |
| 失敗の体験 | 残在庫1へ同時注文、同じkeyの再送、別payloadのkey再利用、在庫減算後の実Tx rollback、越境とrole拒否 |
| feature flag | 起動時の単一flagで新規注文を停止。既存注文の読取/取消しを残し、認可の代替にしない |

金額・数量の上限、一覧の項目と上限、在庫補正・取消し・履歴非表示の契約を要件案へ記した。商品/注文のCRUD相当と2画面の対応が元の個別計画では省略されていたため、この段階で明示する。新たなカートや決済、注文承認、Outbox、イベントバスは追加しない。

## 技術の候補

| 選択 | 利点・代償 | 採否案 |
|---|---|---|
| Go、net/http、html/template、database/sql、modernc.org/sqlite | 01の既存toolchain候補を活かし、Goのinternalと小さい依存検査で業務境界を観察できる。記述量と明示的なerror/Tx処理は増える | 既存計画どおり推奨。採用版は設計時に確認・固定する |
| TypeScript、Node、Hono、SQLite | 02の知識を継続できる。Goのinternalと同じ境界は別の静的検査で強制する必要がある | 比較候補。今回は新しいFWより境界の差に集中する |
| SQLite / PostgreSQL | SQLiteは単一process・同一DB Txを小さく体験できる。PostgreSQLは別DBコンテナと接続管理を増やす | SQLite推奨。複数DBや独立deployの学習は後続教材 |

上表は当初の比較で、Go＋SQLiteはその後ユーザーが承認した。技術ごとの[ADR](adr/)と内部API・Tx・認証の[設計案](../.kiro/specs/commerce/design.md)を作成した。具体的な版/image digest、migration、検査設定は実装の土台で検証する。

## 調査で確かめた点

2026-12-16に公式資料を読み取り専用で再確認した。

- [Shopifyのコンポーネント化報告](https://shopify.engineering/shopify-monolith): 公開窓口だけを追加しても、密な依存・循環が残れば理解と変更の局所化は改善しないという実採用の報告。GoやSQLiteの採用例としては使わない。03では禁止依存と、内部変更/公開契約変更の両方を演習にする。
- [Goのmodule構成](https://go.dev/doc/modules/layout): internalにはimport可能な範囲の制限がある。アプリ直下のinternalだけで同じアプリ内の各業務境界まで守れるとは説明しない。配置と追加の依存検査は設計段階で決める。
- [SQLiteのtransaction仕様](https://www.sqlite.org/lang_transaction.html): 同時writerは1つで、BEGINや書込はbusyになり得る。同一DB Txの原子性は体験できるが、複数サービス間のTxや実システムの並列性能を再現したとは扱わない。

大規模サービスのモジュール数・FW・運用基盤を教材へ複製しない。採用例の完全再現や性能比較を成功条件にしない。

## 承認後の実装と検証範囲

要件・設計・10段階の実装順序の承認をtasksへ転記し、Rust選択による差分をADR 0005へ残した。現在の実コードと処理経路は[構成図](architecture.md)、[Code Tour](code-tour.md)、[実施記録](exercise-log.md)を参照する。当初の候補表は選定過程の記録であり、現在のGo採用を示さない。

学習用の既存方針どおり、一律のGitHub Projects・クラウド設定・不要な雛形を増やしていない。AGENTS/CLAUDE、manifest/lock、Docker、lint、型相当・実compiler検査、実DB/HTTP、ER同期、CIの03 jobを用意した。runtimeの起動/停止/backup/restore/rollback/destroy/reseedと、一時MCPの操作を実施した。計測・CIの最新結果と未確認は[品質記録](quality.md)へ残す。

本人の操作・経路説明・AIなし変更は未確認であり、agentの成功をTier 1総合完了として扱わない。AWSは作成/配備せず、04以降は計画とログイン契約参照だけを保持する。
