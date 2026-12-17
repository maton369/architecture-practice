# アーキテクチャ × 業務ドメイン × 機能対応表

この表は全25教材への機能配分の正本。共通resource・tenant・エラー・学習契約は[COMMON.md](COMMON.md)と[TENANCY.md](TENANCY.md)、優先順位と前提関係は[PLAN.md](PLAN.md)、教材固有の実行経路と手順は各[個別計画](architectures/)に記す。ここにない機能をすべての教材へ横展開しない。

2026-12-16のユーザー指示で01は現状の簡素な基準教材として維持し、追加のtenant-aware要件を遡及実装しない。02〜25には共通の最小機能とtenant境界を適用する。01のテナント分離は実装済み・検証済みと扱わない。

**実装**はローカル教材で動く最小機能、**比較**は bounded simulation・図・契約比較による学習を示す。比較のみの題材に外部API、外部SaaS、本番規模のinfraを追加しない。


2026-12-17追加: 03〜25は[共通のローカルログイン](COMMON.md#03以降のローカルログイン)を必須とする。password検証・logout・session期限・拒否試験を含め、単なる利用者選択では代用しない。01/02は既存の入口を維持する。
## 25教材の主要資源と固有要件

すべての行で、合成tenant A/B、共通のcreate/read/update/delete相当、search/filter/sort/page、入力検証、明示的エラー、永続化を満たす。削除や更新がドメイン上不正な場合は、状態遷移・取消・閉鎖等で代替し、その理由を個別計画へ記す。個別のsort keyとfilterは演習対象に絞り、page順は一意tie-breakerを持つ。

| # / アーキテクチャ | 主資源・一覧queryの例 | Tenant境界 | Domain operation・固有の学習差分 |
| --- | --- | --- | --- |
| 01 Monolith — Library | 蔵書・貸出。title/author検索、availability filter、title/ID順 | 簡素な基準教材として追加tenant要件の対象外（2026-12-16指示）。合成利用者と既存の所有者/role認可を維持 | borrow/return、貸出中delete拒否、返却再送、同時貸出。蔵書CRUDとmember-owned loan CRUD/read |
| 02 Layered — Employee directory | employee。name/department/status検索、department/name順 | presentation→service→repositoryへtenant context | department change、retire/restore、archive/restore、optimistic version |
| 03 Modular monolith — Commerce | product・order・stock。name/category/availability、category/price順 | module APIがtenantを必須化しtenant-qualified keyを使う | atomic order/stock update、idempotency key、stock conflict、feature flag |
| 04 Service-based — HR/attendance | employee・punch。name/department/status/date検索、date/ID順 | HRとattendance双方のAPI/SQLでtenantを検査 | clock-in/out、row lock、connection pool、共有DB migrationの互換性 |
| 05 Tenant Pool — Projects/tasks | project・task。title/status/assignee、updated/ID順 | shared schema/table、RLS、tenant複合key | task completion、RBAC、CSV export、audit、app queryとRLSの境界 |
| 06 Tenant Bridge — Customers | customer。name/status/created date、name/ID順 | server allowlistからschema/DB role/専用poolを選ぶ | register/update/archive/export、index、per-schema migrationとaudit |
| 07 Tenant Silo — Contracts | contract metadata・revision。title/status/date、updated/ID順 | tenant別app/DB/file、入口routerの固定tenant照合 | append-only revise、revision read/restore、ABAC、専用資源の運用費 |
| 08 Web-Queue-Worker — Reports | report job・artifact。status/request date/type、created/ID順 | tenant contextをoutbox/job/worker/outputへ固定 | submit/cancel/retry/download、SSE progress、lease、bounded retry |
| 09 Event-driven — Factory sensors | sensor・reading・alarm。sensor/time/severity、occurred_at/seq順 | eventと全consumer/projectionへtenant IDを適用 | reading append、alarm acknowledge/close、fan-out、idempotent consumer、DLQ |
| 10 Microservices — Delivery/dispatch | shipment・vehicle assignment。status/region/date、created/ID順 | service contractとinbox/outboxでtenant ownershipを検証 | request/assign/cancel、REST/gRPC比較、timeout/circuit breaker、local load-balancing |
| 11 Cell-based — Corporate chat | room・member・message。room/author/date、created/message ID順 | tenant→cell routing、各cell内でもtenant条件 | post/edit-or-tombstone/history、WebSocket、cell failure isolation、移動時の旧cell拒否 |
| 12 Serverless — Image transforms | image metadata・transform job。format/dimensions/status、created/ID順 | request identityとtenant-scoped object/cache key | transform/cancel/delete, tenant rate limit, content/version cache invalidation |
| 13 Clean — Expenses | expense・approval。status/submitter/date/amount、date/ID順 | use caseでtenant・actor・roleを検査 | submit/approve/reject/cancel、approval state machine、audit、optimistic conflict |
| 14 Hexagonal — Invoices | invoice draft・line item。number/status/date/customer、date/number順 | HTTP/CLI adapterから同じtenant-aware portへ | draft CRUD、issue/void、確定後の不変性、HTTP/CLIとSQLite/JSON adapter比較 |
| 15 Onion — Insurance quotations | quote・rate snapshot。age/rider/status、created/ID順 | 保存quoteと読取履歴にtenant条件。公開rate fixtureはread-only共有 | quote/revise/cancel、versioned rate snapshot、domain-only calculation |
| 16 Vertical slice — Support tickets | ticket。status/assignee/subject/date、updated/ID順 | 各sliceのread/write queryでtenantを強制 | assign/resolve/reopen、conditional update、slice単位の状態所有 |
| 17 CQRS — Hotel reservations | room・booking・read projection。hotel/date/status/guest、date/ID順 | commandとprojectionの双方でtenantを維持 | book/cancel/availability、outbox、projection lag/rebuild、eventual consistency |
| 18 Event sourcing — Virtual bank | account event stream・ledger projection。type/date、stream sequence順 | stream/account/command identityをtenant-qualifiedにする | open/read/deposit/withdraw/close event。履歴を削除せず逆eventで訂正、expected version |
| 19 Microkernel — CMS | article・plugin configuration。title/tag/status、updated/ID順 | coreがarticle・plugin config・render入口のtenantを認可 | article CRUD/publish, plugin enable/order/version、plugin failure containment |
| 20 Pipeline — CSV processing | dataset・import job・result。source/status/date、created/job ID順 | input/output pathとjob/resultにtenantを束縛 | import/validate/aggregate/export/cancel/rerun、schedule、backpressure、部分失敗 |
| 21 Saga — Travel package | package booking・participant state。status/travel date/destination、created/ID順 | coordinatorと全participant operationにtenantを固定 | book/cancel/compensate、persisted saga state、timeout時unknown、idempotent steps |
| 22 Micro-frontends — Corporate portal | announcement・supply request。status/title/created date、created/ID順 | shellの表示ではなく各backend APIがtrusted identityでtenant/roleを検査 | announcement publish/withdraw、request submit/cancel、versioned module contract/rollback |
| 23 SOA — Purchasing/warehouse | purchase order・reservation。status/supplier/date/SKU、created/ID順 | canonical messageとlocal webhookの受信主体/tenantを検証 | place/translate/reserve/release、contract version、webhook retry/idempotency |
| 24 Space-based — Ticket sales | show・seat・booking。section/row/status/show、seat key順 | partition key・seat identity・reservationをtenant-qualifiedにする | reserve/cancel、同一seat排他、partition/backup、水平分割の限界 |
| 25 Hybrid — Video upload/transcode | video metadata・asset・transcode job。title/status/date、created/video ID順 | web/outbox/job/worker/file/outputにtenantを伝搬 | upload/cancel/retry/publish/delete draft、lease、atomic output、worker isolation |

### SaaS・データ・整合性パターンの割当

| 領域 | 学習項目 → 学習先 | 最小体験と代償 |
| --- | --- | --- |
| データ操作 | aggregation/bulk processing → 09, 20 | 09は時系列集約、20はbounded CSV一括処理。不正rowと部分失敗を別出力にする |
| データ操作 | import/export → 20, 05, 06 | 20で合成CSV取込/出力、Pool/Bridgeでtenant-scoped export。巨大な外部データ基盤は使わない |
| データ操作 | soft delete/restore → 02, 06 | employee archive/restoreとcustomer archive。通常一覧からの非表示・復元・関連データ保持を比較 |
| データ操作 | data versioning → 07, 15, 18, 19, 22, 23 | 契約revision、rate snapshot、event upcasting、plugin/frontend/contract version。新旧readerの互換性と保持コスト |
| 認証・セキュリティ | authentication/authorization → 全25、tenant isolation → 02〜25 | synthetic local identity/membership、ID衝突、server-derived context、cross-tenant read/write拒否 |
| 認証・セキュリティ | RBAC → 05, 11, 13; ABAC → 07 | viewer/editorや承認者、文書属性の許可・拒否。全アプリへ不要なrole体系を広げない |
| 認証・セキュリティ | Pool/Bridge/Silo/Cell → 05/06/07/11 | 共有row、schema/role、dedicated stack、cell+cell-internal poolingの隔離強度・費用 |
| 認証・セキュリティ | rate limiting → 12 | tenant単位の小さいlocal quota、429相当と回復。分散global quotaを実装しない |
| 認証・セキュリティ | audit log → 05/06/07/13/18/21 | actor/tenant/時刻/操作/結果/状態差分。event streamと監査logの目的差、本文・secretを記録しない |
| 整合性 | Command / Query (CQRS) → 17 | 1つのwrite modelから遅延projectionを読む。read/write分離とprojection rebuildの複雑さ |
| 整合性 | state machine/approval → 13, 16, 21, 25 | 許可遷移表、無効遷移の拒否、承認・補償・処理状態の観察 |
| 整合性 | transactions → 01, 03, 04, 05, 17 | transaction boundary、DB constraint、rollback、共有DBと独立serviceの範囲 |
| 整合性 | optimistic locking → 01/02/03/13/16/18; pessimistic locking → 04/24 | 同一resourceへの2更新を実DBで競合させ、lost update/二重予約を防ぐ |
| 整合性 | idempotency → 03/08/09/10/17/18/21/23/25 | operation/event keyと同一payloadの再送、異なるpayload再利用の拒否。key保持期限は教材固有 |
| 整合性 | mutual exclusion → 03/24 | 共有stock/seatを同時操作し、制約またはatomic entry updateで1件だけ成功 |
| 整合性 | eventual consistency → 09/10/17/25 | event/job後の遅延・重複・再構築を画面と保存状態で観察 |
| 整合性 | Saga/compensation → 21 | 参加者のlocal transaction後に障害を注入し、逆操作と再開可能な進捗を確認 |
| 整合性 | Transactional Outbox/inbox → 08/10/17/21/25 | DB更新とoutboxを同じTxへ保存し、publish/ackの重複や停止後再開を試す |
| 通信・処理 | synchronous/asynchronous、REST/gRPC → 10 | 1つの内部操作でJSON/HTTPとIDL/protobufの契約・操作負荷を比較。性能優位を数値で断言しない |
| 通信・処理 | Pub/Sub → 09; message queue/background job worker → 08/25 | durable consumer/workerが独立に進む。ack、lease、重複、停止を観察 |
| 通信・処理 | scheduled task → 20 | clock依存のない手動triggerで1回のbatchを実行し、重複run・停止・再開を確認 |
| 通信・処理 | WebSocket → 11; SSE → 08 | chat更新とjob progressの一方向/双方向性・再接続の差。ブラウザ自動化は既定の隔離方針に従う |
| 通信・処理 | local webhook → 23 | 同一compose network内のmock receiverだけを利用し、署名、重複、応答失敗、再送を確認 |
| 通信・処理 | retry/exponential backoff、timeout/circuit breaker、Dead Letter Queue (DLQ) → 08/09/10/21/25 | retry上限、短いローカル待ち時間、再試行停止、poison message隔離・手動再投入を観察。無限retryは禁止 |
| 性能・拡張性 | cache/cache invalidation → 12 | hash+transform versionのprocess/local file cache。version更新で古い結果を避ける。Redisを追加しない |
| 性能・拡張性 | connection pooling → 04/06; database indexes → 05/06 | 接続再利用・schema別pool、tenant filterに合うindexとEXPLAINを比較 |
| 性能・拡張性 | load balancing/horizontal scaling → 10/11/24 | 10は2つのlocal stateless replicaへの小さなrouter、11はcell routing、24はpartitioning。LB・routing・shardingを同義にしない |
| 性能・拡張性 | feature flags → 03/22; plugin mechanism → 19 | 少数のlocal flagとversioned plugin contract。権限の代替にせず、停止時の影響を観察 |
| 性能・拡張性 | failure isolation/bulkhead → 10/11/19/22/25 | service/cell/plugin/frontend/worker単位の故障注入。共有DBや同一processなど残る故障範囲も示す |

### 要求外だが追加する共通学習項目

| 追加項目 | 配分 | 追加理由 |
| --- | --- | --- |
| stable cursor pagination | 01/05/06で比較、全教材は安定順序と上限が必須 | 深いoffsetの負担、sort tie-breaker、走査中にデータが変わる場合の欠落・重複を体験する |
| expand/migrate/contractによるschema・API進化 | 04/06/17/23 | versioned clients/store間を段階移行し、互換性と撤去時期を説明する |
| bounded backpressure/load shedding | 10/20/25 | queue/workerだけに仕事を積まず、過負荷時の拒否・待ち・低優先度処理停止を区別する |
| request/event/tenant correlation IDs | 全25 | ログへ秘密や本文を出さず、入口からDB・worker・失敗まで人が追跡できるようにする |

実際のレート上限、再試行回数、timeout、企業採用の構成をそのまま教材の既定値にしない。参照時点と対象サービスを[SOURCES.md](SOURCES.md)に残し、実装開始時には公式仕様を再確認する。完了条件は、coverage行があることではなく、個別計画の演習・trade-off・検証で学習を体験できることである。
