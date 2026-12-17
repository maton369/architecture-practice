# 15 オニオン：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度A。分類: 内部のコード構成。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

中心のdomain modelを外周のapplication・interface実装・インフラから独立させる同心円の依存構造。クリーン／ヘキサゴナルと原則が大きく重なる。

原著者が実働例として示したCodeCampServer。公開アプリの適用例であり、現在の企業本番稼働までは確認していない。

参考: [PalermoのOnion原典](https://jeffreypalermo.com/2008/07/the-onion-architecture-part-1/)、[PalermoのCodeCampServer紹介](https://jeffreypalermo.com/2008/07/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

保険料計算。架空の商品・年齢区分・特約という純粋な計算を中心に置き、domain modelの重要性を体験する。実際の保険制度は模倣しない。

## 3. 設計上の特徴とコードの読み順

`http.Quote`→`application.Quote`→`domain.Policy.Quote`。`domain.RateCatalog`をJSON adapterが実装。domainのMoney/AgeBand/Riderが計算規則を所有する。

ソースの依存契約: json adapter→domainのcatalog契約、application→domain。domainからHTTP・file IO・applicationをimportしない。13/14との差は層名の必然性ではなくdomain中心の計算モデルとして観察する。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

quoteの作成・参照・改訂・取消とage/rider/status検索・created/ID順pageを定義する。quote snapshotはtenant-scopedなJSON fileへ永続化し、料金表はversion付き共有read-only fixtureとする。計算後の変更は旧snapshotを上書きせず新versionとして保存する。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面1枚: 見積入力と内訳。合成年齢18〜80、架空の基本料＋特約、整数円。対象年齢外は拒否、計算versionを記録。契約・引受審査・法令判断は扱わない。

## 5. 技術・データ・実行環境

Go標準HTTP/HTML、料金表とtenant-scoped quote snapshotはversion付きJSON file。DBや追加packageを使わず、生成物は個別削除可能な`.data/`へ保存する。メモリ予算0.5GB、入口18015。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面] --> H[HTTP adapter]
    H --> A[Application Quote]
    A --> D[Policy / Money / AgeBand]
    D --> P[RateCatalog port]
    P --> J[JSON catalog adapter]
    J --> F[(version付き共有料金表)]
    A --> Q[QuoteStore port]
    Q --> S[tenant-scoped JSON snapshot adapter]
    S --> QS[(生成quote snapshots / .data)]
```

AWS図は[Terraform root](../../infra/terraform/labs/15-onion/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            app["EC2: app"]
        end
    end
    SSM --> app
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant H as HTTP
    participant A as Application
    participant D as Policy
    participant R as RateCatalog
    participant Q as QuoteStore
    H->>A: TenantContext・年齢・特約
    A->>D: Quote
    D->>R: version指定で料率取得
    R-->>D: 純粋データ
    D-->>A: 金額・内訳
    A->>Q: tenant付きsnapshotを保存
    Q-->>A: quote ID / version
    A-->>H: 見積
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 2つの年齢区分と特約で見積し、domainだけの計算表と一致させる。
2. 対象外年齢と料金表version欠落を拒否。JSON破損でも不正な金額で成功させない。
3. 架空の特約を1つ追加し、domainテストと料金表を変更。13/14にも同じ設計が可能なことを比較表へ書く。

## 9. 学習完了条件

domainが外部技術へ依存せず、境界年齢と整数円の計算が一致する。3方式に排他的な違いがあると誤解せず、重複と強調点を説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/15-onion/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: app停止。destroyで`.data/`内の生成quote snapshotsとbuild成果物を削除し、version付き料金表fixtureは保持。

## 11. 再現限界とAWS利用判断

複雑な実商品の保険計算を再現しない。長期保守効果は単発演習で立証できない。AWS実行不要。
