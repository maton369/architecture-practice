# 21 Saga：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度B。分類: 分散整合性。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

複数サービスのローカルTxを、進捗保存と再試行・補償操作でまとめる。ACID rollbackではなく業務上の取り消しを行う。

公式公開サンプル: AWS Step Functionsの旅行予約Saga。実企業の本番採用とは区別する。採用企業名まで裏付けた一次資料は今回未確認。

参考: [AWS Sagaパターン](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/saga-patterns.html)、[AWSの旅行予約サンプル](https://github.com/aws-samples/step-functions-workflows-collection/blob/main/saga-pattern-tf/README.md)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

旅行パッケージ予約。航空席と宿泊枠のどちらかだけ確保される失敗を補償できる。17のホテル単体予約とは分散取消の目的が異なる。

## 3. 設計上の特徴とコードの読み順

`saga.Advance`→`flight.Reserve`→`stay.Reserve`。失敗時 `saga.Compensate`→`flight.Cancel`。participantはoperation_idで再送を同じ結果にする。coordinatorは次操作と進捗を保存して再開する。

ソースの依存契約: coordinator→participantの公開APIのみ。DB共有禁止。timeoutは失敗確定ではなく結果不明として同じoperation_idで照会／再試行。補償失敗はcompensatingのまま有限再試行しneeds_attentionへ移す。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

bookingとparticipant stateの作成・参照・変更・取消、status/date/destination検索・created/ID順pageを定義する。tenantはcoordinatorが確立し、全participant command・resultにも固定して再検証する。各遷移と補償をaudit可能にする。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 旅行申込、進捗/補償状態。航空1区間＋宿泊1泊。部分確保のまま成功にしない。金銭・レンタカー・実予約APIはなし。各participantは実DBの在庫を更新する。

## 5. 技術・データ・実行環境

Go coordinator/flight/stayの3 app、専用SQLite各1、HTTP通信。coordinatorがSQLiteで状態・step・request_idを保存。brokerなし。メモリ予算1.5GB、入口18021。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面] --> O[Saga coordinator]
    O --> OD[(進捗SQLite)]
    O --> F[Flight service]
    O --> H[Stay service]
    F --> FD[(flight DB)]
    H --> HD[(stay DB)]
```

AWS図は[Terraform root](../../infra/terraform/labs/21-saga/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            coordinator["EC2: coordinator"]
            coordinator --> disk_coordinator[("専用EBS: coordinator")]
            flight["EC2: flight"]
            flight --> disk_flight[("専用EBS: flight")]
            stay["EC2: stay"]
            stay --> disk_stay[("専用EBS: stay")]
            coordinator -->|TCP 8080| flight
            coordinator -->|TCP 8080| stay
        end
    end
    SSM --> coordinator
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as 申込
    participant O as Coordinator
    participant F as Flight
    participant H as Stay
    U->>O: package booking
    O->>F: Reserve(operation_id)
    F-->>O: reserved
    O->>O: progress保存
    O->>H: Reserve(operation_id)
    H-->>O: 在庫なし
    O->>F: Cancel(reservation_id)
    F-->>O: cancelled
    O->>O: compensated保存
    O-->>U: 予約失敗・補償完了
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 正常予約で両在庫が減り、全体成功になることを確認。
2. stay在庫なし、flight応答消失、取消中coordinator停止、Cancelの一時失敗を順に試す。再開後に二重確保せず、補償未完了を成功表示しないことを確認する。
3. 3番目の食事枠を追加する設計差分を書き、順序・補償逆順・状態追加を説明する。実装する場合も先に失敗テストから進める。

## 9. 学習完了条件

各ローカルTxとSaga進捗を追える。再送で二重在庫減なし、成功なら両確保、補償完了なら両解放。結果不明と補償失敗を可視化できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/21-saga/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: coordinator/flight/stay個別停止。destroyで3DB削除。終了前に未完了Saga件数を記録する。

## 11. 再現限界とAWS利用判断

長期の実業務、金銭取消、他システム利用者による干渉を全て再現しない。Step Functionsは使わずAWS図もEC2参照とし、追加のAWS候補にしない。
