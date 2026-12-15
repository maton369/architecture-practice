# 実装の依存・通信・保存

## ソースの依存

```mermaid
flowchart LR
    M[cmd/library] --> W[internal/web]
    M --> L[internal/library]
    M --> S[internal/store]
    W --> L
    W -->|画面DTO / health| S
    L --> S
```

storeからlibrary/web、libraryからwebへの依存は禁止。webはSQLを書きません。libraryはHTTPのform/cookieを知りません。storeのBook/Loanは最小の読取DTOとして直接使い、汎用port層は作りません。`make check`が実importを検査します。

## 実行時の通信

```mermaid
flowchart LR
    B[ブラウザー: localhost:18001] -->|HTTPフォーム| C[app container: 8080]
    subgraph ONE[単一Goバイナリ]
        H[web] -->|関数| L[蔵書CRUD / BorrowBook / ReturnBook]
        L -->|関数 / 同じTx| S[store]
    end
    C --> H
    S --> D[(SQLite /data/library.db)]
    D --> V[専用named volume]
```

Composeはlocalhostだけへbindし、nonroot、read-only root、capabilityなし、メモリ512MiB、CPU1、PID64の上限。DBのmountだけ書込可能。ヘルスチェックは同じバイナリのCLI。書込中のSQLは単一接続で順序付け、別接続でもimmediate Txと一意indexで整合性を守ります。

## 貸出のシーケンス

```mermaid
sequenceDiagram
    participant B as Browser
    participant H as web.borrow
    participant L as library.BorrowBook
    participant S as store / SQLite
    B->>H: POST book ID / CSRF cookie
    H->>H: sessionからActor確定
    H->>L: book ID / Actor
    L->>S: BEGIN IMMEDIATE
    L->>S: 存在確認・貸出INSERT
    alt 有効貸出なし
        S-->>L: loan ID
        L->>S: COMMIT
        L-->>H: owned Loan DTO
        H-->>B: 303 /loans/id
    else 貸出中
        S-->>L: ErrUnavailable
        L->>S: ROLLBACK
        H-->>B: 409
    end
```

AWSのEC2＋EBSへの対応図とTerraformは[01計画](https://github.com/maton369/architecture-practice/blob/main/docs/architectures/01-monolith.md)を参照。AWS配備は未実施。全体を移す場合も1バイナリと1DBという境界を保ちます。

## 削除と履歴保護のシーケンス

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as web.deleteBook
    participant L as library.DeleteBook
    participant S as store / SQLite
    B->>W: POST /books/id/delete + CSRF + confirm
    W->>W: 既存HTTP境界・ID・明示確認
    W->>L: ID / session Actor
    L->>L: CanManageBooks確認
    L->>S: BEGIN IMMEDIATE
    L->>S: DELETE WHERE id AND NOT EXISTS loans
    alt 履歴のない蔵書
        S-->>L: deleted ID
        L->>S: COMMIT
        W-->>B: 303 蔵書一覧
    else 貸出中または返却済み履歴あり
        S-->>L: ErrBookReferenced
        L->>S: ROLLBACK
        W-->>B: 409 履歴保持
    else 不存在
        S-->>L: ErrNotFound
        L->>S: ROLLBACK
        W-->>B: 404
    end
```

並行するBorrowBookもBEGIN IMMEDIATEを使います。先にDELETEがcommitすれば借りる本がなく404、先に貸出がcommitすればDELETEが409です。別接続でも両方の成功を許しません。title/authorの編集では貸出行を変更せず、現在の書誌名を貸出詳細にも表示します。

## データモデル

[ER図とschema文書](schema/README.md)は `make erd` で生成します。生成器は `store.Open` と同じmigration適用経路で一時SQLite DBを作り、`tbls`でschemaを読み取ります。図は手で編集せず、schema変更時はmigrationを更新してから再生成します。`make check` はコミット済みの生成物との差を検査します。

図はテーブル・列・外部キー関係を示します。CHECK制約、貸出中の行だけに適用される部分一意index、Txの競合制御などの詳細は、正本である[0001_library.sql](../internal/store/migrations/0001_library.sql)と本書のシーケンス説明を参照してください。
