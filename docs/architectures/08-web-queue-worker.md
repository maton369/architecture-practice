# 08 Web-Queue-Worker：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度A。分類: 非同期実行。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

Webが仕事を受け付け、キューから別workerが取り出して実行する。1つの仕事は1つのconsumer群が処理し、イベントの独立fan-outとは区別する。

関連本番採用: GitLabのWebとSidekiqバックグラウンド処理。教材はSidekiqを使わず同じ仕事分離をJetStreamで観察する。

参考: [Microsoft Web-Queue-Worker](https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/web-queue-worker)、[GitLabの構成](https://docs.gitlab.com/development/architecture/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

帳票生成。遅い処理の受付応答と完了結果を別にしやすい。PDFにせずHTML帳票を生成する。

## 3. 設計上の特徴とコードの読み順

`web.RequestReport`がjob＋outboxを同時保存。`relay.Publish`がjob_idを送信。`worker.ProcessReport`→`web.ClaimJob/CompleteJob`がleaseと完了状態を更新。成果物は一時fileからatomic rename。`worker.GetArtifact`が内部HTTPで成果物を返し、Webは成功jobの結果だけを代理取得する。完了APIはlease owner/versionを照合する。

ソースの依存契約: worker→job管理HTTP、worker→renderer、relay→broker。webはrendererを呼ばない。workerがwebのSQLiteファイルを直接開くことは禁止。leaseは期限とownerを保存し、再試行を可能にする。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

report jobとartifactの作成・参照・取消・retry・archiveを扱い、status/type/date検索、created/ID順pageを加える。受付時のtenant contextをoutbox/job/worker/outputへ伝搬し、workerとdownload APIで再認可する。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 生成依頼・ジョブ一覧、結果。最大100行の集計帳票。job_idごとに成果物1つ、再試行で二重作成しない。状態はqueued/running/succeeded/failed。

## 5. 技術・データ・実行環境

Go web＋worker、NATS JetStream1台、SQLite job DBはwebのみ所有。workerは内部HTTP APIでclaim/completeし、専用成果物volumeへ書く。メモリ予算1.5GB、入口18008。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面] --> W[Web / Job API]
    W --> D[(SQLite jobs / outbox)]
    R[Relay] --> D
    R --> Q[JetStream jobs]
    Q --> K[Worker]
    K --> W
    K --> F[(HTML成果物)]
```

AWS図は[Terraform root](../../infra/terraform/labs/08-web-queue-worker/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            web["EC2: web"]
            web --> disk_web[("専用EBS: web")]
            worker["EC2: worker"]
            worker --> disk_worker[("専用EBS: worker")]
            nats["EC2: nats"]
            nats --> disk_nats[("専用EBS: nats")]
            web -->|TCP 4222| nats
            worker -->|TCP 4222| nats
            worker -->|TCP 8080| web
            web -->|TCP 8080| worker
        end
    end
    SSM --> web
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as 画面
    participant W as Web
    participant Q as Queue
    participant K as Worker
    U->>W: 生成依頼
    W->>W: job/outboxをTx保存
    W-->>U: 202 / job_id
    W->>Q: relayがpublish
    Q->>K: job_id
    K->>W: claim lease
    K->>K: HTML生成
    K->>W: complete
    K->>Q: ack
    U->>W: 状態・結果取得
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 生成依頼直後の202と完了前後の画面を観察する。
2. 成果物保存後・ack前にworkerを停止し、再配送後も完成物1件になることを確認。worker停止中はqueuedのままWeb受付が続く。
3. 帳票に集計列を追加し、Webの受付契約を変えずworkerだけ変更する。

## 9. 学習完了条件

受付成功と処理成功を区別できる。lease失効後の再実行、有限再試行、重複0件、失敗表示と再投入が確認できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/08-web-queue-worker/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: workerだけ停止できる。destroyでjobs DB、JetStream volume、成果物volumeを全削除。

## 11. 再現限界とAWS利用判断

SQSの可視性タイムアウト等をJetStreamで完全再現しない。実ホストをまたぐ負荷分離は未再現。AWS図・Terraformは参照定義のみ。
