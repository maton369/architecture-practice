# 19 マイクロカーネル：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度A。分類: 拡張契約。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

小さいcoreと、契約に従って機能を追加するpluginで構成する。OSのマイクロカーネルではなくアプリケーションの拡張方式を扱う。

実製品の関連例: WordPressのactions/filtersによる拡張契約。WordPressが本教材と同じcore境界を持つとまでは断定しない。

参考: [Richardsのアーキテクチャパターン](https://www.oreilly.com/content/software-architecture-patterns/)、[WordPressのHooks契約](https://developer.wordpress.org/plugins/hooks/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

プラグイン対応CMS。本文変換pluginの有効・無効でcore変更なしの拡張を目視できる。

## 3. 設計上の特徴とコードの読み順

`core.RenderArticle`→`PluginRegistry.Resolve`→`plugin.Transform`。`registerPlugin`がAPI versionとIDを検証。保存・認可・HTTPはcore側、pluginは本文を入力して本文を返す。

ソースの依存契約: plugin→PluginAPI型だけ、core→PluginAPIとregistry。coreが具体pluginをimportするのは起動組立てだけ。pluginへ任意file/DB APIを渡さないが同一processでsandboxにはならない。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

article CRUDとtitle/tag/status検索・updated/ID順pageにpublish/unpublishを加える。plugin configはtenantごとにenable/order/version管理し、認可はcoreがplugin呼出し前に行う。pluginがtenant filterや認可を迂回できない。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面2枚: 記事編集・preview、plugin一覧。信頼済みの目次／注意書きplugin2個。適用順を固定、plugin_id/version一意、記事の保存失敗をplugin成功で隠さない。未信頼コードのuploadは禁止。

## 5. 技術・データ・実行環境

TypeScript＋Node HTTP、node:fs、標準HTML。本文はローカルJSON、pluginはローカルmodule。メモリ予算0.75GB、入口18019。Go pluginのOS依存を避ける。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[編集画面] --> C[CMS core]
    C --> R[Registry / PluginAPI]
    R --> P1[TOC plugin]
    R --> P2[Notice plugin]
    C --> D[(記事JSON)]
```

AWS図は[Terraform root](../../infra/terraform/labs/19-microkernel/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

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
    participant U as Preview
    participant C as RenderArticle
    participant R as Registry
    participant P as Plugin
    U->>C: preview
    C->>R: 有効pluginを順に取得
    R-->>C: PluginAPI互換の一覧
    C->>P: Transform(article)
    P-->>C: transformed / error
    C-->>U: preview / 明示エラー
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. plugin2個の有効順を変え、保存本文とpreviewを比較。
2. 例外を投げるpluginとAPI version不一致を投入して明示エラーを確認。同一processの無限loopは全体を止め得ることを教材で説明する。
3. 本文末尾へ固定タグを追加するpluginを1個作り、coreのrender処理を変更せず登録する。

## 9. 学習完了条件

新pluginをcore改修なしで追加でき、契約不一致を拒否。plugin障害の隔離限界と信頼境界を説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/19-microkernel/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: app停止、生成した記事JSONとbuildを削除。信頼済みpluginソースは教材として保持。

## 11. 再現限界とAWS利用判断

同一Node processのpluginに強いセキュリティ隔離はない。動的な第三者marketplace、別process plugin protocolは対象外。AWS実行不要。
