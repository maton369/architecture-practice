# 16 バーティカルスライス：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度A。分類: 内部のコード構成。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

水平な技術層を最上位の単位にせず、ユースケースごとに入口・処理・データアクセスを縦にまとめ、変更の波及を抑える。

実務適用報告: Bogard本人の複数年のプロジェクト経験。本文では顧客名が公開されておらず、特定企業の導入事例としては扱わない。

参考: [BogardのVertical Slice](https://www.jimmybogard.com/vertical-slice-architecture/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

問い合わせ管理。作成・割当・解決という異なる変更単位をそれぞれのsliceへ閉じられる。

## 3. 設計上の特徴と将来の実装例（未実装）

将来の実装では、`features/create.Handle`、`features/assign.Handle`、`features/resolve.Handle`がそれぞれ入力からSQLまでを所有する想定。これらのファイルはまだ存在しない。`Resolve`は担当状態を条件付き更新で検査する。共通routerは振分けだけ。<!-- doc-refs: ignore -->

ソースの依存契約: router→各slice、slice→必要最小限の共通ID/DB接続。slice同士のhandler呼出しと巨大な共通TicketServiceは禁止。共有される業務不変条件はDB制約と明示した小さなdomain関数へ置く。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

ticket CRUDとstatus/assignee/subject/date検索・updated/ID順pageに、assign/resolve/reopenを加える。各sliceが入口から保存queryまでtenantを確認し、routerによる振分けだけを認可とみなさない。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 一覧、詳細。問い合わせ作成、担当割当、解決。担当者なしで解決不可、解決済み再解決は同じ結果。メール受信・通知・添付なし。

## 5. 技術・データ・実行環境

Go＋SQLite1 app。機能単位packageと機能ごとのSQL。メモリ予算0.75GB、入口18016。MediatR等は導入しない。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面] --> R[router]
    R --> C[create slice]
    R --> A[assign slice]
    R --> F[resolve slice]
    C --> D[(SQLite)]
    A --> D
    F --> D
```

AWS図は[Terraform root](../../infra/terraform/labs/16-vertical-slice/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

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
    participant U as 詳細画面
    participant R as Router
    participant S as Resolve slice
    participant D as SQLite
    U->>R: 解決command
    R->>S: Handle
    S->>D: 担当者あり・未解決を条件にUPDATE
    D-->>S: 更新件数
    S-->>U: 解決状態 / 拒否
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 作成→割当→解決を操作し、sliceごとに読めるファイル群を確認。
2. 未割当解決と同時状態更新を試し、条件更新とエラー処理で整合性を確認する。
3. 解決時に解決理由を必須化し、主にresolve sliceへ変更が集中するかを02の水平構成と比較する。

## 9. 学習完了条件

ユースケースの入口からSQLまで1sliceで辿れる。解決前提を守り、共有コードを減らす代償（少量の重複）を説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/16-vertical-slice/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: app停止、SQLite volume削除。

## 11. 再現限界とAWS利用判断

複数チームの独立性を実証しない。共通DBでのschema変更影響は消えない。AWS実行不要。
