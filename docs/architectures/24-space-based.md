# 24 スペースベース：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度B。分類: 分散メモリと負荷分割。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

処理と状態を分散したメモリ空間へ置き、共有RDBへの集中を処理の主要経路から外す。複製・partition・一貫性・復旧の負担を伴う。単一RedisやGo mapを置くこととは区別する。

関連技術の本番採用報告: Apache IgniteのBloomberg等の採用一覧。製品利用の証拠であり、採用各社の全体を純粋なspace-basedと分類する根拠ではない。

参考: [Richardsのアーキテクチャパターン](https://www.oreilly.com/content/software-architecture-patterns/)、[Igniteの分散トランザクション](https://ignite.apache.org/docs/ignite2/latest/key-value-api/transactions)、[Apache Igniteの採用一覧](https://ignite.apache.org/use-cases/provenusecases.html)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

チケット販売。座席単位のメモリ上の競合とnode停止時の所有権移動が観察しやすい。高性能を証明する教材にはしない。

## 3. 設計上の特徴とコードの読み順

`http.ReserveSeat`→`grid.ReserveSeat`がseat keyを所有する処理へ渡し、`IgniteCache.invoke`の原子的entry処理で未確保なら確保。`operation_id`を同じseat entryに保持。node別の所有partitionとbackupをCLIへ出す。

ソースの依存契約: HTTP→grid API→実際のIgnite cache。予約の正本はgrid、別RDBへの同期照会は禁止。安全に可用性を下げるpartition-loss policyとsplit-brain保護を設定し、不明状態で予約成功を返さない。Java採用はgrid本体をmockしないための例外。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

show/seat/bookingのCRUD相当とsection/row/status/show検索・seat key順pageを定義する。partition keyはtenant/show/seatを含み、reserve/cancelを同一entryのatomic operationで行う。負荷配分とload balancingを混同せず、node failure時の限定範囲を示す。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 座席一覧、予約結果。合成100席、1席の確保と取消。1席の有効確保は最大1件。課金・予約期限・大量ユーザーは省く。全node消失では再seedとし永続性の限界を明記。

## 5. 技術・データ・実行環境

Java＋Apache Ignite 2の2 server node、backup=1、partitioned transactional cache、FULL_SYNC、Goを挟まずJava HTTP薄層。各JVM heap上限512MB・off-heap領域上限256MBを目安に計測。全体予算3〜4GB、入口18024。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面 / 競合CLI] --> H[Java HTTP gateway]
    H --> A[Ignite node A: partition / backup]
    H --> B[Ignite node B: partition / backup]
    A <-->|同期backup / 再配置| B
    A --> SA[Seat entries]
    B --> SB[Seat entries]
```

AWS図は[Terraform root](../../infra/terraform/labs/24-space-based/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            gateway["EC2: gateway"]
            node_a["EC2: node-a"]
            node_b["EC2: node-b"]
            gateway -->|TCP 10800| node_a
            gateway -->|TCP 10800| node_b
            node_a -->|TCP 47100| node_b
            node_b -->|TCP 47100| node_a
            node_a -->|TCP 47500| node_b
            node_b -->|TCP 47500| node_a
        end
    end
    SSM --> gateway
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as 競合client
    participant H as Reserve API
    participant A as Partition owner
    participant B as Backup node
    U->>H: seat_id / operation_id
    H->>A: atomic entry処理
    A->>A: 未確保を条件に状態変更
    A->>B: 同期backup
    B-->>A: ack
    A-->>H: 確保 / conflict
    H-->>U: 結果
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 2node起動でpartition配置とbackupを表示し、同じ席へ10並行要求を送って1件だけ成功させる。
2. owner nodeを1台停止し、復旧または安全な拒否と再配置を観察。全nodeを停止してメモリ正本消失を確認する。2nodeのネットワーク分断で両系書込を許す試験はせず、安全設定を確認する。
3. 席に販売区分を足しentry処理と契約を変更。RDBを後付けする場合のwrite-behind喪失窓を設計メモへ書き、実装は追加しない。

## 9. 学習完了条件

実gridのpartition/backupと所有nodeを示せる。並行予約で二重確保なし、node停止時の結果を記録。全停止時の耐久性不足とメモリ負担を説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/24-space-based/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: node-a/node-b/gateway個別停止。destroyでgrid作業領域と生成データ削除。JVMログも当該projectに限定。

## 11. 再現限界とAWS利用判断

同一Macの2nodeでは物理ホスト障害・大規模水平伸縮を証明できない。arm64/JDK/低メモリで実gridが起動しない場合は未達として止め、自作mapで完了扱いしない。AWSへ自動移行しない。
