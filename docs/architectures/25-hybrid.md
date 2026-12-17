# 25 ハイブリッド：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度B。分類: 複数方式の組合せ。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

単一の標準定義を持つ独立スタイルではない。本教材ではモジュラーモノリスの投稿管理に、別プロセスのパイプラインworkerを組み合わせる意味に固定する。

本番の組合せ例: GitHubのモノリスとサービス、GitLabのWebとbackground worker。教材と同じ動画構成の採用を意味しない。

参考: [GitHubのモノリス／サービス併用](https://github.blog/engineering/how-we-organize-and-get-things-done-with-serviceowners/)、[GitLabの構成](https://docs.gitlab.com/development/architecture/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

動画投稿。軽いメタデータ処理はWeb内、重い変換だけworkerへ分ける理由を、08/20の応用として考えられる。

## 3. 設計上の特徴とコードの読み順

`videos.Accept`がmetadata＋outboxを保存。`worker.Transcode`→`pipeline.Validate/Convert/Finalize`。`videos.Complete`がjob leaseとversionを照合し、成果物を確定してreadyへ変更する。

ソースの依存契約: Web内はmodules公開API、workerはjob/API契約のみ。workerにwebのSQLiteをmountしない。FFmpegは固定引数・固定fixtureパスで実行し、入力文字列をshellへ渡さない。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

video metadata・asset・transcode jobのcreate/read/update/cancel/delete相当とtitle/status/date検索・created/video ID順pageを定義する。tenant contextはweb→outbox→worker→file/outputへ伝搬し、完了APIで再認可する。公開済み成果物は削除せず明示的なunpublish/retention操作を使う。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: fixture動画投稿、変換進捗・再生。公開済みの短い合成fixture（10秒・5MB以内）だけ使用。受信→検証→低解像度変換→公開。変換完了前は公開しない、job再送で公開結果1件。

## 5. 技術・データ・実行環境

Go web/worker、NATS JetStream、web専用SQLite、FFmpegのarm64 build。workerはweb内部APIから入力を取得し、出力を完了APIへ送る。外部動画APIや配信CDNなし。メモリ予算2GB、入口18025。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[投稿 / 再生画面] --> W[Web modular monolith]
    W --> D[(SQLite / outbox / metadata)]
    W --> Q[JetStream jobs]
    Q --> K[Transcode worker]
    K --> P[Validate / FFmpeg / Finalize]
    K -->|入力取得 / 完了API| W
    W --> F[(専用動画file)]
```

AWS図は[Terraform root](../../infra/terraform/labs/25-hybrid/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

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
        end
    end
    SSM --> web
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as 投稿画面
    participant W as Web
    participant Q as Queue
    participant K as Worker
    U->>W: fixtureを投稿
    W->>W: processing / outbox保存
    W-->>U: 受付
    W->>Q: job relay
    Q->>K: transcode job
    K->>W: 入力取得・lease確保
    K->>K: 検証・FFmpeg変換
    K->>W: complete / 成果物
    W->>W: readyへ確定
    K->>Q: ack
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 投稿→processing→ready→再生を観察し、Web内の呼出しとworker通信を別色の図で整理する。
2. 変換中workerを停止し、未完成fileが公開されないことと再開後に結果1件になることを確認。変換失敗時はfailedを表示する。
3. 新しい解像度を追加する案を作り、Webに戻す案・workerを分ける案を比較して境界の理由を記録する。

## 9. 学習完了条件

組合せた方式とそれぞれの責務を説明できる。未完了公開なし・再送の二重結果なし。worker分離の便益に対し08と重なる学びも説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/25-hybrid/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: workerだけ停止可能。destroyでmetadata/stream/input/output/一時fileを全撤収。fixtureは保持。

## 11. 再現限界とAWS利用判断

CDN、動画の大規模配信、可変bitrate適応、地理分散は未再現。ハイブリッドクラウドの演習とは呼ばない。AWS実行不要。
