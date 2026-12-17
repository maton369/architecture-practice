# 18 イベントソーシング：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度A。分類: データの正本。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

現在状態の上書きではなく、集約で発生したイベントの追記列を正本とし、順に適用して状態を復元する。監査ログを後付けするだけとは違う。

本番システムの調査報告: LMAXのメモリ内状態とイベントによる復元。教材の口座モデルや一般的ES製品の採用を直接証明するものではない。

参考: [Microsoft Event Sourcing](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing)、[FowlerによるLMAXの調査](https://martinfowler.com/articles/lmax.html)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

仮想銀行口座。入金・出金履歴から残高を再計算し、訂正を削除ではなく逆イベントで表せる。実金融サービスは作らない。

## 3. 設計上の特徴とコードの読み順

`account.HandleWithdraw`→`eventstore.LoadStream`→`account.Fold`→`account.DecideWithdraw`→`eventstore.Append(expectedVersion)`。`projection.RebuildBalance`はイベントから一覧を再構築する。

ソースの依存契約: accountは保存実装を知らず、eventstoreがstream_id/seq/command_idの一意制約とTxを所有。SQL UPDATE残高を正本にしない。eventのschema_versionとupcasterは読込時の明示変換に置く。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

画面2枚: 口座・残高・履歴、入出金。tenantごとの合成口座を開設し、口座一覧・照会・入出金・訂正・閉鎖をcommand/eventで表す。通常のupdate/deleteは履歴の正本と矛盾するため、訂正eventをupdate相当、閉鎖eventをdelete相当とし、過去eventは変更・削除しない。ledger一覧はtype filter・date range検索、stream sequence＋event ID順のstable paginationを持つ。入出金は1〜1000000の整数円、残高は負にしない。同じcommand_idで二重反映しない。送金・金利・複式簿記は対象外。

tenant-qualified stream/account keyとmembershipを全command/queryで検証する。具体的なEvent Sourcingのread/write契約は[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

## 5. 技術・データ・実行環境

Go＋SQLite（将来生成する保存先: .data/events.db）のappend-only events tableと再構築可能なbalance projection。1 app。projectionは削除してrebuildできるがevent storeは正本。snapshotは任意の追加課題とし既定なし。メモリ予算0.75GB、入口18018。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面] --> C[Command handler]
    C --> E[(SQLite append-only event store)]
    E --> F[Fold / Account]
    F --> C
    E --> P[Rebuild projection]
    P --> R[残高表示]
```

AWS図は[Terraform root](../../infra/terraform/labs/18-event-sourcing/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            app["EC2: app"]
            app --> disk_app[("専用EBS: app")]
        end
    end
    SSM --> app
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as 画面
    participant C as Withdraw
    participant E as EventStore
    participant A as Account
    U->>C: amount / command_id
    C->>E: LoadStream
    E-->>C: events / version
    C->>A: Foldして出金判定
    A-->>C: MoneyWithdrawn v1
    C->>E: Append(expected_version)
    E-->>C: commit / conflict
    C-->>U: 結果
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. tenant A/Bに同じlocal account IDを作り、一覧・履歴・詳細が別になることを確認。入金1000・出金300の後、投影を消して再生し残高700へ戻ることも確認。
2. 残高を超える並行出金とcommand再送を行い、expected_versionで競合を検知し再読・再判定して負残高を防ぐ。
3. イベントv2の読込変換を追加し旧履歴をそのまま再生。誤入金を逆イベントで訂正し過去を上書きしない。訂正後に負残高となる取消は拒否する。

## 9. 学習完了条件

空状態から同じ残高を復元し、過去イベントのUPDATE/DELETEなし。負残高・二重commandを防止。schema進化の負担を説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/18-event-sourcing/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: app停止。projectionの削除・rebuildと、destroyで`.data`ディレクトリの`events.db`を含む正本event storeも消す操作を明確に分ける。

## 11. 再現限界とAWS利用判断

金融の規制、会計監査、複数口座の原子送金は対象外。大規模replay性能や長期イベント保持費用は測定しない。AWS実行不要。
