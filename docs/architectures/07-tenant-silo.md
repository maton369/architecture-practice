# 07 マルチテナント Silo：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度S。分類: テナント分離。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

テナント専用のアプリ実行・保存資源を割り当てる。本教材は共有の入口以外をテナントごとに分ける。同じバイナリの設定違いで運営する。

本番採用報告: Bluxは初期にテナント専用ECSクラスタを利用。今回のCompose隔離がAWSアカウント分離と同等という意味ではない。

参考: [AWS Multi-Tenant Guidance](https://docs.aws.amazon.com/solutions/multi-tenant-architectures-on-aws/)、[AWSテナント分離](https://aws.amazon.com/blogs/security/security-practices-in-aws-multi-tenant-saas-environments/)、[BluxのSilo／Pool採用事例](https://aws.amazon.com/blogs/apn/aws-saas-architecture-patterns-implementation-on-amazon-eks-blux-a-korean-startup/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

契約書管理。会社別の専用ファイル領域とDBを対応させることで、データだけでなく配置・更新の増加を体験できる。

## 3. 設計上の特徴とコードの読み順

`edge.ResolveSession`→`edge.RouteTenant`→`contract.RequireTenant`→`contracts.AppendRevision`。各appは起動時の固定tenant_idとセッションの所属が一致することを確認する。版番号はDBの一意制約とexpected versionで競合検知。fileは一時保存からrename後にDB参照をcommitし、未参照fileを回復時に清掃して未完成版を公開しない。

ソースの依存契約: proxyだけ両社へ到達可能。app AへBのDB・volumeをmountしない。app A/B間通信禁止。共有入口での誤routingもapp側照合で拒否。専用資源があっても認可は省かない。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

contract metadataのcreate/read/update/archive/restoreとrevision参照、title/status/date検索、updated/ID順pageを追加する。tenantはserver-side identityから専用app/DB/fileへroutingし、他tenantへのfallbackを禁止する。revision本文は上書きしない。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 契約書一覧、本文・版。架空テキストの登録・改訂・閲覧。既存版は上書きしない。自社editorだけ更新。電子署名・PDF・法的効力は対象外。

## 5. 技術・データ・実行環境

Go appをA/B各1、SQLiteとファイルvolumeも各専用。入口proxy1個、tenant別network、実行UIDを分ける。メモリ予算1.5GB、入口18007。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[A/B] --> E[認証・入口router]
    E --> A[専用app A]
    E --> B[専用app B]
    A --> DA[(SQLite A / files A)]
    B --> DB[(SQLite B / files B)]
```

AWS図は[Terraform root](../../infra/terraform/labs/07-tenant-silo/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            edge["EC2: edge"]
            tenant_a["EC2: tenant-a"]
            tenant_a --> disk_tenant_a[("専用EBS: tenant-a")]
            tenant_b["EC2: tenant-b"]
            tenant_b --> disk_tenant_b[("専用EBS: tenant-b")]
            edge -->|TCP 8080| tenant_a
            edge -->|TCP 8080| tenant_b
        end
    end
    SSM --> edge
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as 会社A
    participant E as Edge
    participant A as Silo A
    participant D as A DB / files
    U->>E: 改訂保存
    E->>A: 署名済み所属context
    A->>A: 固定tenant=Aと照合
    A->>D: 新版を保存
    D-->>U: 版番号
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. A/Bの契約を登録し、mount一覧とDBを照合。TENANCY.mdの分離試験を実施。
2. app-aだけ停止してBの閲覧・改訂が継続すること、A要求のBへの誤転送が拒否されることを確認。
3. Aだけ新版に更新してschemaを移行。Bを旧版で維持できる一方、更新対象が増えることを記録する。

## 9. 学習完了条件

他社DB/fileがmountされていないことと認可拒否の両方を示す。A停止でB成功、版の上書き0件。専用環境でも共有入口故障は共通影響と説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/07-tenant-silo/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: app-a/app-b個別停止。A専用volumeだけを削除してBが残ることを確認し、最後にproject destroyで全撤収。

## 11. 再現限界とAWS利用判断

コンテナは同一カーネル・Docker VMを共有し、強いセキュリティ隔離や別AZ障害耐性を証明しない。AWS参照図も同一アカウント。専用アカウント化は対象外。
