# 06 マルチテナント Bridge：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度S。分類: テナント分離。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

共有と専用を組み合わせる分離モデル。本教材は共有アプリ・共有PGインスタンス・テナント専用schema/DBロールに限定する。schema分割だけがBridgeの唯一の定義ではない。

本番の混合分離例: KoreroPlatformsが一部資源を専用化。ただしメール資源の事例であり、教材のschema方式の本番実証ではない。schema方式の根拠は公式Guidance。

参考: [AWS Multi-Tenant Guidance](https://docs.aws.amazon.com/solutions/multi-tenant-architectures-on-aws/)、[AWSテナント分離](https://aws.amazon.com/blogs/security/security-practices-in-aws-multi-tenant-saas-environments/)、[KoreroPlatformsの混合分離事例](https://aws.amazon.com/blogs/mt/how-digispice-built-a-multi-tenant-saas-architecture-for-their-enterprise-customers-using-aws-organizations/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

顧客管理。2社の顧客テーブルを別schemaへ置き、1社だけの列追加とmigrationの手間を体験できる。

## 3. 設計上の特徴とコードの読み順

`tenant.ResolveMembership`→`routing.LookupTenantConfig`（固定allowlist）→`customers.Create/List`→`store.ForTenant`。`migrations.ApplyTenant`は管理用roleだけで順番に適用する。

ソースの依存契約: appからclient指定schemaを文字列結合しない。tenant contextからserver管理のpoolを選択。各roleは自社schemaのみUSAGE/DML、publicの権限と所有者roleの使用を除く。任意SET ROLEで他社へ切り替えられる共通roleは使わない。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

customer CRUD、name/status/created-date検索、name/ID順pageとtenant-scoped exportを明記する。tenant contextはallowlist lookup後に固定schema・DB role・connection poolへ結び付け、client値をschema名に使わない。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 顧客一覧・編集。顧客登録、メモ更新、CSV出力。顧客コードは各社内で一意、viewerは読取のみ。合成顧客だけを扱う。

## 5. 技術・データ・実行環境

Go＋pgx、PG1台。tenant_a/tenant_b schema、各社専用LOGIN roleと固定connection pool。共有app1個。メモリ予算1.5GB、入口18006。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[A/Bの画面] --> A[Session / Membership]
    A --> R[TenantConfig allowlist]
    R --> PA[pool A: role A]
    R --> PB[pool B: role B]
    PA --> SA[(PG schema A)]
    PB --> SB[(同じPG schema B)]
```

AWS図は[Terraform root](../../infra/terraform/labs/06-tenant-bridge/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            app["EC2: app"]
            postgres["EC2: postgres"]
            postgres --> disk_postgres[("専用EBS: postgres")]
            app -->|TCP 5432| postgres
        end
    end
    SSM --> app
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as 会社A
    participant R as TenantRouter
    participant P as A専用pool
    participant D as PG schema A
    U->>R: 顧客登録
    R->>R: Sessionから所属Aを確定
    R->>P: ForTenant(A)
    P->>D: role AでINSERT
    D-->>U: 自社顧客のみ
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. A/Bに同じ顧客コードを作り独立して保存されることを確認。
2. A roleからB schemaを直接SELECTして権限拒否を確認。A/B交互要求と例外後の再利用で別poolへ混入しないことを確認する。
3. Aだけに任意の顧客属性を追加してmigration差異を観察し、最終的に両社を同じversionへ揃える。

## 9. 学習完了条件

共通分離試験が全件合格し、DBrole単体でも他schemaへアクセス不可。migrationの適用履歴をテナント別に説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/06-tenant-bridge/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: app/db停止。destroyで共有PG volume削除。テナント単独削除は対象schemaとroleだけを管理操作で削除し、他社データ残存を確認する。

## 11. 再現限界とAWS利用判断

同一PG故障・CPU競合は両社に影響する。schema分離を専用DBインスタンスの隔離と同等に扱わない。AWS実行不要。
