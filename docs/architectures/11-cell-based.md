# 11 セルベース：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度S。分類: 障害・負荷の分割。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

能力を上限付きの独立スタックに複製し、利用者をセルへ割り当てて障害半径を限定する。各セルに複数テナントを入れ、共通DBをデータ経路に置かない。

本番採用報告: Slackのcellular architecture。SlackのAZ単位の設計と、教材のtenant割当2セルは粒度が異なる。

参考: [AWSのセル定義](https://docs.aws.amazon.com/wellarchitected/latest/reducing-scope-of-impact-with-cell-based-architecture/what-is-a-cell-based-architecture.html)、[Slackのセル移行](https://slack.engineering/slacks-migration-to-a-cellular-architecture/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

法人向けチャット。企業別の会話をセルへ配置し、一部企業だけの停止を画面で確認できる。

## 3. 設計上の特徴とコードの読み順

`router.ResolveTenant`→`routing.LookupCell`→`chat.PostMessage`→`cell.WithTenantTx`。割当は起動時にloadし、管理処理停止でも既存routingを継続。各cellは受入tenant一覧も照合する。

ソースの依存契約: routerは認証contextと割当表に依存し業務ロジックを持たない。セル間通信・DB共有は禁止。移動時は旧セル書込停止→export/import→件数照合→割当切替の手動手順。自動live migrationは作らない。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

room/member管理のCRUD、message history read、postとtombstone、room/author/date検索・created/message ID順pageを定義する。routerがtenantをcellへ割当て、各cellも受入tenantとrowを照合する。セル内のpool分離を省略しない。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: チャット（手動更新）、割当・セル状態。合成4社を各セル2社。投稿・履歴。tenant/roomの所属確認、message_idで二重投稿防止。リアルタイム配信・添付・社間DMは省く。

## 5. 技術・データ・実行環境

Go router1、cell-a/b各1、専用SQLite各1、静的割当JSON。セル内はtenant_idによるPool分離。メモリ予算1.5GB、入口18011。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[4社の画面] --> R[薄いrouter / Session]
    M[割当JSONの読み込み] -.-> R
    R --> A[Cell A: 2社]
    R --> B[Cell B: 2社]
    A --> DA[(DB A)]
    B --> DB[(DB B)]
```

AWS図は[Terraform root](../../infra/terraform/labs/11-cell-based/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            router["EC2: router"]
            router --> disk_router[("専用EBS: router")]
            cell_a["EC2: cell-a"]
            cell_a --> disk_cell_a[("専用EBS: cell-a")]
            cell_b["EC2: cell-b"]
            cell_b --> disk_cell_b[("専用EBS: cell-b")]
            router -->|TCP 8080| cell_a
            router -->|TCP 8080| cell_b
        end
    end
    SSM --> router
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as tenant A1
    participant R as Router
    participant C as Cell A
    participant D as DB A
    U->>R: 投稿
    R->>R: tenantを認証・割当cache参照
    R->>C: A1 context / room
    C->>C: 受入tenant・room所属を照合
    C->>D: messageと冪等キー保存
    D-->>U: 投稿結果
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 4社で投稿しtenant→cell→DBを表にする。同一セルの別社アクセスもTENANCY.mdで拒否確認する。
2. cell-a停止でAの2社だけが失敗しBの2社が投稿継続。router停止は全社へ影響することも記録する。
3. テナント1社を停止付きでBへ移動。旧セルは以後拒否し、履歴と冪等キーが新セルへ移ることを照合する。

## 9. 学習完了条件

セルとSiloの違いを説明できる。A停止時のB成功、セル内越境拒否、誤routing拒否、移動後の二重書込なしを示す。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/11-cell-based/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: cell-a/cell-b/router個別停止。destroyで2セルDBと生成した割当cacheを削除。静的seed割当は教材として保持。

## 11. 再現限界とAWS利用判断

単一Macのカーネル故障・電源故障は全セルに影響。AZ隔離・大規模容量上限・独立デプロイ基盤は未再現。可用性SLAを主張しない。AWS実行不要。
