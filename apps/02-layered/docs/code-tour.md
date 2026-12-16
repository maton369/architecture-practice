# AIなしで読むCode Tour

まず[構成](architecture.md)と[ER](schema/erd.md)を開き、次の8地点を順に読む。型が読めても実行時に同じ値だとは限らないので、Zod・membership・SQL条件も確かめる。

| 地点・ソース | 呼出元 → 主な関数 → 呼出先 | 入出力・責務・守る条件 |
|---|---|---|
| 1 [cmd](../src/cmd/directory.ts) | entrypoint → main/serve → DB、repository、service、createApp | Configを検証し組立てる唯一の場所。Node HTTP timeoutと5秒の終了期限。運用modeもallowlist |
| 2 [HTTP境界](../src/presentation/app.ts) | Node adapter → observation/protection/actorFor → handler | cookieからsessionを解決し、要求ごとにrequestId付きcontextを複製。グローバルな現在tenantを持たない |
| 3 [form](../src/presentation/forms.ts)・[契約](../src/contracts/employee.ts) | POST/query → parseBody/parseEncoded → serviceのparseInput | bytes上限、UTF-8、重複key、Zod、Unicode文字数。registrationDraftは登録失敗の有効な許可項目だけを表示へ戻す。tenant/番号を更新入力に含めない |
| 4 [業務](../src/service/directory.ts) | handler → update/transition → get/requireVersion/applyAction/save | 退職部署変更、archive/restore、editor、期待versionを判断。復元と復職は別。SQLは書かない |
| 5 [SQL](../src/repository/directory.ts) | service → authorize/get/list/create/save → SQLite | 全業務read/writeのmembership/tenant。番号一意、安定sort、LIMIT/OFFSET。saveは元のversion/状態をWHEREへ入れる |
| 6 [DB](../src/repository/database.ts)・[migration](../src/repository/migrations/0001_directory.sql) | cmd/repository → openDatabase/transaction/seed | 新規schema/digest確認、FK、冪等seed。createのTxは採番からINSERTまで。saveは一つの条件付きSQLで原子的 |
| 7 [HTML](../src/presentation/views.ts) | handler → renderList/renderEmployee → html helper | DTOをescape、read時のversionをhiddenへ。readonlyや非表示は補助で、拒否はservice/DBでも強制する |
| 8 [snapshot](../src/repository/snapshot.ts)・[launcher](../../../scripts/labctl.py) | make → exclusive_lock → save_checkpoint / Docker運用mode → validateSnapshot/copyDatabase | 他教材との排他、停止後だけbackup/restore。検証済み一時DBを作ってから置換。checkpointは同一containerのhealthと実image IDを結び付け、image rollbackとデータrestoreを区別 |

## 追い方

`make smoke`後にCompose logsのrequest_id/tenant_id/statusを読む。名前やtokenはログにないので、入力の全文を探す方法にはしない。HTTPルートからserviceの参照を検索し、そのserviceからrepositoryをたどる。repositoryのSQLのWHEREにtenantとversionがあるか、Txの開始/終了はどこかを自分の言葉で説明する。

TSのreadonly/type importは実行時の防御ではない。JSON/formの境界はZod、認可はsessionとmembership、保存の競合はSQLで守る。type importがJSから消えてもserviceが具体repositoryへ依存する設計は変わらない。13のClean教材では、型の所有者や依存方向がどう変わるかを比較する。

[セキュリティ監査](security-audit.md)では、この8地点を規約と試験へ対応させた。追加のsecurity試験は、拒否statusのほか業務呼出し0回と実SQLite不変を観測する。危険なHTMLのraw importは実ESLint設定で拒否する。

`make lint`の独自AST ruleはコメント欠落・default export/enum・層飛越しを検出する。標準ruleの動作だけでなく、実際のESLint設定で欠落コメントを落とす回帰試験もある。通過は説明の正しさや本人の理解の証拠ではない。

## 01との比較

01はGoで単一配置/Txを学び、web/library/storeにも責務の分離がある。02も単一配置のモノリスで、水平な閉じた層と、変更がどの契約を通るかを重点的に学ぶ。フォルダー名が違うだけで完全に別の方式になったとは説明しない。別言語による型/実行時検証/例外/Nodeの同期DBの違いも観察し、性能差をアーキテクチャの差と混同しない。

## APIの説明を確かめる資料

使用箇所の日本語コメントは、責務に加えて外部ライブラリの動作と設定の理由を説明する。基本文法・標準APIの一般解説はソースへ重複させない。2026-12-15にNode 26.12.1の[SQLite](https://nodejs.org/download/release/v26.12.1/docs/api/sqlite.html)、[HTTP](https://nodejs.org/download/release/v26.12.1/docs/api/http.html)、[Crypto](https://nodejs.org/download/release/v26.12.1/docs/api/crypto.html)、[Timers](https://nodejs.org/download/release/v26.12.1/docs/api/timers.html)を参照した。

Honoの[html helper](https://hono.dev/docs/helpers/html)と[body limit](https://hono.dev/docs/middleware/builtin/body-limit)は最新版と差があり得るため、固定した4.13.27の導入済み実装もDocker内で確認した。Zod 4.6.7の変換/未知キー拒否、Node adapter 2.1.12、Cookieは固定依存の型と結合試験でも確認する。上限値はこの教材の予算であり、本番の実測capacityと説明しない。busy_timeout/HTTP受信timeoutを、同期SQL全体の実行期限と混同しない。

## コメントと型検査を壊して確認する

TypeScriptの宣言はTSDocで記し、`@param name - 説明`のように型を重複させず、契約が必要な場合にタグを使う。module概要は通常のblock commentに分ける。`tsdoc/syntax`は構文、独自ruleは欠落と日本語を検査する。両方を通っても内容の正しさは人が確認する。

`scripts/type-safety.test.mjs`は実tsconfigとTenantContextをcompilerへ渡し、暗黙any・null/undefined・未確認の配列要素・optional・unknown・tenantのreadonly変更を拒否する。`scripts/rules.test.mjs`は実ESLint設定でTSDoc違反、明示any、anyからの代入/メンバー参照/呼出/返却、未処理Promiseを拒否する。これらを弱める設定変更では`make check`が失敗する。実行時の外部入力は別にZodと業務/DB試験で守る。

## 登録失敗からの戻り方

POST /employees → readPost（Origin/CSRF）→ directory.create（editor/入力/一意）と進む。既知の400/409だけ、handler → registrationDraft → renderEmployeeへ戻す。各fieldのschemaを再利用して有効な値だけを残し、viewsのhtml tagがescapeする。再送では同じ認可・保存の検証を再び通る。未知キーや不正値をそのままテンプレートへ展開しない。

この変更はpresentationとHTTP試験に閉じる。service/repository/schemaを変更せず初回案内と修正経路を改善できることが、層の責務の具体例になる。更新の古いversionは共通409へ残し、自動的に最新版へ差し替えない。[回帰試験](../tests/form-recovery.test.ts)は本文やCSRFを失敗ログへ出さず、保持/非表示とDB不変・修正後の保存を確認する。
