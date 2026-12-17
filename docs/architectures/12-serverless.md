# 12 サーバーレス：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度S。分類: 実行モデル。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

サーバー管理を基盤に委ね、関数の実行単位と外部状態を中心に構成する。ローカルの関数起動だけでは自動伸縮や従量課金を再現できない。

本番採用報告: PerpetualのAWS画像変換ソリューション利用。CloudFront等を含む本番全体をこの教材へ持ち込まない。

参考: [AWS Lambdaの実行パッケージ](https://docs.aws.amazon.com/lambda/latest/dg/images-create.html)、[Perpetualの画像変換事例](https://aws.amazon.com/solutions/case-studies/perpetual-simplifies-dynamic-image-optimization-using-solutions-on-aws/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

画像変換。PNG/JPEGを1種類の固定縮小へ変換し、stateless handlerと入力・出力の外部保存を追える。

## 3. 設計上の特徴とコードの読み順

`handler.HandleTransform`→`image.DecodeLimited`→`transform.Resize`→`ObjectStore.Put`。`FileStore`と`S3Store`は保存adapter、業務変換関数は同じ。temp/メモリ上の状態を次回呼出しへ依存させない。

ソースの依存契約: core→Go画像標準APIとObjectStore interface。handlerが入力eventを検証し、組立てがadapterを選ぶ。FileStoreはS3の可用性・イベント配信をmockしたとは説明しない。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

image metadataとtransform jobのCRUD相当、format/dimensions/status検索・created/ID順page、idempotent transformを定義する。tenantごとの小さいprocess-local quotaで上限超過を429相当として拒否し、tenant・input hash・transform versionを含むcache keyで結果を保存する。source置換・削除・transform version変更時は該当cacheを無効化する。tenant-scoped object keyとcache keyを使い、handlerが合成identityを検証する。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面1枚: 合成画像選択・変換結果。最大1MB・最大400万pixel、固定サムネイル、同一input hash＋変換versionで同一出力。任意URL読込・ユーザー写真・AI処理・複数形式は省く。

## 5. 技術・データ・実行環境

Go image/png/jpeg、aws-lambda-go。ローカルUI＋Lambda Runtime Interface Emulator、tenant-scopedな専用入出力・cache directory、process-local quota。quotaはinstance再起動で失われる教材用制限であり、複数instance共通のglobal rate limitとは扱わない。S3 adapterは将来AWSへ移植する場合の計画だけを残し、ローカル完了には不要。メモリ予算1GB、入口18012。ZIPでarm64 Linuxへbuildする計画。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[ローカル画面] --> I[ローカル呼出adapter]
    I --> H[Lambda handler / RIE]
    H --> A[合成identity・tenant検証]
    A --> L[tenant quota]
    L --> C{tenant/version cache hit?}
    C -->|no| T[純粋なResize]
    T --> O[(tenant-scoped object files)]
    T --> W[cache保存]
    C -->|yes| R[cache output]
    W --> C
```

AWS図は[Terraform root](../../infra/terraform/labs/12-serverless/main.tf)に対応。FileStore→S3Storeへの構成切替は必要で、無変更移行とはしない。[AWS.md](../AWS.md)と[移植契約](../PORTABILITY.md)を参照。今回は配備しない。

```mermaid
flowchart LR
    subgraph AWS["学習アカウント / ap-northeast-1"]
    U[ローカルCLI: Invoke] --> L[Lambda arm64: 1関数]
    L --> S[(非公開S3: input / output prefix)]
    L --> C[CloudWatch Logs: 1日保持]
    IAM[IAM最小権限role] -.-> L
    end
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as UI / CLI
    participant H as Handler
    participant S as ObjectStore
    participant L as TenantLimiter
    participant C as Cache
    participant T as Resize
    U->>H: tenant identity / input key / version
    H->>H: membership検証
    H->>L: quota確認
    alt quota超過
    L-->>H: 429相当
    H-->>U: 拒否
    else quota内
    L-->>H: 許可
    H->>C: tenant+hash+versionで検索
    C-->>H: hit / miss
    alt cache miss
    H->>S: Get(input)
    S-->>H: 最大1MB画像
    H->>T: decode・縮小
    T-->>H: thumbnail
    H->>S: Put(hash-version key)
    H->>C: 保存
    else cache hit
    C-->>H: tenant-scoped output key
    end
    H-->>U: tenant-scoped output key
    end
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. ローカル画面で合成PNG/JPEGを変換し、handler入口からtenant quota・cache・保存先まで追う。
2. 同じtenantの連続要求でquota超過が429相当となり、別tenantのquotaは独立していることを確認。handler/RIEを再起動するとquotaが初期化される制約も記録する。
3. 同一tenant・input hash・versionの再要求がcache hitになること、tenantを変えたcache keyが結果を共有しないことを確認する。input置換・削除とtransform version更新で古いcacheが使われず、破損画像・pixel上限超過・同一event再送で誤出力や追加成果物がないことも確認する。
4. AWS実機は行わず、AWS.mdの手順は将来の参考として読む。

## 9. 学習完了条件

変換と保存adapterの境界、warm processに依存しない契約を説明できる。上限検証・冪等出力が通る。local quotaがinstance単位である限界、cache keyのtenant分離・invalidaton、ローカル完了とAWS特性未確認を別に記録できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/12-serverless/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: UI/RIE停止。destroyで専用input/output/cache、quota state、生成ZIPを削除。AWSを使った場合はAWS.mdの削除・残存確認を追加。

## 11. 再現限界とAWS利用判断

cold start、実IAM、サービスの同時実行制限、自動伸縮、実課金はローカル未再現。AWS実行予定は置かず、ローカルで完了とする。クラウド特性を観察する場合だけの参考手順。[AWS.md](../AWS.md)に東京料金・最小構成・上限・撤収を記載。
