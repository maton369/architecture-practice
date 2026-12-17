# 13 クリーン：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度A。分類: 内部のコード構成。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

業務ルールとuse caseを中心に置き、外側のUI・DB・frameworkが内側の契約へ依存する。実行時の呼出方向とソースの依存方向を分けて理解する。

本番リポジトリでの利用報告: メルカリのお問い合わせ対応システムに関する開発記事。製品全体の構成が同一だとは推定しない。

参考: [MartinのClean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)、[メルカリのバックエンドでの利用報告](https://engineering.mercari.com/blog/entry/20251007-553f1424b6/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

経費精算。申請・承認のuse caseと金額・権限ルールをUI/DBから切り離しやすい。

## 3. 設計上の特徴とコードの読み順

`http.ApproveExpense`→`usecase.Approve.Execute`→`domain.Expense.Approve`→`ExpenseRepository.Save`。repository interfaceと入出力DTOは内側、SQL実装・presenterは外側。

ソースの依存契約: adapter→usecase→domain。SQL adapterはusecaseのportを実装し、usecase/domainからnet/http・database/sqlをimportしない。mainだけ全層を知る。DB行型をusecaseの戻り値に使わない。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

expense draftのCRUD、status/submitter/date/amount検索・date/ID順pageとsubmit/approve/reject/cancelを定義する。use caseがtenant、actor、roleを検査し、approval stateとauditを永続化する。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 申請一覧・申請/承認詳細。整数円で申請、本人以外のapproverが承認。金額は1〜100000円、承認済み再承認は同じ結果、自分の申請は承認不可。支払・領収書OCRなし。

## 5. 技術・データ・実行環境

Go＋SQLite、HTTP/HTML1 app。メモリ予算0.75GB、入口18013。DIコンテナは使わずmainで組立て。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[画面] --> H[HTTP adapter]
    H --> C[Approve use case]
    C --> E[Expense domain]
    C --> P[Repository port]
    P --> A[SQLite adapter]
    A --> D[(SQLite)]
```

AWS図は[Terraform root](../../infra/terraform/labs/13-clean/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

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
    participant H as HTTP
    participant C as ApproveUseCase
    participant R as RepositoryPort
    participant E as Expense
    H->>C: actor / expense_id
    C->>R: Load
    R-->>C: Expense / version
    C->>E: Approve(actor)
    E-->>C: 承認状態
    C->>R: Save(expected_version)
    C-->>H: OutputDTO
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 申請から他者承認まで追い、呼出矢印とimport矢印を別々に描く。
2. 本人承認・金額上限超過を拒否。承認競合はversion条件で失敗または同一結果にする。DB失敗時に承認済みと表示されないことを確認する。
3. 承認に理由必須という業務変更を追加し、domain/usecase/adapterのどこが変わるか説明する。

## 9. 学習完了条件

業務テストがHTTP/DBをimportせず動くことに加え、実SQLite保存も確認できる。自己承認拒否・金額・競合規則が通る。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/13-clean/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: app停止、専用SQLite volume削除。

## 11. 再現限界とAWS利用判断

内側をmockだけで終わらせず実DB経路も作る。クラウドでなければ現れない固有特性はなくAWS実行不要。14/15と共通原則を再履修しない。
