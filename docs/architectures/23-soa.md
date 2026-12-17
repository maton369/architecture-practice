# 23 SOA：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度B。分類: 企業横断連携。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

企業の複数業務システムが共有するサービス契約と相互運用を中心に設計する。本教材はcanonical messageと変換adapterを学ぶ。ESBやSOAPの採用自体は定義ではない。

関連本番事例: Country Road GroupのBizTalkによる既存業務連携とAWSへの更新。新構成を純粋なSOAと断定せず、異形式の企業内連携の実例として参照する。

参考: [Richards/Ford 第13章（公開部分）](https://www.oreilly.com/library/view/fundamentals-of-software/9781492043447/ch13.html)、[Country Roadの企業内連携事例](https://aws.amazon.com/blogs/architecture/how-country-road-group-built-a-pattern-driven-integration-solution-on-aws/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

企業内受発注連携。購買側の品目コードと倉庫側のSKU/単位を翻訳する必要があり、共通契約とadapterの役割が現れる。

## 3. 設計上の特徴とコードの読み順

`purchasing.PlaceOrder`→`integration.ToCanonicalOrderV1`→`warehouse.ReserveSKU`。integration内の`ProductCodeMap`が変換規則、warehouseが在庫を所有。購買はpendingとrequest_idを保存し再送可能にする。

ソースの依存契約: purchasing→企業共通契約、integration→両システムの公開契約、warehouse内部型は外へ漏らさない。integrationに在庫ルールを移さない。共有canonical schemaが変更調整点になる。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

purchase orderとwarehouse reservationのCRUD相当、status/supplier/date/SKU検索・created/ID順pageを定義する。canonical requestとlocal webhookのtenant/recipientを検証し、retriesは同じoperation keyで重複予約を防ぐ。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 購買発注、連携結果。購買→倉庫への在庫引当と照会。企業発注番号一意、未知コードは明示エラー、二重送信で引当を増やさない。取引先API・請求・支払なし。

## 5. 技術・データ・実行環境

Go purchasing/integration/warehouseの3 app、購買/倉庫の専用SQLite、HTTP＋JSON。integrationは変換設定fixtureのみ。XML比較は追加課題、ESB製品なし。メモリ予算1.5GB、入口18023。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[購買画面] --> P[Purchasing]
    P --> PD[(購買DB)]
    P --> I[Integration / canonical contract]
    I --> W[Warehouse adapter / service]
    W --> WD[(倉庫DB)]
    M[品目対応表] --> I
```

AWS図は[Terraform root](../../infra/terraform/labs/23-soa/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            purchasing["EC2: purchasing"]
            purchasing --> disk_purchasing[("専用EBS: purchasing")]
            integration["EC2: integration"]
            warehouse["EC2: warehouse"]
            warehouse --> disk_warehouse[("専用EBS: warehouse")]
            purchasing -->|TCP 8080| integration
            integration -->|TCP 8080| warehouse
        end
    end
    SSM --> purchasing
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant P as Purchasing
    participant I as Integration
    participant W as Warehouse
    P->>P: pending / request_id保存
    P->>I: 企業発注DTO
    I->>I: code / unit変換
    I->>W: CanonicalOrderV1
    W->>W: request_idと在庫をTx更新
    W-->>I: 引当結果
    I-->>P: 企業応答DTO
    P->>P: 結果保存
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 購買コードBOX-1を倉庫SKU/数量へ変換し、各契約のJSONを比較する。
2. 未対応コード、warehouse停止、保存後の応答消失を試す。同じrequest_idで再送し二重引当なしを確認。
3. 購買の単位名を変更しintegration adapterだけの修正で倉庫内部を維持できるか確認する。

## 9. 学習完了条件

データ変換と業務ルールを分け、共有契約のversion変更の影響を説明できる。未対応コード拒否、再送の在庫整合性を確認できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/23-soa/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: 3 app個別停止。destroyで購買/倉庫DB削除。品目fixtureは保持。

## 11. 再現限界とAWS利用判断

全社ガバナンス・多数のlegacy protocol・巨大ESBの運用は再現しない。マイクロサービスと排他的な定義だとは教えない。AWS実行不要。
