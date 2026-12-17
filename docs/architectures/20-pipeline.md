# 20 パイプライン：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度A。分類: 段階処理。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

入力を独立した処理段階へ順に渡し、各段の契約で合成する。HTTP middlewareや分散ETL製品そのものに限定しない。

本番関連事例: SpotifyのScio/Beamによるデータpipeline。教材は分散Beamを導入せず段階処理の契約と流量を小さく扱う。

参考: [Apache Beamのパイプライン設計](https://beam.apache.org/documentation/pipelines/design-your-pipeline/)、[Spotifyのデータ処理基盤](https://engineering.atspotify.com/2024/05/data-platform-explained-part-ii)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

CSV加工。読込→検証→正規化→集計→出力のデータ変化を各段で観察できる。

## 3. 設計上の特徴とコードの読み順

`pipeline.Run`が`ReadRows`→`ValidateRows`→`Normalize`→`AggregateByDay`→`WriteOutput`を接続。各段が型付きrecordとerrorを受け渡し、context取消を伝播する。

ソースの依存契約: 段は前後の具体実装をimportせずrecord契約だけを見る。Runが組立てを所有。bounded channelで上流へ待機を伝える。集計のメモリは日数上限で制限する。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

dataset/import run/resultの作成・参照・取消・retry・archiveを定義し、source/status/date検索、created/job ID順pageを加える。tenant-scoped manifest・input/output fileとrun recordを`.data/`へ永続化し、同じrun keyの再処理を冪等にする。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面1枚＋CLI: fixture選択・結果/不正行。架空の商品売上CSV最大1MB。必須列・整数数量・整数単価を検証し日別集計。入力fileを上書きしない。不正行は別出力し理由を残す。

## 5. 技術・データ・実行環境

Go encoding/csv、io、context、goroutine/channel。DBもbrokerもなし。ローカル生成file。メモリ予算0.5GB、入口18020。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面 / CLI] --> R[Read CSV]
    R --> V[Validate]
    V --> N[Normalize]
    V --> E[(不正行CSV)]
    N --> A[Aggregate]
    A --> W[(結果CSV: tempからrename)]
```

AWS図は[Terraform root](../../infra/terraform/labs/20-pipeline/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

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
    participant R as Read
    participant V as Validate
    participant N as Normalize
    participant A as Aggregate
    participant W as Write
    R->>V: raw row
    V->>N: valid typed row
    N->>A: normalized row
    A->>W: grouped totals
    W-->>R: 完了 / cancelを逆伝播
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 正常・不正の混在CSVを処理し各段のrecord例と出力を照合する。
2. 書込先を読取専用にして取消が全段に伝わることを確認。writerを遅延させchannelが上限を超えないことを観察する。
3. 通貨列の固定値検証の段を追加し、既存段を変えず合成できることを確認する。

## 9. 学習完了条件

各段の入出力とerror/取消を説明できる。集計が一致、不正行の欠落なし、失敗時に完成扱いの出力なし、goroutine残存なし。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/20-pipeline/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: app/CLI停止。destroyで`.data/`内の生成結果・不正行file・run recordを削除。入力fixtureは保持。

## 11. 再現限界とAWS利用判断

分散shuffle・クラスタ障害・巨大データの効果は再現しない。単なる全件配列処理だけで流量制御を説明しない。AWS実行不要。
