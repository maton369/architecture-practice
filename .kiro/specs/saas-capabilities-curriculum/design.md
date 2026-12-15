# Design Document

## Overview

既存の25教材と25種類の業務ドメインを維持しながら、主要リソースの最低契約、全教材でのtenant-aware設計、SaaS機能の適切な割当、正常・異常系の体験、本人の説明による学習完了条件を加える。共通要件の正本は `docs/COMMON.md` と `docs/TENANCY.md`、教材横断の配分表は新設する `docs/CAPABILITIES.md`、実装順と全体状況は `docs/PLAN.md`、個別の仕組みと差分は `docs/architectures/*.md` に置く。

今回変更するのは計画・調査資料・その構造検査のみ。アプリケーション、依存パッケージ、Terraform、AWS資源は変更・追加・実行しない。ユーザーは2026-12-14に、全25教材をtenant-awareとし、05 Pool・06 Bridge・07 Silo・11 Cellを分離方式の重点比較先とする方針を承認済み。

## Architecture

```mermaid
flowchart LR
    U[合成ユーザー A/B] --> I[ローカル認証・membership]
    I --> C[信頼済み TenantContext]
    C --> P[各教材のHTTP/API・command]
    P --> D[tenant-scoped domain/data access]
    D --> S[SQLite / PostgreSQL / event store]
    D -. pattern-specific .-> Q[queue / projection / file / cache]
    M[COMMON.md / TENANCY.md] -. shared contract .-> P
    X[CAPABILITIES.md] -. project allocation .-> M
    X -. project differences .-> A[25 architecture plans]
```

共通契約は実装共通ライブラリではない。各アプリは自らのアーキテクチャに沿って契約を実現し、教材間のソースや実行基盤を共有しない。全25教材にtenant-awareな業務データ、ローカルの合成主体、他テナント拒否を置く。分離方式の深い比較は05/06/07/11に集中し、その他はそのアーキテクチャに必要な最小の信頼境界を明示する。

学習者が一貫して辿る経路は「合成ユーザー選択 → membership検証 → 信頼済みtenant context → 業務操作 → テナント条件を強制する保存／通信境界 → 応答」である。非同期・ファイル・projection・cacheを持つ教材は、それぞれの実行経路にもtenant contextを伝搬し、出力先で再検証する。

## Components and Interfaces

### 成果物の配置

| 成果物 | 責務 | 変更内容 |
| --- | --- | --- |
| `docs/COMMON.md` | 全25教材の共通アプリ契約 | 主リソース操作、一覧検索契約、tenant context、共通拒否条件、最低限の演習・完了条件を一度だけ規定 |
| `docs/TENANCY.md` | テナント境界の共通ルールと重点演習 | 現在の05/06/07/11向け方式別仕様を保持し、全教材に適用するベースラインと4方式の深掘りを分離 |
| `docs/CAPABILITIES.md` | 25教材の対応表と機能網羅の正本 | プロジェクト別資源・tenant機構・固有学習差分、依頼された全パターンの学習先・実装／比較区分・理由・代償、追加調査項目を掲載 |
| `docs/PLAN.md` | 全体順序・優先度・学習状況 | 対応表への導線、共通要件による優先順位と依存関係、実装済み01と未実装02〜25の正確な状態を更新 |
| `docs/architectures/01-25-*.md` | 教材固有の差分 | 主要資源の最小要件、tenantの強制点、固有パターン、異常系の体験、シーケンス図、完了条件を追加。共通本文を複製しない |
| `docs/SOURCES.md` | 参考根拠の分類台帳 | SaaS機能・通信・一貫性・可用性の公式指針と採用報告を追記し、一次資料／企業報告／サンプルと根拠の限界を区別 |
| `scripts/check_plan.py` | 無通信の計画構造検査 | 25件の対応表、パターン網羅、共通契約への参照、全個別計画の必須要素を機械検査 |
| `scripts/test_plan_checks.py` | 検査器の負例検証 | 対応表の欠落、未割当パターン、tenant要件や個別計画参照の欠落を検出する回帰テストを追加 |

### 全プロジェクトの資源・テナント・学習差分

以下は `CAPABILITIES.md` に掲載する計画配分案。各資源の操作はCOMMONの最低契約を満たし、ここでは教材固有の学習差分を示す。全教材でテナントA/Bを用いる。tenant実装はローカル合成identity由来の信頼済みcontextとし、外部認証を追加しない。

| # | 主な業務資源 | tenant境界 | 固有の追加学習 |
| --- | --- | --- | --- |
| 01 | 蔵書・貸出 | app/sessionから蔵書・貸出のquery境界へtenant context | 貸出・返却、再送安全性、同時更新、ページ付き検索 |
| 02 | 従業員 | 層を越えるtenant contextとrepository条件 | 退職・復元を含む状態操作、楽観的version、論理削除 |
| 03 | 商品・在庫・注文 | module APIがtenant contextを必須化 | 注文Tx、在庫競合、idempotency、feature flag |
| 04 | 従業員・勤怠 | serviceと共有DBの全queryでtenantを検査 | PostgreSQL row lock、接続pool、複数service間の整合 |
| 05 | project・task | Poolの共有table、RLS、複合key | RBAC、CSV export、audit、RLSとアプリ認可の二重確認 |
| 06 | 顧客 | Bridgeのallowlist routing、schema/role | 接続pool、index、CSV export、schema単位のmigration/audit |
| 07 | 契約・revision | Siloのtenant専用app/DB/file | ABAC属性、revision履歴、restore、専用資源の分離限界 |
| 08 | report job・成果物 | 認可済みtenant contextをjobと成果物に固定 | queue、outbox、worker lease、retry/backoff、SSE進捗、再実行 |
| 09 | sensor・reading・alarm | eventと全consumer/projectionへtenant context | Pub/Sub、時系列集計、重複consumer、DLQ、event順序 |
| 10 | shipment・vehicle assignment | service APIとinbox/outboxのtenant検査 | REST/gRPCを1経路で比較、timeout/circuit breaker/load shedding |
| 11 | room・member・message | tenant routing、cell内のtenant条件 | Cell、WebSocket、failure isolation、2-cell routingと運用代償 |
| 12 | image metadata・transform job | tenant-scoped requestとobject key | ローカルrate limit、content/version-key cache、invalidation、idempotency |
| 13 | expense・approval | use caseでtenantとactor/roleを検査 | approval workflow/state machine、audit、optimistic conflict |
| 14 | invoice・line item | adapterからdomain/repositoryまでtenantを保持 | draft/finalize/cancel状態、不可変化、版・監査履歴 |
| 15 | quotation・rate snapshot | repositoryのtenant条件 | versioned rate catalog、結果snapshot、履歴と再計算の差 |
| 16 | support ticket・assignment | 各vertical sliceのread/write境界でtenantを強制 | state machine、条件付き更新、slice別の責務 |
| 17 | room・reservation | commandとquery projectionの双方にtenantを適用 | CQRS、Transactional Outbox、projection遅延・再構築 |
| 18 | account・ledger event | stream identityとcommandをtenant-qualifiedにする | Event Sourcing、append-only監査、expected version、upcasting |
| 19 | article・plugin configuration | coreがplugin/API境界と保存時にtenantを検査 | plugin contract/version、feature flag、plugin障害の封じ込め |
| 20 | dataset・import job・result | file/job/row/resultへtenantを束縛 | import/export、batch aggregation、scheduled trigger、backpressure |
| 21 | travel booking・participant state | saga state/command/resultにtenantを保存・再検証 | Saga、補償、timeout時のunknown状態、冪等実行 |
| 22 | announcement・supply request | frontend表示を認証とみなさずAPIでtenant/roleを検査 | independent frontend contract、version rollout/rollback、API認可 |
| 23 | purchase order・warehouse reservation | canonical contractとlocal webhookでtenantを確認 | local-only webhook、contract version、重複排除と再送 |
| 24 | show・seat・booking | partition/seat keyと保存条件をtenant-scopedにする | space-based、同時予約の排他、局所障害、分割・負荷配分の比較 |
| 25 | video metadata・asset・transcode job | web・outbox・worker・file各境界にtenantを伝搬 | hybrid境界、非同期pipeline、lease、再試行・未完了成果物の隔離 |

01は旧計画に対して実装・技術検証済みだが、今回追加する全教材共通のtenant要件は未実装である。計画更新で実装済みと誤記せず、01にも後続の実装差分が残ることを `PLAN.md` と個別計画に記録する。

### 設計パターンの教材割当

`CAPABILITIES.md`では以下の割当を基準案として、各項目を「実装して観察」または「小さい比較・シミュレーション」と明示する。表外の適切な割当を採る場合は、同じ動機・最小実験・代償・根拠を記録する。

| 領域 | 学習項目 | 主な学習先と実験 |
| --- | --- | --- |
| データ操作 | 集計・一括処理、import/export | 20で合成CSVの一括取込・検証・集計・結果出力、09で時系列集約、05/06でtenant-scoped export |
| データ操作 | 論理削除・復元、版管理 | 02で退職者の論理削除と復元、07で契約revision、15でrate snapshot、18でevent schema version/upcasting |
| 認証・セキュリティ | authentication/authorization、tenant isolation | 全25でsynthetic local identity・membership・越境拒否。05/06/07/11でPool/Bridge/Silo/Cellを深掘り |
| 認証・セキュリティ | RBAC/ABAC、監査ログ | 05のproject roleと07の文書属性認可、05/06/07/13のactor/state audit、18のappend-only記録 |
| 認証・セキュリティ | rate limiting | 12でtenant単位の変換要求上限と拒否・解除をローカルで再現 |
| 業務整合性 | transaction、optimistic/pessimistic lock、mutual exclusion | 01/03の原子的domain更新、01/02/13/18のversion競合、04のrow lock、03の在庫と24のseatの排他 |
| 業務整合性 | idempotency、state machine、approval | 03/08/09/10/17/18/21/23/25のoperation/event key、13の承認状態、16のticket状態 |
| 業務整合性 | Command/Query、eventual consistency | 17で分離query projectionと遅延可視化、09/10/25でevent/worker結果の遅延 |
| 業務整合性 | Saga/compensation、Transactional Outbox | 21で旅行予約の永続進捗・補償、08/10/17/21/25で同一DB transactionにoutboxを記録 |
| 通信・処理 | 同期/非同期、REST/gRPC | 10でREST入口と限定された内部REST/gRPC境界を比較。小さな同一業務操作だけに適用 |
| 通信・処理 | Pub/Sub、queue、background/scheduled job | 09で独立consumer、08/25でjob worker、20でローカルのbounded scheduled batch |
| 通信・処理 | WebSocket/SSE、local webhook | 11でchatのWebSocket、08でjob progressのSSE、23でローカルmock宛先の署名付きwebhook |
| 通信・処理 | retry/backoff、timeout/circuit breaker、DLQ | 08/09/10/21/25で上限付き再試行、10でtimeout/circuit breaker、09で隔離・手動再投入 |
| 性能・拡張性 | cache/invalidation、connection pool、DB index | 12でcontent+transform-version keyのlocal cacheとversion変更による失効、04/06で接続pool、05/06でtenant-filtered query index |
| 性能・拡張性 | load balancing、horizontal scaling | 10で標準ライブラリ中心の小さなlocal routerから2つのstateless service instanceへ負荷配分し、1 instance停止を観察。外部LBや本番負荷保証はしない |
| 性能・拡張性 | feature flag、plugin、failure isolation | 03で限定flag、19でversioned plugin contractと無効化、11/19/22/25で局所故障の範囲を確認 |
| 横断基盤 | cursor pagination、schema evolution、backpressure/load shedding、correlation IDs | 01/05/06でstable cursorを比較、06/17/23でmigration/projection/contractのexpand-contract、10/20でbounded overloadと拒否、全教材でrequest/event/tenant IDを使った構造化追跡 |

gRPCやlocal load-balancing routerは候補中で依存・実行単位を増やすため、10の1つの内部操作と標準ライブラリの最小実験に限定する。機能に必要な外部サービスやAWS資源は追加しない。実装開始時にM4/16GBで同時稼働1教材の予算を再確認し、収まらない場合は教材内のデータ量・並列度を縮小する。ネットワーク規模の本番性能は主張しない。

### 一覧・検索と境界契約

- 主資源ごとに create/detail/read/update/delete またはアーキテクチャ上の同等操作、検索、filter、sort、pagination、domain operationを列挙する。
- paginationは安定順序と最大取得量を定義する。cursorかoffsetかはドメイン・既存データ形状で選び、COMMONで一方式に固定しない。
- 認可はサーバー側の合成identity/membershipから作る。body、query、path、任意headerのtenant IDは認証情報として扱わない。
- 排他・version・監査・論理削除は資源の不変条件に必要な教材へ割り当てる。不要な全機能の共通化はしない。
- 個別計画は既存の11節構造と3つの図（ソフトウェア、AWS参照、主要シーケンス）を保持し、シーケンス図の記述を具体化する。AWS図は参照設計のまま、配備しない。

## Data Models

### 全教材共通の概念契約

| 概念 | 最低契約 |
| --- | --- |
| `TenantContext` | ローカル合成主体からmembership検証後に作るtenant ID・actor ID・必要なrole/attribute。任意のclient値から生成しない |
| 主資源 | tenant-aware。共有table/storeではtenant IDを検索・更新条件と一意性/FKに含める。分離ストアではrouting/credential/file境界をserver側で固定する |
| list query | 明示的なfilter・sort・cursor/page size。tenant条件はclient queryとは独立して必ず適用 |
| resource version | 同時更新を扱う教材で更新競合を検出する。楽観／悲観ロックは教材の学習目的で選ぶ |
| job/event | 非同期処理を持つ教材のみ、信頼済みtenant、operation/event ID、再試行状態を保存し、consumer側でtenantを再検証 |
| file/cache/audit | 導入する教材のみtenantをkey/lookupに含める。auditはactor・tenant・operation・時刻・結果を記録し、不要な本文やsecretを記録しない |

これらは教材間で同一の物理schemaやGo/TypeScript型にしない。個別計画はdomain model、正本、整合性の所在を示す。Event Sourcingではイベント列が正本、CQRSでは書込モデルとprojection、その他では既存の主要DB・domain resourceを正本とする。

## Error Handling

計画で要求する共通結果の意味は次のとおり。アプリの具体的なHTTP形式と画面表現は、個別計画の既存契約に合わせる。

| 条件 | 計画上の期待 |
| --- | --- |
| malformed input / validation failure | 明示的な拒否。保存・外部副作用なし |
| 未認証の合成主体 | 認証を要する操作を拒否し、データを返さない |
| tenant membership/role不足 | 操作拒否。tenant dataを返さず変更しない |
| 他tenantのresource ID | 存在を漏らさない404相当。DB/file/queueに副作用なし |
| version/状態/一意制約競合 | 409相当または明示されたdomain conflict。誤った成功応答を返さない |
| timeout・再配信・依存障害 | retry上限、保留/unknown状態、DLQまたは手動回復を該当教材で可視化 |
| rate/page上限超過 | 明確な拒否と上限の説明。無制限取得や無制限処理を許可しない |

非同期処理の失敗を成功形のfallbackにしない。retryやcompensationがある場合は試行回数、最終状態、再投入可能性を計画に示す。該当しない障害パターンはN/Aの理由を個別計画に記す。

## Security

- 認可: 全25教材に少なくとも2つの合成tenantとtenant-scopedな主要resourceを持たせる。session/membership等、clientが改ざんできないローカルの合成identityからcontextを作る。外部認証providerや実利用者データは導入しない（ローカルの境界学習に限定するため）。
- tenantの強制位置: 共有DBでは全read/write query、複合制約、必要ならRLS。分離DB/schemaではallowlist routing・role・接続pool。Siloでは専用app/store/file境界。Cellではrouterの割当とcell内resource条件の両方。その他の構造はArchitecture/Componentsで検査箇所を指定する。
- async/cache/file: その経路を含む教材ではtenant contextをjob/event/file key/cache keyへ束縛し、workerまたは読み出し境界でも再検証する。経路のない教材へ検査用だけのqueue/cacheを導入しない。
- unauthorized result: 他tenantの詳細・一覧件数・CSV・file・event projection・cache hitを返さず、更新・削除・export・job作成などの副作用がないことをexercise/test計画に含める。
- query boundary: 各個別計画でDTO/fieldsと安定sort/page sizeを明示し、共有queryではtenant条件をfilter後段に移さない。
- 返す項目: 各project planでlist/detail/operationごとの返却fieldsを列挙し、他tenant情報、credential、不要な本文を返さない契約を示す。
- 取得量の上限: 各project planで最大page sizeと、batch/export/rate-limited operationの上限を定義する。該当機能がない場合は理由を示し、無制限取得を許さない。
- RBAC/ABACは必要な役割・属性がドメインにある教材だけで深掘りする。ローカルの固定fixtureは本番認証や攻撃耐性の証明と主張しない。

## Invariants and Impact

- 不変条件: 全25の主要業務資源はtenant境界を持つ。tenant Aの操作からtenant Bのデータ・件数・成果物を得られず、他tenant宛ての副作用も発生しない。EARSの拒否基準と各アプリ実装前の入口試験で確認する。
- 既存アーキテクチャ維持: 25の業務ドメイン、既存の優先度/分類を根拠なく置換しない。共通契約は設計判断・検査・教材本文に限り、横断アプリframeworkや共通実行DBを設けない。
- 追加した設計判断: (1) tenancyは4教材だけでなく全25で共通必須とする（ユーザー承認済み）。(2) Pool/Bridge/Silo/Cellを4教材の深掘り先として維持する。(3) パターンを適合する教材へ選択配分し、25本すべてに網羅を強制しない。(4) 比較・疑似実験はローカルで再現可能な最小形にする。
- 代替案: 4教材だけでtenant境界を実装する案は承認済みの全25適用に合わないため不採用。共通tenant middleware/libraryを全アプリへ配布する案は、言語・アーキテクチャの独立性と学習対象の境界を隠すため不採用。全機能をすべてのアプリへ入れる案は過剰設計となるため不採用。
- 影響範囲: `docs/COMMON.md`、`TENANCY.md`、`PLAN.md`、`SOURCES.md`、全25個別計画、追加の`docs/CAPABILITIES.md`、plan checkerと対応テスト。`apps/`、`infra/terraform/`、依存manifestは今回変更しない。
- 状態への影響: 現在の01は実装済みでも、新要件のtenant境界は満たしていない。計画と実装状態を別々に表示し、学習済み・Tier 1達成と誤認させない。02〜25は計画変更後も未実装のまま。
- 環境不変条件: MacBook Pro M4/16GB、ローカル優先、外部API/SaaS禁止、同時稼働1教材、最小限依存、個別停止・削除、AWS図のみを維持する。AWS操作には別途明示承認が必要。

## Testing Strategy

1. `scripts/check_plan.py`を拡張し、既存の25計画・11節・3図・リンク・Terraform対応検査に加えて、次を無通信で確認する。
   - `CAPABILITIES.md`に一意な01〜25の全行がある。
   - 全要求パターンが学習先と実装/比較区分を持ち、未割当がない。
   - 各計画に主資源の共通契約、tenant boundary、domain operation、異常系、学習完了条件、主要シーケンスが示される。
   - 01の新tenant要件が実装済み扱いにならず、共通制約・資料リンクが保たれる。
2. `scripts/test_plan_checks.py`に、各検査の正常例と、行欠落・重複ID・パターン未割当・個別計画のtenant/演習/完了要件欠落を故意に作る負例を追加する。
3. 手動のcoverage reviewとしてユーザーの列挙項目をCAPABILITIESのinventoryと照合し、各project行とリンクを読んで重複・隙間・ドメイン不整合を確認する。検査器の文字列一致は妥当性判断の代替にしない。
4. 既存のTier 1・Terraform安全境界・Mermaid数・AWS diagrams・25教材の優先順位/工数に対する非意図的変更を回帰確認する。Terraform fmt/validate/apply、AWSログイン/作成は実行しない。
5. 変更完了時はplan checker、関連Pythonテスト、Python lint/format、rootの計画・文書検査を実行し、静的成功、適用外、未実施、学習者本人の未確認を区別して報告する。アプリのmake checkはアプリコードを変更しない本作業の対象外とする。
