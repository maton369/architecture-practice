# 14 ヘキサゴナル：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度A。分類: 内部のコード構成。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

アプリの内外をportとadapterで分け、UI/CLI/DB等の外部技術を交換できるようにする。六角形の辺数や層数に意味はない。

本番採用報告: Netflix Studio領域のデータアクセス変更へ備えた境界設計。Netflix全体を指すものではない。

参考: [CockburnのPorts and Adapters原典](https://alistair.cockburn.us/hexagonal-architecture)、[Netflix Studioの境界設計](https://netflixtechblog.com/ready-for-changes-with-hexagonal-architecture-b315ec967749)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

請求書発行。HTTPとCLIの2つの入口、SQLiteとJSONファイルの2つの保存adapterで交換効果が明確。

## 3. 設計上の特徴とコードの読み順

`http.Issue`と`cli.Issue`→`ports.IssueInvoice`→`invoice.Issue`→`ports.InvoiceStore.Save`。`sqlite.Store`/`jsonfile.Store`が同じport契約を実装。JSON側も一時file＋renameと排他で同じ保証を守る。

ソースの依存契約: 外側adapter→port/application。applicationからCLI/HTTP/SQLiteへ依存しない。JSONへの切替はデータ移行を兼ねず、同じfixtureで別々に試す。portは外部技術名でなく業務操作として定義する。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

invoice draftとline itemのCRUD、number/status/date/customer検索・date/number順page、issue/voidを定義する。HTTP/CLI双方がtenant-aware portを通り、確定invoiceは削除せずvoid eventで訂正する。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面1枚＋CLI: 明細入力・発行結果。下書きと確定。合計は整数円の数量×単価、税計算は対象外。確定後編集不可、請求書番号は一意。メール・PDF送信なし。

## 5. 技術・データ・実行環境

Go標準HTTP/CLI＋SQLite。比較時だけJSON file adapterへ起動設定を切替。1 app、メモリ予算0.75GB、入口18014。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    H[HTTP adapter] --> P[IssueInvoice input port]
    C[CLI adapter] --> P
    P --> A[Invoice application]
    A --> O[InvoiceStore output port]
    O --> S[SQLite adapter]
    O --> J[JSON file adapter]
```

AWS図は[Terraform root](../../infra/terraform/labs/14-hexagonal/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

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
    participant I as HTTP / CLI
    participant A as IssueInvoice
    participant D as Invoice
    participant S as StorePort
    I->>A: 発行command
    A->>D: 明細から合計・確定
    D-->>A: 不変の請求書
    A->>S: Save(number)
    S-->>A: 保存結果
    A-->>I: 共通output
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 同じfixtureをHTTPとCLIから発行し結果を比較する。
2. 保存先を読取専用にして失敗を返す。番号重複と確定後編集を拒否。各adapterを同じ契約テストに通す。
3. JSON保存へ切替し、coreとuse caseを修正せず動かす。新しい入口を足す際に変更する箇所を指摘する。

## 9. 学習完了条件

入力と出力adapterを実際に交換できる。portの所有者と依存逆転を説明し、永続化adapter間で主要規則が同じである。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/14-hexagonal/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: app停止、SQLite/JSONの専用volume削除。CLIで作ったfileも生成領域内に限定する。

## 11. 再現限界とAWS利用判断

13との共通点が多いため交換実験を中心にする。交換可能性は無償ではなくportの設計・データ移行が必要と説明する。AWS実行不要。
