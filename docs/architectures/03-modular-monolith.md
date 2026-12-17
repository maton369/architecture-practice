# 03 モジュラーモノリス：個別学習計画

品質目標: **Tier 1**（実装・ローカル技術検証済み、本人の確認を含む総合完了は未達）。[共通の完了基準Q01〜Q10](../QUALITY_TIER1.md)を適用。

元優先度S。分類: 配置・分割／内部境界。[全体計画](../PLAN.md)の順に進める。実コードの読む順番は[Code Tour](../../apps/03-modular-monolith/docs/code-tour.md)、実施済みと未確認は[品質記録](../../apps/03-modular-monolith/docs/quality.md)を正とする。共通仕様は[COMMON.md](../COMMON.md)。2026-12-17に[業務要件（その後Rustを選択）](../../apps/03-modular-monolith/.kiro/specs/commerce/requirements.md)を承認済み。設計・実装順序も承認済み。現在の詳細は[設計](../../apps/03-modular-monolith/.kiro/specs/commerce/design.md)と[実装](../../apps/03-modular-monolith/README.md)へ対応する。

## 1. 定義・分類・採用例・参考資料

1つの配置単位の内側を業務モジュールへ分割し、公開契約だけで連携する。単なるフォルダー分割と区別する。

本番採用報告: Shopifyのモノリスのコンポーネント化。記事では境界強化の途中である点も説明されている。

参考: [Shopifyのモジュール化](https://shopify.engineering/shopify-monolith)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

ECサイト。商品・在庫・注文という異なる責務と、注文時の原子性を小さく観察できる。

## 3. 設計上の特徴とコードの読み順

`application.place_order`→`catalog::Api`→`inventory::Api`→`orders::Api`の順に呼ぶ。applicationのprivate uowがTxを所有し、注文保存と在庫減算を同時commitする。各crateのprivate storeにSQLを隠す。

ソースの依存契約: applicationは公開APIにだけ依存。ordersからinventory::storeやinventoryのテーブルへ直接アクセス禁止。同じTxに束縛したApiをScope経由で渡し、raw SQL実行口を公開しない。全機能共通のentityライブラリは作らない。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

product・orderのCRUD相当と、商品名/category/在庫状態の検索、price/ID順pageを追加する。注文はcancel等の状態操作で履歴を保護し、在庫予約をdomain operationとする。tenantはmodule API入力で要求し、全moduleのrepository query・複合keyに適用する。[共通契約](../COMMON.md)と[対応表](../CAPABILITIES.md)に従う。

業務画面2種類: 商品/注文の一覧を切り替える管理画面・注文詳細。商品1個の注文、在庫表示。金額は整数円、在庫は負にしない、同じ注文キーで二重注文しない。カート・支払・配送・クーポンは省く。

## 5. 技術・データ・実行環境

Rust＋Axum＋rusqlite＋SQLite。1バイナリ、モジュール別テーブル、同一DB Tx。メモリ予算0.75GB、入口18003。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面] --> C[application / uow]
    C --> O[orders Public]
    C --> I[inventory Public]
    C --> P[catalog Public]
    O --> DB[(単一SQLite)]
    I --> DB
    P --> DB
```

AWS図は[Terraform root](../../infra/terraform/labs/03-modular-monolith/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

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
    participant C as Checkout
    participant P as Catalog
    participant I as Inventory
    participant O as Orders
    participant D as SQLite
    C->>D: BEGIN
    C->>P: FindPrice
    C->>I: Reserve(tx, qty)
    I->>D: 条件付き在庫減算
    C->>O: Create(tx, price)
    O->>D: INSERT
    C->>D: COMMIT
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 1件注文し、公開APIとTxの共有範囲を追う。
2. 在庫減算後・注文保存前に失敗を入れ、両方rollbackすることを確認。直接private store importを一時追加して依存検査が落ちることを見る。
3. 在庫に予約期限を足す。公開契約の変更と、注文内部に漏らさず済む変更を区別する。

## 9. 学習完了条件

公開境界をコードで指摘できる。二重注文なし、在庫不足拒否、失敗時に部分保存なし。モジュールは独立deployできないと説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

`apps/03-modular-monolith/` で `make setup` → `make build` → `make init-auth` → `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。Docker内の実行と専用volumeを使い、通常passwordはTTYで本人が設定する。

固有の対象: app停止で全モジュール停止。専用SQLite volume削除。

## 11. 再現限界とAWS利用判断

複数チームの並行開発効果は再現しない。DBを複数にしてマイクロサービス化する追加は行わない。AWS実行不要。
