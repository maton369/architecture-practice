# 02 レイヤード：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度A。分類: 内部のコード構成。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

責務別の論理層に分け、上位から下位を呼ぶ。本教材はpresentation→service→repositoryの閉じた3層。各層を別ホストに置くN-tierとは区別する。

関連する本番システム: GitHubのRailsアプリ。ただし本教材と同じ閉じた3層を採用した証拠ではない。厳密な企業採用例は未確認、定義の根拠はFowler。

参考: [Fowlerの論理レイヤー](https://martinfowler.com/bliki/PresentationDomainDataLayering.html)、[GitHubのRailsモノリス](https://github.blog/engineering/architecture-optimization/building-github-with-ruby-and-rails/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

社員名簿。簡単な検索と在籍状態変更で、入力検証・業務ルール・SQLの層を追いやすい。

## 3. 設計上の特徴とコードの読み順

`presentation.UpdateEmployee`→`service.ChangeDepartment`（在籍確認）→`repository.UpdateDepartment`（更新）。`cmd/directory`だけが組立てる。

ソースの依存契約: presentation→service→repository。presentationからSQLを呼ばず、repositoryからservice/HTTPをimportしない。サービスが具体repositoryに依存する構成から始め、13との比較点にする。

## 4. 最小画面・機能・業務ルール

employeeのCRUD相当・department変更・archive/restoreと、name/department/status検索、department/name順のpageを追加する。詳細なlist contractは[COMMON.md](../COMMON.md)と[対応表](../CAPABILITIES.md)に従う。tenant contextはpresentation→service→repositoryへ渡し、SQLiteの全read/writeをtenant条件で絞る。

画面2枚: 社員一覧、編集。検索・部署変更・退職。社員番号は一意、退職済み社員の部署変更は禁止。給与・勤怠は扱わない。

## 5. 技術・データ・実行環境

Go標準HTTP/HTML＋SQLite。1 app。メモリ予算0.5GB、入口18002。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[ブラウザー] --> P[presentation]
    P --> S[service]
    S --> R[repository]
    R --> DB[(SQLite)]
```

AWS図は[Terraform root](../../infra/terraform/labs/02-layered/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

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
    participant H as Presentation
    participant S as Service
    participant R as Repository
    participant D as SQLite
    H->>S: ChangeDepartment
    S->>R: LoadEmployee
    R->>D: SELECT
    D-->>S: 在籍状態
    S->>R: 条件付き更新
    R->>D: UPDATE
    S-->>H: 結果
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 部署を変更し、各層にブレークポイントを置いて同じrequest_idを追う。
2. 退職済みへ変更要求しserviceで拒否。SQLite保存先を読取専用にして再起動し、更新失敗が上位へ返る経路を記録する。
3. 部署名の検索条件を追加し、3層にまたがる修正と依存制約を確認する。

## 9. 学習完了条件

論理層と配置単位を混同せず説明できる。退職済み更新拒否、社員番号一意、層飛び越し禁止の検査が通る。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/02-layered/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: app停止。専用SQLite volumeを削除。

## 11. 再現限界とAWS利用判断

物理的な多層ネットワーク遅延は対象外。AWSでも1台への参照配置に留め、層ごとのサーバーは作らない。
