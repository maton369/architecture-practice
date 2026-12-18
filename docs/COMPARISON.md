# 学習内容・実行環境・費用の比較

25候補は異なる分類軸を持つ。[PLAN.md](PLAN.md)の順で実装し、各方式は別の小ドメインとして作る。以下のメモリは未実測のアプリ＋依存serviceの予算で、Docker VM/OSの余裕は別に必要。原則1教材だけ起動する。AWSは実行せず、定義と図を読む。

全候補の品質目標は[Tier 1](QUALITY_TIER1.md)。S/A/Bは学習優先度だけを表し、Bでも品質の完了条件は下げない。01〜03は実装し、本人の確認と技術検証の範囲を各品質記録へ分けて残す。03はRust/Axum/rusqliteで実passwordログインを持つ。[実測と限界](../apps/03-modular-monolith/docs/quality.md)を参照。04はPython/FastAPI/PostgreSQLで独立serviceと共有DBを実装。[実測と限界](../apps/04-service-based/docs/quality.md)を参照。05〜25は未実装・未達。

## 全候補の比較

| 教材 | 優先度 | ドメイン | コード上の差 | ローカル実行単位と保存 | メモリ予算 | 守る整合性 | AWS対応host数 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [01-monolith](architectures/01-monolith.md) | S | 図書館 | 一括配置・単一Tx | app 1 / SQLite | 0.5GB | 単一Tx | 1 |
| [02-layered](architectures/02-layered.md) | A前提 | 社員名簿 | 水平3層、下向き依存、TypeScriptの境界schema | Node/Hono app 1 / SQLite | 0.5GB | 単一Tx | 1 |
| [03-modular-monolith](architectures/03-modular-monolith.md) | S | EC | Rust crateの公開API、private store、同じTxへの束縛 | Rust/Axum app 1 / SQLite | 0.75GB | 跨る単一Tx | 1 |
| [04-service-based](architectures/04-service-based.md) | S | 人事勤怠 | 粗粒度processと共有schema | edge+HR+勤怠 / PG | 1.5GB | 共有DB行lock | 4 |
| [05-tenant-pool](architectures/05-tenant-pool.md) | S必須 | プロジェクト | tenant context＋行/RLS | 候補: C#/ASP.NET Core app / CockroachDB single-node | 約2.5GiB仮予算 | 複合FK・実RLS | 2 |
| [06-tenant-bridge](architectures/06-tenant-bridge.md) | S必須 | 顧客 | schema/role/pool選択 | app / PG | 1.5GB | 各社制約・権限 | 2 |
| [07-tenant-silo](architectures/07-tenant-silo.md) | S必須 | 契約書 | 専用app・DB・file | edge+専用app 2 / SQLite各1 | 1.5GB | 各社版管理 | 3 |
| [08-web-queue-worker](architectures/08-web-queue-worker.md) | A前提 | 帳票 | job引渡し、lease、ack | web+worker / SQLite・NATS | 1.5GB | 冪等job・有限再試行 | 3 |
| [09-event-driven](architectures/09-event-driven.md) | S | センサー | producerと複数購読者 | sensor+history+alarm+edge / SQLite・NATS | 2GB | event冪等・seq | 5 |
| [10-microservices](architectures/10-microservices.md) | S | 配送 | service専有DBと契約 | shipment+dispatch+edge / SQLite・NATS | 2GB | outbox/inbox・条件更新 | 4 |
| [11-cell-based](architectures/11-cell-based.md) | S | 法人チャット | tenant割当と複数独立stack | router+cell 2 / SQLite各1 | 1.5GB | セル内分離・移動停止 | 3 |
| [12-serverless](architectures/12-serverless.md) | S | 画像変換 | handlerと外部状態 | UI+RIE / file | 1GB | hash/version出力 | Lambda 1 |
| [13-clean](architectures/13-clean.md) | A比較 | 経費 | use caseと入出力境界 | app 1 / SQLite | 0.75GB | 自己承認不可・version | 1 |
| [14-hexagonal](architectures/14-hexagonal.md) | A比較 | 請求書 | port＋入出力adapter交換 | app 1 / SQLiteまたはJSON | 0.75GB | 確定後不変・番号一意 | 1 |
| [15-onion](architectures/15-onion.md) | A比較 | 保険料 | domain中心の純粋計算 | app 1 / 料金JSON | 0.5GB | 境界年齢・整数円 | 1 |
| [16-vertical-slice](architectures/16-vertical-slice.md) | A | 問い合わせ | use case別の縦フォルダー | app 1 / SQLite | 0.75GB | 状態条件更新 | 1 |
| [17-cqrs](architectures/17-cqrs.md) | A | ホテル | command/queryと投影cursor | command+projection+edge / SQLite各1 | 1GB | 正本の予約一意 | 3 |
| [18-event-sourcing](architectures/18-event-sourcing.md) | A | 仮想口座 | イベント正本・Fold・expectedVersion | app 1 / SQLite events | 0.75GB | 負残高禁止・append競合 | 1 |
| [19-microkernel](architectures/19-microkernel.md) | A | CMS | coreとPluginAPI | Node app 1 / JSON | 0.75GB | plugin契約version | 1 |
| [20-pipeline](architectures/20-pipeline.md) | A | CSV | 段の入出力・取消・流量 | app/CLI / file | 0.5GB | 不正行保存・atomic出力 | 1 |
| [21-saga](architectures/21-saga.md) | B | 旅行 | 永続進捗・再試行・補償 | coordinator+flight+stay / SQLite各1 | 1.5GB | 各在庫・補償未完了表示 | 3 |
| [22-micro-frontends](architectures/22-micro-frontends.md) | B | 法人ポータル | 独立bundle・manifest・DOM契約 | edge+静的server 2+API / SQLite | 1GB | API数量制約 | 4 |
| [23-soa](architectures/23-soa.md) | B | 企業内受発注 | canonical契約・変換adapter | 購買+integration+倉庫 / SQLite各1 | 1.5GB | 冪等引当・code対応 | 3 |
| [24-space-based](architectures/24-space-based.md) | B | チケット | 実grid partition・backup・entry処理 | Java gateway+Ignite 2 / DBなし | 3〜4GB | atomic entry・loss時拒否 | 3 |
| [25-hybrid](architectures/25-hybrid.md) | B総合 | 動画 | Web module＋pipeline worker | web+worker / SQLite・NATS・FFmpeg | 2GB | ready公開・job冪等 | 3 |

軽量教材はHTTP/SQL/型の境界を中心にする。PostgreSQLは04/06、05は新stack指定によりCockroachDBを候補とする。05のARM64/RLS/pool/メモリはまだ実測していない。brokerは08/09/10/25だけ。24以外にgrid/cacheを足さない。12のRIEは関数の入口を試す道具で、AWS全体のエミュレーターではない。LocalStack/Kubernetesは導入しない。

## 違いと重複の確認問題

| 比較 | 共通すること | 違いがコードに出る場所／確認操作 |
| --- | --- | --- |
| モノリス vs モジュラーモノリス | 1つの配置単位、単一DB可 | internal import、公開API、モジュール所有SQL。直接importを検査で拒否できるか |
| レイヤード vs クリーン | 責務を分ける | serviceから具体SQLへの依存と、use caseがportを所有する違い。SQLをimportするpackageを列挙 |
| クリーン／ヘキサゴナル／オニオン | 内向き依存・外部技術からの独立 | use caseの境界、port/adapters交換、domain modelという強調点。同じ設計に共存でき、図の形だけで別物とはしない |
| レイヤード vs バーティカルスライス | 入力・業務・保存の責務 | トップレベルを技術層かuse caseにするか。解決理由追加の修正ファイルを比較 |
| サービスベース vs マイクロサービス | process間分割、独立build | 共有employees SQL/schemaの依存か、サービス専用DBとevent契約か。共有DB停止と片側停止の差 |
| SOA vs 上記service分割 | 契約を介した連携 | 企業共通DTO/code/unit変換、既存システムの自律性。SOAにESB/SOAPが必須とはしない |
| Pool vs Bridge vs Silo | membership認可・越境拒否が全方式で必要 | 行/RLS、schema/role、host/diskのどこにtenantが現れるか。同じT01〜T14で比較 |
| Cell vs Silo | 独立stackで影響を限定 | 1セルに複数tenant、割当tableと容量、セル内Pool。1社移動とセル停止の影響件数 |
| Web-Queue-Worker vs イベント駆動 | 非同期、再送、冪等性 | 1jobのconsumer群か、同じ事実の独立durable 2つか。片側consumerだけ停止 |
| イベント駆動 vs イベントソーシング | eventを扱う | 前者は伝達、後者は正本。DBを消してevent列だけで復元できるか |
| CQRS vs イベントソーシング | 投影を併用可能 | 現状態が正本かevent列か。readモデル再構築の起点と履歴保存の義務 |
| Saga vs Web-Queue-Worker | 再試行・進捗保存 | 独立在庫の部分成功を業務補償するか。Cancel失敗時のcompensating状態 |
| Pipeline vs worker | 長い処理を実行可能 | Pipelineは段合成/流量、workerは配置/引渡し。動画で両方を組合せられる |
| スペースベース vs cache追加 | メモリを使う | 正本が実gridにあり、予約時にRDBへ問い合わせない。partition/backup喪失時の拒否 |
| マイクロカーネル vs モジュール化 | 公開契約で分ける | registry、plugin version、有効化。任意pluginコードを安全に隔離する保証は別 |
| マイクロフロントエンド vs module分割 | 画面の責務分割 | 独立artifact・manifest・実行時load。単一bundleのcomponent分割ではない |
| ハイブリッド vs 各方式 | 既習の組合せ | 新しい単独の原理ではなく、同期/非同期・配置境界の選択を説明する総合課題 |

## ドメイン選定の評価

指定25ドメインを維持する。ShopifyのEC、Slackのチャット、Treonのセンサー、Perpetualの画像変換という関連事例が学習上の適合性を支える。その他も、請求書はadapter交換、保険料は純粋計算、ホテルは予約競合、口座はreplay、旅行は補償という操作が特徴を示す。ドメイン変更は不要と判断する。

事例と教材の完全な一致は求めず、元資料が示していない企業採用を作らない。[SOURCES.md](SOURCES.md)で本番報告・公開サンプル・関連製品利用・未確認を区別する。厳密な本番例が未確認の方式は参考例を補完する余地が残る。

## 実行環境とコスト

| 実行方法 | 今回の使用 | 費用と注意 |
| --- | --- | --- |
| ローカル通常教材 | 将来の全教材の既定 | AWS/SaaS従量課金$0。PC、電気、空きdisk、Docker利用条件は別。ツール導入は今回はしない |
| ローカルgrid/動画 | 24/25で必要時だけ | 24は最大6GBのDocker割当内で実測。25は短いfixtureのみ。動かなければ未達とする |
| Terraformの文書・構造検査 | 今回実施 | 標準Pythonだけ、AWS接続なし、資源課金なし |
| Terraform mock plan | 将来の検証 | AWS資源は不要だがTerraform本体/providerが必要。今回は未導入・未実行 |
| EC2/EBS参照構成 | 実行予定なし | 1〜5台のt4g.small＋台数分public IPv4＋root8GBと所有者別data8GB gp3。起動時間・確保容量の料金が必要 |
| Lambda/S3/Logs参照構成 | 実行予定なし | 想定1000回/1日の参考試算約$0.036。timeout10秒ばかりなら約$0.096。[条件と単価](AWS.md) |

AWS利用をしない計画なので、AWS予算は$0、実機演習の必須費用も$0。将来のEC2料金比較は[AWS.md](AWS.md)の式を使用する。停止だけではEBS料金は止まらず、残したpublic IPv4・snapshot・bucket・Logs等も確認する。無料枠、クレジット、長期割引を前提にしない。全教材を同時に作る見積もりは採らない。

## Terraformの対応表

rootごとにprovider入力とstateを分ける。共有moduleの変更は全rootへ波及するため、この表の全rootを将来validateする。AWSへのapplyは今回しない。

| 教材 | AWS資源の入口 |
| --- | --- |
| 01-monolith | [locals.tf](../infra/terraform/labs/01-monolith/locals.tf) / [main.tf](../infra/terraform/labs/01-monolith/main.tf) |
| 02-layered | [locals.tf](../infra/terraform/labs/02-layered/locals.tf) / [main.tf](../infra/terraform/labs/02-layered/main.tf) |
| 03-modular-monolith | [locals.tf](../infra/terraform/labs/03-modular-monolith/locals.tf) / [main.tf](../infra/terraform/labs/03-modular-monolith/main.tf) |
| 04-service-based | [locals.tf](../infra/terraform/labs/04-service-based/locals.tf) / [main.tf](../infra/terraform/labs/04-service-based/main.tf) |
| 05-tenant-pool | [locals.tf](../infra/terraform/labs/05-tenant-pool/locals.tf) / [main.tf](../infra/terraform/labs/05-tenant-pool/main.tf) |
| 06-tenant-bridge | [locals.tf](../infra/terraform/labs/06-tenant-bridge/locals.tf) / [main.tf](../infra/terraform/labs/06-tenant-bridge/main.tf) |
| 07-tenant-silo | [locals.tf](../infra/terraform/labs/07-tenant-silo/locals.tf) / [main.tf](../infra/terraform/labs/07-tenant-silo/main.tf) |
| 08-web-queue-worker | [locals.tf](../infra/terraform/labs/08-web-queue-worker/locals.tf) / [main.tf](../infra/terraform/labs/08-web-queue-worker/main.tf) |
| 09-event-driven | [locals.tf](../infra/terraform/labs/09-event-driven/locals.tf) / [main.tf](../infra/terraform/labs/09-event-driven/main.tf) |
| 10-microservices | [locals.tf](../infra/terraform/labs/10-microservices/locals.tf) / [main.tf](../infra/terraform/labs/10-microservices/main.tf) |
| 11-cell-based | [locals.tf](../infra/terraform/labs/11-cell-based/locals.tf) / [main.tf](../infra/terraform/labs/11-cell-based/main.tf) |
| 12-serverless | [locals.tf](../infra/terraform/labs/12-serverless/locals.tf) / [main.tf](../infra/terraform/labs/12-serverless/main.tf) |
| 13-clean | [locals.tf](../infra/terraform/labs/13-clean/locals.tf) / [main.tf](../infra/terraform/labs/13-clean/main.tf) |
| 14-hexagonal | [locals.tf](../infra/terraform/labs/14-hexagonal/locals.tf) / [main.tf](../infra/terraform/labs/14-hexagonal/main.tf) |
| 15-onion | [locals.tf](../infra/terraform/labs/15-onion/locals.tf) / [main.tf](../infra/terraform/labs/15-onion/main.tf) |
| 16-vertical-slice | [locals.tf](../infra/terraform/labs/16-vertical-slice/locals.tf) / [main.tf](../infra/terraform/labs/16-vertical-slice/main.tf) |
| 17-cqrs | [locals.tf](../infra/terraform/labs/17-cqrs/locals.tf) / [main.tf](../infra/terraform/labs/17-cqrs/main.tf) |
| 18-event-sourcing | [locals.tf](../infra/terraform/labs/18-event-sourcing/locals.tf) / [main.tf](../infra/terraform/labs/18-event-sourcing/main.tf) |
| 19-microkernel | [locals.tf](../infra/terraform/labs/19-microkernel/locals.tf) / [main.tf](../infra/terraform/labs/19-microkernel/main.tf) |
| 20-pipeline | [locals.tf](../infra/terraform/labs/20-pipeline/locals.tf) / [main.tf](../infra/terraform/labs/20-pipeline/main.tf) |
| 21-saga | [locals.tf](../infra/terraform/labs/21-saga/locals.tf) / [main.tf](../infra/terraform/labs/21-saga/main.tf) |
| 22-micro-frontends | [locals.tf](../infra/terraform/labs/22-micro-frontends/locals.tf) / [main.tf](../infra/terraform/labs/22-micro-frontends/main.tf) |
| 23-soa | [locals.tf](../infra/terraform/labs/23-soa/locals.tf) / [main.tf](../infra/terraform/labs/23-soa/main.tf) |
| 24-space-based | [locals.tf](../infra/terraform/labs/24-space-based/locals.tf) / [main.tf](../infra/terraform/labs/24-space-based/main.tf) |
| 25-hybrid | [locals.tf](../infra/terraform/labs/25-hybrid/locals.tf) / [main.tf](../infra/terraform/labs/25-hybrid/main.tf) |

## 妥当性・過剰設計の確認

採用する追加基盤はその教材の境界を観察するためだけに置く。RLSを体験するPG、非同期を体験するJetStream、実gridを体験するIgniteには理由がある。共通認証service、巨大なイベント基盤、検索cluster、cache、Terraform remote state基盤、監視stackは足さない。

Terraformは追加依頼に基づく独立成果物であり、全アプリの実装前にAWS環境を作る工程へ変えない。shared moduleはnetwork/host/diskが24回現れるための小さい共通化。アプリのservice所有DB・tenant専用disk・セル内認可という不変条件を崩さない。

本人の理解、全アプリのM4上の実測、Mermaidの描画、Terraform fmt/validate/test/tflint、アプリの起動・性能は未確認。文書・構造チェックとこれらを分けて[検証記録](VALIDATION.md)へ残す。

02の開発環境はDockerで統一し、runtime 512MiBとは別に検査用一時containerへ1GiBを割り当てる。01も内部に責務分割があり、monolithとlayeredは排他的ではない。異なるstackを使うため速度/メモリをarchitectureだけの差として比較しない。実測と本人の確認は[02品質記録](../apps/02-layered/docs/quality.md)を参照。
