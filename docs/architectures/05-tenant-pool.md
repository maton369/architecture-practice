# 05 マルチテナント Pool：個別学習計画

品質目標: **Tier 1**（事業仮説/技術案を整理、アプリは未実装・未達）。[共通の完了基準Q01〜Q10](../QUALITY_TIER1.md)を適用。

元優先度S。分類: テナント分離。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

アプリ・DB・テーブルを複数テナントが共有し、行のtenant_idと認可で論理分離する。実DBのRLSも使う。2026-12-18のstack非重複指定により、旧PostgreSQL案からCockroachDBへの変更を検討する。条件は[ADR](../../apps/05-tenant-pool/docs/adr/0001-distinct-stack.md)。

本番採用報告: Bluxの共有資源モデル。企業事例のEKSは教材に導入しない。公式Guidanceは本教材の行分離の直接参考。

参考: [AWS Multi-Tenant Guidance](https://docs.aws.amazon.com/solutions/multi-tenant-architectures-on-aws/)、[AWSテナント分離](https://aws.amazon.com/blogs/security/security-practices-in-aws-multi-tenant-saas-environments/)、[BluxのSilo／Pool採用事例](https://aws.amazon.com/blogs/apn/aws-saas-architecture-patterns-implementation-on-amazon-eks-blux-a-korean-startup/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

プロジェクト管理。5〜10人のWeb制作会社向け「制作案件ノート」を学習用の仮説とする。[事業面の13図と採算](../../apps/05-tenant-pool/docs/discovery/README.md)は実需要の検証ではない。2社に同じproject_idをseedすると、一覧・詳細・更新・CSV出力の条件漏れを観察しやすい。

## 3. 設計上の特徴とコードの読み順

予定の呼び出しは`SessionResolver.Resolve`→`Membership.Require`→`Projects.List/CompleteTask`→`TenantTransaction.RunAsync`。Tx内でmembership由来のtenant contextを設定し、RLS下でSQLを実行する。session設定の具体APIとpool返却時の挙動は採用版で実検証して確定する。

ソースの依存契約: handlerは認証済みTenantContextを渡し、repositoryはcontextなしでは呼べないAPIにする。DBロールはowner/superuser/BYPASSRLS不可、FORCE RLS。PK/FKと一意制約にtenant_idを含める。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

project/taskのCRUD、title/status/assignee検索、updated/ID順pageとCSV exportを明記する。全query・関連keyにtenantを含め、RLSとアプリ認可を併用する。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)の他教材共通要件も適用。

画面2枚: プロジェクト一覧、タスク詳細。タスク作成・完了・CSV出力。閲覧者は更新不可、別社データは取得も存在確認も不可。共通分離試験を必須実施。

## 5. 技術・データ・実行環境

候補はC#/.NET 10 LTS＋ASP.NET Core Razor Pages＋Npgsql、CockroachDB single-node・共有schema、app1個。新指示により旧Go＋pgx/PostgreSQL案を置換する。Docker/ComposeとHTML/CSSは共通の必須手段として継承。runtimeの仮予算は約2.5GiB、開発toolは別1.5GiB、入口18005。ARM64 image/RLS/pool/メモリは未実測で、確認条件を満たしてから確定する。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[会社A/Bの画面] --> S[サーバー側Session]
    S --> A[Membership認可]
    A --> T[TenantTransaction]
    T --> DB[(共有DB: 実RLS / tenant_id)]
```

AWS図は[Terraform root](../../infra/terraform/labs/05-tenant-pool/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

下図の`postgres`とTCP5432は旧参照定義の論理名/接続契約。TerraformはDB製品をinstallしない。新DBの採用確定時にnode名/SQL port/移植手順を同期し、この旧名をPostgreSQL server採用と読み替えない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            app["EC2: app"]
            postgres["EC2: postgres / 旧logical ID・DB製品は採用前"]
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
    participant H as Auth / Handler
    participant T as TenantTransaction
    participant D as 共有RLS DB
    U->>H: Bのtask IDで更新
    H->>T: 認証済みtenant A
    T->>D: BEGIN・Tx内tenant context=A
    T->>D: tenant条件付きUPDATE
    D-->>T: RLSで対象0件
    T-->>H: not found
    H-->>U: 404
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. A/Bへ同じIDをseedし各社の一覧・完了・CSVが自社だけになることを確認。
2. TENANCY.mdの全試験を実施。repositoryのtenant条件を意図的に外しても実DBロールのRLSで越境できないことを別試験で確認する。
3. タスクに担当者を追加し、FK・検索・CSVにtenant境界が維持されるよう変更する。

## 9. 学習完了条件

分離試験が全件合格。非特権ロールでRLS拒否を示し、接続再利用でtenant設定が漏れない。RLSだけでアプリの認可が不要にはならないと説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/05-tenant-pool/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: app/db停止。共有DB volume削除で両テナントの教材データを消す。テナント単独削除SQLはtenant条件と関連FKを確認する別操作。CockroachDB固有のbackup/restoreとimage rollbackは採用版で確認し、pg_dumpのデータ復元を流用しない。

## 11. 再現限界とAWS利用判断

本物のIAMによる分離は再現しない。RLSと認可は実DBで再現する。noisy neighborは小さいクエリ遅延だけで、規模効果の測定はしない。AWS実行不要。
