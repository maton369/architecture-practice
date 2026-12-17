# 03の実装構成

2026-12-17。業務要件・設計/実装順序は承認済み。その後ユーザー選択によりRust＋Axum＋rusqliteへ変更した。構成図はRust実装に対応する。ローカルのruntime起動・healthと実DB/API/HTTPを検証した。実施範囲は[品質記録](quality.md)を参照。AWS図は未配備の参照構成。詳細は[design](../.kiro/specs/commerce/design.md)と[ADR](adr/)を参照する。

## 実行単位とデータ所有

```mermaid
flowchart LR
    Browser[ブラウザー] -->|HTTP localhost:18003| Web
    subgraph App[単一Rust app]
        Web[Axum / Askama / HTTP] --> Auth[identity / login]
        Web --> C[application / private uow]
        C --> P[catalog 公開API]
        C --> I[inventory 公開API]
        C --> O[orders 公開API]
    end
    Auth --> ADB[(認証の所有テーブル)]
    P --> PDB[(商品の所有テーブル)]
    I --> IDB[(在庫の所有テーブル)]
    O --> ODB[(注文の所有テーブル)]
    subgraph Disk[単一SQLite / 03専用volume]
        ADB
        PDB
        IDB
        ODB
    end
```

図の4つのテーブル群は同じDBファイルにある。業務mod間はHTTP通信せず、プロセス内で同期呼出しする。uowの同じTxで注文/在庫を確定する。Authのsessionは上限付きメモリにあり、restart/restore後はログインし直す。

## ソース依存と公開境界

```mermaid
flowchart TB
    Cmd[web/src/main.rs / 組立て] -.-> Web[web]
    Cmd -.-> C[application]
    Web --> Auth[identity 公開API]
    Web --> C
    C --> U[uow / Scoped公開API]
    U --> P[catalog]
    U --> I[inventory]
    U --> O[orders]
    P --> Auth
    I --> Auth
    O --> Auth
    P --> PI[catalog内部]
    I --> II[inventory内部]
    O --> OI[orders内部]
```

矢印はcrate依存の許可方向。内部storeはprivate moduleであり、別crateから参照できない。orders→inventory::store、application→任意SQL、web handler→SQL実行口を許可しない。identityのActorは身元/認可の小さい契約で、商品・注文のentityは含めない。authの内部SQLへ業務moduleが直接アクセスしない。

## ログインと業務の処理経路

```mermaid
sequenceDiagram
    participant B as ブラウザー
    participant W as HTTP
    participant A as Identity
    participant D as 認証テーブル
    participant C as Commerce / module
    B->>W: GET login / 未認証sessionとCSRF
    B->>W: POST username/password + Origin/CSRF
    W->>A: 入力・試行上限後に検証
    A->>D: 自社所属とsalt/hash取得
    A->>A: Argon2id比較 / 未知userもdummy検証
    A-->>W: 成功時にsession IDとCSRFを回転
    W-->>B: HttpOnly cookie / 303
    B->>W: Cookie付き業務要求
    W->>A: session・membership確認
    A-->>W: Actor
    W->>C: Actorと検証済み入力
    C->>C: role/tenantと業務整合性を再検査
    C-->>B: 自店舗の結果だけ
    B->>W: POST logout + Origin/CSRF
    W->>A: sessionと旧Actorを失効
```

図はpasswordを内部moduleやworkerへ配る設計ではない。session/hash/password/CSRFの実値を図やログへ載せない。実HTTPは自動試験、実browserの操作/UXと限界は[レビュー記録](ui-ux-review.md)へ残した。

## AWSの参照配置

```mermaid
flowchart LR
    PC[学習者PC / ブラウザー] --> SSM[SSMポート転送]
    subgraph AWS[ap-northeast-1 / 学習用VPC / 単一AZ]
        SSM --> EC2[単一EC2 / 同じRust app / local login]
        EC2 --> EBS[(専用EBS / SQLite / 認証hash)]
    end
```

[既存03 Terraform](../../../infra/terraform/labs/03-modular-monolith/main.tf)と対応する参照で、AWS作成・配備は行わない。Cognito/RDS/外部IdPを追加しない。SSMによるlocalhost接続と一般公開HTTPSの認証・運用を同一視せず、将来公開時はTier/認証を再検討する。

## 実schema

[migrationから生成するER](schema/erd.md)と[DDL](schema/ddl.sql)。生成物の同期はmake erd-checkで確認する。
