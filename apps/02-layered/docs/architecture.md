# 02の構成と境界

1プロセス・1SQLiteで、層は論理的な分類。01の単一配置と排他的な方式ではない。仕様は[design](../.kiro/specs/employee-directory/design.md)、関数を追う入口は[Code Tour](code-tour.md)。

## 02のレイヤードアーキテクチャ

閉じた3層（Closed Layered Architecture）として、上の層が直下の層を呼ぶ。矢印は要求時の呼出しで、結果・例外は同じ経路を逆向きに戻る。各層は同じNode.jsプロセス内にあり、層間の通信は関数呼出しである。

```mermaid
flowchart TB
    Browser["学習者のブラウザー<br/>社員一覧・登録／編集フォーム"]
    subgraph App["02 app container：Node.js の1プロセス"]
        direction TB
        subgraph Presentation["第1層：プレゼンテーション層／presentation"]
            P["app.ts：Hono route・middleware<br/>forms.ts：HTTP入力の分解<br/>sessions.ts：合成session・CSRF用token<br/>views.ts：HTML生成"]
        end
        subgraph Business["第2層：サービス層／service"]
            S["DirectoryService／directory.ts<br/>create・get・list・update・transition<br/>入力契約・editor権限・退職／削除状態・versionの判断"]
        end
        subgraph Persistence["第3層：リポジトリ層／repository"]
            R["DirectoryRepository／directory.ts<br/>membership・tenantの照合<br/>値バインドSQL・採番transaction・条件付きUPDATE<br/>database.ts：接続・migration・seed"]
        end
        P -->|"TenantContext ＋ 入力"| S
        S -->|"tenant付きの取得・保存"| R
    end
    Browser -->|"HTTP：127.0.0.1:18002 → 8080"| P
    R -->|"node:sqlite／同一プロセス内の同期API"| DB[("専用volumeのSQLite<br/>社員・membership・採番・schema履歴")]
    classDef presentation fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef business fill:#fef3c7,stroke:#b45309,color:#451a03
    classDef persistence fill:#dcfce7,stroke:#15803d,color:#052e16
    class P presentation
    class S business
    class R persistence
```

| 層・補助モジュール | 実装を読む入口 | 担当する判断・境界 |
|---|---|---|
| プレゼンテーション | [app.ts](../src/presentation/app.ts)のcreateApp・protection・registerWrites、[views.ts](../src/presentation/views.ts) | HTTPとHTMLへの変換、本文上限、session・Origin・CSRF。DBを直接呼ばない |
| サービス | [service/directory.ts](../src/service/directory.ts)のDirectoryService.update・transition | 状態遷移・編集権限・入力・古いversionの判定。HTTP応答やSQLは扱わない |
| リポジトリ | [repository/directory.ts](../src/repository/directory.ts)のauthorize・get・list・create・save | DB membership・tenant scope・値バインド・原子性。保存時にもversion／元状態を照合 |
| 共有契約 | [employee.ts](../src/contracts/employee.ts)、[errors.ts](../src/contracts/errors.ts) | TenantContext・Employee・Zod schema・AppErrorを各層が参照。呼出しを中継する第4層ではない |
| 組立て・運用 | [cmd/directory.ts](../src/cmd/directory.ts)のserve | 接続→repository→service→Hono appを構築。backup／restore／inspectはHTTPから呼べない運用入口 |

たとえば社員変更は、registerWrites → DirectoryService.update → DirectoryRepository.get／save → SQLiteと進む。退職者の部署変更ルールはservice、保存中の競合検出はrepository、エラーのHTTP表示はpresentationを読む。上位からrepositoryへ飛び越す実装や下位からHTTPを呼ぶ実装は、後述のESLintで拒否する。

cmdの初期化・運用経路、共有contractsへの型依存は、業務要求の3層の呼出しとは分けて次の図で示す。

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

appは02専用の通常bridgeを使い、hostへの公開先は127.0.0.1だけに固定する。internal-onlyではこのPCのDocker Engine 29.9.2で公開portが生成されないため採用しない。外向き通信の強制遮断は保証しない。devは通常networkなしで検査する。依存の取得は固定digestのimage buildで行い、`.env`/鍵/cache/実DBはcontextに含めない。devに渡すGit metadataはread-onlyで、home・Docker socket・認証情報は渡さない。UIレビューは既存MCPの一時browser contextと合成DBで行い、dev container自体をbrowserのVM隔離として扱わない。方針は最新AGENTS.md、証拠は[UI/UXレビュー](ui-ux-review.md)を参照する。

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
