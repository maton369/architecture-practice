# 02の構成と境界

1プロセス・1SQLiteで、層は論理的な分類。01の単一配置と排他的な方式ではない。仕様は[design](../.kiro/specs/employee-directory/design.md)、関数を追う入口は[Code Tour](code-tour.md)。

## ソースの依存

```mermaid
flowchart TD
    Cmd[cmd 組立てと運用] --> P[presentation HonoとHTML]
    Cmd --> S[service 業務判断]
    Cmd --> R[repository 具体SQLite]
    P --> S
    S --> R
    P --> C[contracts 型とZod]
    S --> C
    R --> C
```

ESLintでpresentationのSQL/repository直接importと、repositoryからservice/HTTPへの逆依存を拒否する。serviceは具体DirectoryRepository型を参照し、domain portやinterfaceへ依存を逆転させない。TypeScriptのtype importはJSに残らないが、設計上の型依存には含む。

## ローカルの通信・データ

```mermaid
flowchart LR
    U[学習者の手動ブラウザー] -->|127.0.0.1:18002| A[app container 非root Node:8080]
    A --> DB[(02専用volume SQLite)]
    D[一時dev container 型 lint test ER secret scan] --> T[(試験ごとの一時SQLite)]
```

appは02専用の通常bridgeを使い、hostへの公開先は127.0.0.1だけに固定する。internal-onlyではこのPCのDocker Engine 29.9.2で公開portが生成されないため採用しない。外向き通信の強制遮断は保証しない。devは通常networkなしで検査する。依存の取得は固定digestのimage buildで行い、`.env`/鍵/cache/実DBはcontextに含めない。devに渡すGit metadataはread-onlyで、home・Docker socket・認証情報は渡さない。ブラウザー用の隔離VMとは別物であり、このcontainerでホストのbrowser自動操作を許可しない。

## 更新シーケンス

```mermaid
sequenceDiagram
    participant B as ブラウザー
    participant H as Hono
    participant S as DirectoryService
    participant R as DirectoryRepository
    participant D as SQLite
    B->>H: GET 自社社員
    H->>S: get(TenantContext, localId)
    S->>R: tenant付きSELECT
    R->>D: membershipと社員を取得
    D-->>R: 自社社員とversion
    R-->>S: Employee
    S-->>H: Employee
    H-->>B: versionを含む編集画面
    B->>H: POST csrf + 読んだversion
    H->>H: 上限 / session / Origin / CSRF
    H->>S: update(context, id, 検証対象input)
    S->>R: get(context, id)
    R-->>S: 現在の状態とversion
    S->>S: role / 入力 / 退職状態 / version
    alt 業務条件違反や古いversion
        S-->>H: AppError 409
        H-->>B: 409 / 変更なし
    else 事前条件を満たす
        S->>R: save(context, before, next)
        R->>D: tenant + id + version + 元状態でUPDATE
        alt 一致した1行
            D-->>R: RETURNING version+1
            R-->>S: Employee
            S-->>H: Employee
            H-->>B: 303 編集画面へ
        else 読取後に別の更新が確定
            D-->>R: 更新0行
            R-->>S: AppError 409
            S-->>H: AppError 409
            H-->>B: 409 / 変更なし
        end
    end
```

serviceの事前判断だけでなく、保存SQLのWHEREが途中の更新を検出する。登録はBEGIN IMMEDIATE内でmembership、番号重複、tenant内採番、INSERTを行う。保存失敗は成功redirectにせず503とし、内部SQL/入力を応答やログへ出さない。

## データ・AWS参照

[ER図と実DDL](schema/erd.md)はmigrationから生成し、`make check`で同期を検査する。tenant/local IDの複合PK、tenant/社員番号のUNIQUE、membershipのFK、状態/versionのCHECKを直接読む。

```mermaid
flowchart LR
    PC[学習者PC] --> SSM[SSM ポート転送]
    subgraph AWS[ap-northeast-1 教材専用VPC 単一AZ]
        SSM --> EC2[arm64 EC2 app host]
        EC2 --> N[同じNodeコンテナ]
        N --> EBS[(専用EBS SQLite)]
    end
```

既存の[02 Terraform root](../../../infra/terraform/labs/02-layered/main.tf)にapp host/data diskを対応させる参照図。GoからNodeへの変更でEC2/EBSの個数は変えない。AMI準備・image配備・EBSのmount・SSMでの実操作は未実施。RDS/Lambdaへ自動置換せず、AWS資源も作成しない。費用/削除/移植の共通条件は[AWS](../../../docs/AWS.md)・[PORTABILITY](../../../docs/PORTABILITY.md)。

networkの根拠: [Docker Compose networking](https://docs.docker.com/compose/how-tos/networking)、[Desktopのport公開](https://docs.docker.com/desktop/features/networking/)。host疎通はcontainer内healthとは別にmake smokeで検査する。
