# 17 CQRS：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度A。分類: データ・整合性。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

状態を変更するcommandと、読取のqueryを別のモデル・責務へ分ける。別DBも非同期も必須ではないが、本教材は投影遅延を観察する段階まで扱う。

公開実装例: Microsoft eShopの簡略CQRS。サンプルであり企業本番採用の証拠ではない。本教材と同じホテル予約の本番事例は未確認。

参考: [Microsoft CQRS](https://learn.microsoft.com/en-us/azure/architecture/patterns/cqrs)、[Microsoft eShopの簡略CQRS例](https://learn.microsoft.com/dotnet/architecture/microservices/microservice-ddd-cqrs-patterns/apply-simplified-microservice-cqrs-ddd-patterns)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

ホテル予約。空室一覧が遅れていても、予約時は正本を確認して二重予約を防ぐ必要があり、読取モデルとの差が明確。

## 3. 設計上の特徴とコードの読み順

`commands.BookRoom`が予約＋projection用outboxをTx保存。`projection.Apply`がread modelとcursorを同時更新。`queries.SearchAvailability`はprojection APIのみ読む。`SnapshotFeed`は同一読取Txで現在状態と最大cursorを返し、read DB再構築の起点を揃える。現状態テーブルが正本。

ソースの依存契約: command→write repository、query→read repositoryで経路を分ける。projectorはcommand appの公開feedだけを読む。read DBを予約可否の最終判定に使わない。outboxは永久のイベント正本ではない。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

room/bookingのcreate/read/update/cancel相当とhotel/date/status/guest query、date/ID順pageを定義する。command側とprojectionの双方へtenant IDを伝え、availabilityの遅延・再構築を可視化する。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 空室一覧、予約詳細。1ホテル・3部屋・1泊単位、予約と取消。正本では同じroom/dateの有効予約は最大1件。表示が古ければ予約時に409。決済・変動料金なし。

## 5. 技術・データ・実行環境

Go web/command app＋projector＋入口proxy、SQLiteはcommand専用、projectorは専用read DB。projectorは内部feed APIからoutboxをcursor取得。JetStreamは足さない。メモリ予算1GB、入口18017。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面] --> C[Command app]
    C --> W[(write DB / outbox)]
    P[Projector] -->|feed API| C
    P --> R[(read DB / cursor)]
    U --> Q[Query endpoint on projector]
    Q --> R
```

AWS図は[Terraform root](../../infra/terraform/labs/17-cqrs/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            edge["EC2: edge"]
            command["EC2: command"]
            command --> disk_command[("専用EBS: command")]
            projection["EC2: projection"]
            projection --> disk_projection[("専用EBS: projection")]
            edge -->|TCP 8080| command
            edge -->|TCP 8080| projection
            projection -->|TCP 8080| command
        end
    end
    SSM --> edge
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as 空室画面
    participant C as BookRoom
    participant W as Write DB
    participant P as Projector
    participant R as Read DB
    U->>C: 予約
    C->>W: 一意制約確認・予約＋outbox commit
    C-->>U: 確定（command結果）
    P->>C: cursor以降のfeed
    C-->>P: 変更record
    P->>R: projectionとcursorをTx更新
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 予約直後のcommand結果と空室一覧の更新差を観察する。
2. projector停止中に同じ部屋を2人で予約し、正本では1件だけ確定。再開時は投影が追いつき、同じ変更の再読でも二重効果なしを確認する。
3. 空室一覧に日別集計を追加してread modelだけ変更。write側の業務ルールを変更しない。

## 9. 学習完了条件

古い一覧でも二重予約0件、投影遅延とcursor回復を説明できる。read model再構築はwrite正本のsnapshot＋以後の変更から行い、ESではないことを示せる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/17-cqrs/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: projectorだけ停止可能。destroyでwrite/read両DB削除。再構築実験はread DBだけを消し、write snapshotの取得点とcursorを揃える。

## 11. 再現限界とAWS利用判断

独立ホストのread scaleは未再現。最終的整合性の遅延は手動待機で観察できるが性能比較はしない。AWS実行不要。
