# 22 マイクロフロントエンド：個別学習計画

品質目標: **Tier 1**（現在は未実装・未達）。[共通の完了基準Q01〜Q09](../QUALITY_TIER1.md)を適用。

元優先度B。分類: 画面成果物の分割。[全体計画](../PLAN.md)の順に進める。本書の関数・パスは実装時に作る予定の名前で、現存コードではない。共通仕様は[COMMON.md](../COMMON.md)。

## 1. 定義・分類・採用例・参考資料

業務領域ごとの画面成果物を独立してbuild・更新し、実行時に統合する。単一bundle内のcomponent分割だけとは区別する。

本番採用報告: [ZalandoのProject MosaicからRendering Engineへの移行](https://engineering.zalando.com/posts/2021/03/micro-frontends-part1.html)。SSR中心で教材のWeb Components方式とは統合方法が異なる。Tractor Storeは別途、独立チーム境界を試す公開サンプルとして参照する。

参考: [Micro Frontendsの設計](https://martinfowler.com/articles/micro-frontends.html)、[Tractor Storeの公開サンプル](https://micro-frontends.org/tractor-store/)。調査日2026-12-14。証拠の範囲は[資料台帳](../SOURCES.md)も参照。

## 2. 業務ドメインと理由

法人向けポータル。お知らせと備品申請の画面を別成果物にし、片方の停止・更新で違いが出る。

## 3. 設計上の特徴とコードの読み順

`shell.mountRemote`がURL manifestから各moduleを読込。URLは同一originのversion付きpathとし、edgeが各静的serverへ代理取得する。`announcements.register`と`supplies.register`が固有Custom Elementを定義。`supplies.SubmitRequest`→Go APIが数量を再検証。

ソースの依存契約: shellは各業務の内部storeへ依存せずCustom Element属性／version付きCustomEventだけを使う。CSSはShadow DOMで分離。独立buildをshellの再bundleへ結合しない。API認可はバックエンドが所有する。

## 4. 最小画面・機能・業務ルール

ローカルログイン・ログアウト・session失効は[03以降の共通ログイン契約](../COMMON.md#03以降のローカルログイン)を必須とする。下記の画面数は業務画面だけを数え、ログイン画面を別に1枚加える。

announcementとsupply requestのCRUD相当、status/title/created-date検索・created/ID順page、publish/withdraw/submit/cancelを定義する。各frontendはUI上のtenant選択を認可とみなさず、backend APIがtrusted identityでtenant/roleを検査する。[共通契約](../COMMON.md)・[対応表](../CAPABILITIES.md)を参照。

画面3領域: shell、お知らせ、備品申請。tenant A/Bと同じlocal resource IDを持つ合成データを用意し、backend APIがtrusted local identity・membershipでテナントを分離する。備品申請の数量は1〜5個。備品成果物停止でもお知らせは表示する。Pool/Bridge等のtenant配置方式の比較は対象外だが、全resourceのtenant境界は適用する。

## 5. 技術・データ・実行環境

TypeScript＋Web Components＋ES modules（tscで独立出力）、Go静的配信proxyと備品API、SQLite。2つの静的配信serviceを独立停止可能にする。メモリ予算1GB、入口18022。

## 6. ソフトウェア構成図とAWS参照配置

矢印は呼出し・データ通信、破線は設定／組立て。上記のソース依存契約とは区別する。

```mermaid
flowchart LR
    U[ブラウザーshell] --> A[announcements.js: 独立成果物]
    U --> S[supplies.js: 独立成果物]
    M[version manifest] --> U
    S --> API[Go supplies API]
    API --> D[(SQLite)]
```

AWS図は[Terraform root](../../infra/terraform/labs/22-micro-frontends/main.tf)と対応。矢印は接続開始方向と宛先port。[共通network](../AWS.md)・[移植契約](../PORTABILITY.md)を適用し、今回は配備しない。

```mermaid
flowchart LR
    U[学習者PC] --> SSM[SSMポート転送]
    subgraph ACCOUNT["学習アカウント / ap-northeast-1"]
        subgraph VPC["教材専用VPC / 単一AZ"]
            edge["EC2: edge"]
            announcements["EC2: announcements"]
            supplies["EC2: supplies"]
            api["EC2: api"]
            api --> disk_api[("専用EBS: api")]
            edge -->|TCP 8080| announcements
            edge -->|TCP 8080| supplies
            edge -->|TCP 8080| api
        end
    end
    SSM --> edge
```

## 7. 主要操作のシーケンス

```mermaid
sequenceDiagram
    participant U as Browser shell
    participant M as Manifest
    participant S as Supplies module
    participant A as Supplies API
    U->>M: URL / version取得
    U->>S: 動的import / mount
    S->>A: 数量付き申請
    A->>A: 認可と数量検査・保存
    A-->>S: 結果
    S-->>U: version付き状態event
```

## 8. 体験手順

全25教材共通のtenant境界演習G01〜G06を[TENANCY.md](../TENANCY.md)に従って実施し、適用外の経路は理由を記録する。ここに記すarchitecture固有の正常系・失敗系も行い、利点と代償を説明する。

1. 2つの成果物とshellを別buildし、それぞれのURLと公開契約を辿る。
2. 備品静的server停止またはmodule load失敗を作り、お知らせとshellが残ることを確認。tenant AからBの同一local IDを取得・取消できないこと、APIへ数量6を直接送って拒否されることも確認する。
3. お知らせだけv2へ更新しmanifestを切替。shellと備品成果物を再buildせず表示が変わり、rollbackできることを確認する。

## 9. 学習完了条件

独立buildと実行時統合を実証し、load失敗を局所表示できる。公開eventの互換性と重複ライブラリ負担を説明できる。

[Tier 1共通基準](../QUALITY_TIER1.md)と[共通完了条件](../COMMON.md)も満たす。

## 10. 起動・停止・削除

将来 `apps/22-micro-frontends/` で `make up` → `make check` → `make down` → `make destroy`。コマンド契約・削除範囲は[COMMON.md](../COMMON.md)。今回はコマンドを作成／実行しない。

固有の対象: 各静的server/API停止。destroyでbuild成果物と備品SQLite削除。

## 11. 再現限界とAWS利用判断

複数組織・CDN配信・大規模bundleの運用効果は未再現。同一originのmoduleはセキュリティ隔離ではない。AWS図・Terraformは参照定義のみ。
