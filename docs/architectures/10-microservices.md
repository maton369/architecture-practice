# 10 マイクロサービス：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度S。分類: 配置・分割。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

業務境界ごとに独立配置・契約・データ所有を持つサービスへ分ける。単にHTTPサーバーを増やした共有DB構成とは区別する。

本番採用報告: UberのDOMA。大規模なサービス数や組織を模倣せず、境界・契約・所有の代償を2サービスで学ぶ。

参考: [UberのDOMA](https://www.uber.com/us/en/blog/microservice-architecture/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

配送管理。配送受付と配車の異なる状態を別サービスで管理し、片方停止やイベント遅延が見える。

## 3. 設計上の特徴とコードの読み順

`shipment.RequestDelivery`が申請＋outbox。`dispatch.OnRequested`が車両予約＋inbox/outbox。`shipment.OnAssigned`が結果を反映。各サービスが自分のrelayを持つ。`DeliveryRequestedV1/AssignedV1`を契約にする。

ソースの依存契約: コード・migration・DBは各サービス専用。相手のSQL・内部型をimportしない。イベント契約だけを共有schemaとして明示。UIは未割当を成功扱いで表示し、分散Txを装わない。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

shipment・vehicle assignmentのCRUD相当、status/region/date検索、created/ID順pageを定義する。tenant ownershipは各service APIとinbox/outboxで検査し、REST入口と1つの内部REST/gRPC操作、2つのlocal stateless replicaを使った小さなload-balancing比較を行う。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 配送受付・状態、配車一覧。配送申請、車両割当。1配送は1車両、車両は同時1配送。状態requested/assigned。地図・経路探索・料金・実配送は省く。

## 5. 技術・データ・実行環境

Go shipment/dispatch、各専用SQLite、JetStream1台、入口proxy。shipment APIは同じservice-owned SQLite volumeを使うstatelessな2 replicaで起動し、migrationは1回だけ実行する。SQLiteの書込直列化と共有volumeの限界も確認し、独立DBへ複製してしまわない。shipment app内relay。メモリ予算2GB、入口18010。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面] --> E[Edge / bounded load balancer]
    E --> S1[Shipment replica 1]
    E --> S2[Shipment replica 2]
    S1 --> SD[(共有shipment DB / outbox)]
    S2 --> SD
    SD --> R[Shipment outbox relay]
    R --> Q[JetStream]
    Q --> D[Dispatch service]
    D --> DD[(dispatch DB / inbox / outbox)]
    D --> Q
    Q -->|shipment consumer group| S1
    Q -->|shipment consumer group| S2
```

AWS図は[Terraform root](../../infra/terraform/labs/10-microservices/main.tf)と対応。local replica pairはAWS図では単一shipment service hostに集約し、追加のAWS resourceは計画しない。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            edge["EC2: edge"]
            shipment["EC2: shipment (service host)"]
            shipment --> disk_shipment[("専用EBS: shipment")]
            dispatch["EC2: dispatch"]
            dispatch --> disk_dispatch[("専用EBS: dispatch")]
            nats["EC2: nats"]
            nats --> disk_nats[("専用EBS: nats")]
            edge -->|TCP 8080| shipment
            edge -->|TCP 8080| dispatch
            shipment -->|TCP 4222| nats
            dispatch -->|TCP 4222| nats
        end
    end
    SSM --> edge
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as 画面
    participant S as Shipment
    participant Q as Broker
    participant D as Dispatch
    U->>S: 申請（冪等キー）
    S->>S: 申請＋outbox commit
    S-->>U: requested
    S->>Q: DeliveryRequestedV1
    Q->>D: 依頼
    D->>D: 車両条件更新・inbox/outbox commit
    D->>Q: AssignedV1
    Q->>S: 割当結果
    S->>S: assignedへ更新
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 配送申請を2 replicaへ交互に送り、同じshipment DBを読むこと、idempotency keyを別replicaへ再送しても重複作成しないことを確認する。
2. 片方のreplicaを停止して残りへ振分けられること、両方停止時は成功扱いにせず明示的エラーになることを確認。さらにdispatch停止中の申請がrequestedで残ること、再起動・同一イベント再送・車両同時争奪で割当が重複しないことを確認する。
3. dispatchだけに車種条件を追加し、後方互換のイベントversion移行と独立ビルドを試す。2 replicaと共有SQLiteの書込直列化が水平スケールの代替にならない限界も説明する。

## 9. 学習完了条件

独立migration／ビルドができ、他DB直読なし。申請再送で二重配送なし、同じ車両の二重割当なし。遅延を許す場所とローカルTxで守る場所を説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/10-microservices/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: shipment/dispatch個別停止。destroyで両DB、outbox、JetStream volumeを削除。

## 11. 再現限界とAWS利用判断

独立ホスト、チーム間調整、ネットワーク分断の全条件は未再現。分散取消と補償は21へ分離。AWS実行不要。
