# 09 イベント駆動：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度S。分類: 通信・連携。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

発生した事実をpublishし、独立したconsumerがそれぞれ反応する。送信先業務の直接呼出しから分離し、配送・順序・冪等性の契約が必要になる。

本番関連事例: Treon FlowのIoTセンサー監視。実機・MQTT・予測AIまで複製せず、センサー事実の非同期配信に絞る。

参考: [Microsoft イベント駆動](https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/event-driven)、[Treonのセンサー監視事例](https://aws.amazon.com/blogs/apn/predictive-maintenance-at-scale-with-treon-flow-and-aws-iot-core/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

工場センサー監視。温度記録と閾値警報という2つの購読者が同じ事実へ独立反応する。指定ドメインが適切。

## 3. 設計上の特徴とコードの読み順

`sensor.EmitReading`→`publisher.Publish`。`history.OnReading`が履歴と処理済IDを同時保存、`alarm.OnReading`が警報と処理済IDを同時保存。`ReadingV1`にevent_id/sensor_id/seq/occurred_at/valueを定義する。

ソースの依存契約: producerはイベント契約とbrokerにだけ依存し、alarm/historyをimportもHTTP呼出しもしない。consumer同士のDB参照は禁止。sensor_id単位のseqで古い観測を扱う。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

sensor configurationとalarmのCRUD/acknowledge/close、readingのappend-only履歴を定義する。filterはsensor/time/severity、sortはoccurred_at/seq、page順は安定させる。tenant IDはeventと各consumerのstore/projectionへ含める。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 温度履歴、警報一覧。合成センサー3台、手動／定周期送信、閾値超過の警報作成。event_id重複で警報増加なし。古いseqで最新値を戻さない。外部通知なし。

## 5. 技術・データ・実行環境

Go発生器／history／alarm、JetStream1台、consumerごとSQLite。各consumerが自分の画面も提供しproxyでまとめる。メモリ予算2GB、入口18009。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    P[合成センサー] --> Q[JetStream Reading stream]
    Q --> H[History durable consumer]
    Q --> A[Alarm durable consumer]
    H --> HD[(history SQLite)]
    A --> AD[(alarm SQLite)]
    U[画面] --> H
    U --> A
```

AWS図は[Terraform root](../../infra/terraform/labs/09-event-driven/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            edge["EC2: edge"]
            sensor["EC2: sensor"]
            history["EC2: history"]
            history --> disk_history[("専用EBS: history")]
            alarm["EC2: alarm"]
            alarm --> disk_alarm[("専用EBS: alarm")]
            nats["EC2: nats"]
            nats --> disk_nats[("専用EBS: nats")]
            edge -->|TCP 8080| history
            edge -->|TCP 8080| alarm
            sensor -->|TCP 4222| nats
            history -->|TCP 4222| nats
            alarm -->|TCP 4222| nats
        end
    end
    SSM --> edge
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant P as Sensor
    participant Q as Stream
    participant H as History
    participant A as Alarm
    P->>Q: ReadingV1
    par 独立購読
    Q->>H: ReadingV1
    H->>H: 履歴＋処理済IDを保存
    H->>Q: ack(history)
    and
    Q->>A: ReadingV1
    A->>A: 閾値判定・警報保存
    A->>Q: ack(alarm)
    end
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 閾値未満→超過の2イベントを送り、履歴2件・警報1件を確認。
2. alarmだけ停止し、historyが継続することを確認。再起動、同じevent_idの再送、逆順seq送信で欠落と重複効果がないことを確認。
3. consumerを1つ追加する案として移動平均を作り、producerを変更せず購読できることを体験する（追加実験後は撤去）。

## 9. 学習完了条件

同じイベントが2購読者へ届くこと、独立ackと再送を説明できる。重複警報なし、古いseqで最新値逆行なし、停止した購読者が追いつく。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/09-event-driven/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: alarm/history/broker個別停止。destroyでstreamと各consumer DBを削除。

## 11. 再現限界とAWS利用判断

IoTハード、実ネットワークの分断、brokerクラスタ複製、SNS/SQS固有保証は再現しない。単一ノードbrokerが共通障害点。AWS実行不要。
