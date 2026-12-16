# 01 モノリス：個別学習計画

品質目標: **Tier 1**（実装・技術検証済み。本人の操作と理解確認が残り総合未完了）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度S。分類: 配置・分割。[全体計画](../PLAN.md)の順に進める。実コードと教材は[01 README](../../apps/01-monolith/README.md)、判定証拠は[quality.md](../../apps/01-monolith/docs/quality.md)。関数名・パスは実装に合わせて更新した。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

主要機能を1つのアプリとしてまとめてビルド・配置する。無構造であることは定義に含めない。

本番採用報告: GitHub.comのRailsモノリス（記事時点）。GitHub全サービスが単一プロセスという意味ではない。

参考: [GitHubのRailsモノリス](https://github.blog/engineering/architecture-optimization/building-github-with-ruby-and-rails/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

図書館管理。蔵書CRUDと1冊の貸出・返却で、単一Txと一括配置を確認できる。指定ドメインを維持。

## 3. 設計上の特徴とコードの読み順

`apps/01-monolith/cmd/library/main.go`が組立て。`web.borrow`→`library.BorrowBook`が貸出可否とTxを管理→`store.InsertLoan`がSQL保存。`library.ReturnBook`は有効貸出を閉じる。

ソースの依存契約: HTTP→library→storeの直接依存を許す。単一バイナリ・単一migration。モジュール強制境界はまだ設けないが循環importは作らない。

## 4. 最小画面・機能・業務ルール

主資源のcreate/read/update/delete相当、search/filter/sort/page、validation・error・persistenceは[共通契約](../COMMON.md)に従い、蔵書・貸出の項目とdomain operationは[対応表](../CAPABILITIES.md)に記す。テナント対応は今回の計画追加であり、現行01にはない。2026-12-16のユーザー指示で01は簡素な基準教材として維持し、追加tenant要件の対象外とする。

画面3枚: 蔵書一覧（登録フォーム含む）、蔵書詳細・編集・削除確認、貸出詳細。蔵書CRUDと貸出・返却。1冊の有効貸出は最大1件、返却済みの再返却は状態を変えない。貸出履歴のある蔵書は削除不可。共有蔵書の更新は合成利用者A/Bのみ、貸出の参照・返却は所有者のみ。利用者管理・予約・延滞料金は作らない。

## 5. 技術・データ・実行環境

Go（net/http、html/template、database/sql、modernc.org/sqlite）、SQLite1ファイル、appコンテナ1個。メモリ予算0.5GB、入口18001。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[ブラウザー] --> H[HTTP handler]
    H --> B[蔵書CRUD / BorrowBook / ReturnBook]
    B --> S[SQL store]
    S --> DB[(SQLite: books / loans)]
```

AWS図は[Terraform root](../../infra/terraform/labs/01-monolith/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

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
    participant U as 画面
    participant H as HTTP
    participant B as BorrowBook
    participant D as SQLite
    U->>H: POST 貸出
    H->>B: book_id / member_id
    B->>D: BEGIN・条件確認・貸出INSERT
    D-->>B: COMMIT（一意制約）
    B-->>H: 貸出結果
    H-->>U: 詳細へ遷移
```

## 8. 体験手順

tenant境界演習G01〜G06は[TENANCY.md](../TENANCY.md)で参照するが、01は2026-12-16指示の例外として未実施・対象外と記録する。既存の所有者/role認可の演習は維持する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. seedの1冊を借りて返す。SQLで貸出行と返却日時を照合する。
2. 同じ本を2要求で同時に借り、1件だけ成功することを確認。app停止で全画面が止まる。
3. 貸出上限を利用者2冊へ変更し、handler・業務・SQLの変更箇所と一括ビルドを記録する。
4. 新しい架空本を登録→詳細参照→編集→削除。別の本を借りて返した後の削除は409になること、見学者の直接更新は403であることを確認。

## 9. 学習完了条件

単一Txの範囲と一括配置の影響を説明できる。蔵書CRUDを操作し、履歴のある本の削除が拒否される理由を説明できる。同時貸出で重複0件、返却の再送で状態が壊れない。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

`apps/01-monolith/` で `make up` → `make check` → `make smoke` → `make down` → `make destroy`。コマンドを実装し、起動・停止・保持・復元・削除後のseed復元を検証済み。操作と削除範囲は[README](../../apps/01-monolith/README.md)。

固有の対象: app停止。SQLiteは当該volume。destroy後の再起動で貸出履歴が消えseed蔵書だけになる。

## 11. 再現限界とAWS利用判断

ローカルでは実際の独立ホスト障害、運用チームの変更調整は再現しない。AWS実行不要。
