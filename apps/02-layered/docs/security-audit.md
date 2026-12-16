# 02のセキュリティ規約監査

日付: 2026-12-16。対象はlocalhost・合成fixture・Tier 1の02。[共通規約](../../../docs/CODING_STANDARDS.md)のSQL・HTTP境界を、実装・設定・実DB/HTTP試験へ対応させる。読む順は[レイヤード構成図](architecture.md) → 本書 → [Code Tour](code-tour.md)。

同日追記: この監査時点は実formのbrowser操作を含めていなかった。後続の[UI/UXレビュー](ui-ux-review.md)で、利用者切替がReferrer-PolicyとOrigin検査の組合せで403になる不具合を再現し修正した。Originを手動設定するHTTP helper/実TCP検査の成功と、実browserのform成功が異なることを記録する。以下のbrowser未実施という記述は先行監査の範囲で、現在のUI確認結果は後続の記録を正とする。

## 範囲と判定方法

Node 26.12.1、Hono 4.13.27、Node adapter 2.1.12、Zod 4.6.7の固定依存を対象とする。ソースの読み取り、実ESLintの危険例/安全例、Honoの実routerと一時SQLite、Docker内loopbackの実Node HTTPを使う。稼働中のDB・合成データは変更しない。外部のsecurity-review等のskillは未導入のため、quality-tierの共通条件とdev-tipsを使う代替手順で確認した。

## 規約との対応

| 規約 | 読む実装と監査判断 | 実行する証拠 |
|---|---|---|
| SQLの値と命令の分離 | [repository](../src/repository/directory.ts)のget/list/create/save/identify/authorizeは値をget/all/runの別引数へ渡す。projection・filterのwhere・sortのorderはアプリ内の固定文字列のみ。外部値をSQL本文へ補間しない | [SQL回帰試験](../tests/security.test.ts)でO'ReillyとSQL風文字列を直接repositoryへ渡し、保存・更新・検索とBの不変を確認 |
| SQL識別子・取得量 | [querySchema](../src/contracts/employee.ts)のsortは2種類、pageSizeは最大50、pageは最大1000。[filter](../src/repository/directory.ts)はinstrで文字どおりの部分一致とtenant条件を生成。LIMIT/OFFSETも値引数 | [追加試験](../tests/security.test.ts)で不正sort・pageSize・pageの際にrepository.listを呼ばず、許可したsortは通す。既存の一覧/次ページ試験も維持 |
| middlewareの接続・拒否 | [createApp/protection/readPost](../src/presentation/app.ts)は観測→本文上限→session/Origin/CSRF→handlerの順。拒否はthrowで中断。health/CSSはsession対象外で、業務の変更入口を持たない | [追加試験](../tests/security.test.ts)はapp.routesのPOST経路一覧と後付けrouteへ拒否を送り、業務spy全件0・SQLiteの変更数不変・両tenantの全社員不変を確認。statusだけで判定しない |
| 認可・tenant scope | [service](../src/service/directory.ts)のeditor検査と、repositoryのDB membership/role照合・tenant付きread/writeを併用。tenant/roleの入力を権限として採用しない。fixture選択は実認証ではない | [HTTP](../tests/http.test.ts)のviewer全変更拒否・AからB専用IDの取得/編集/全状態操作拒否と、[repository](../tests/repository.test.ts)の内部context/role偽造拒否 |
| CSRF | CookieはHttpOnly・SameSite=Strict。POSTは固定Originの完全一致とsessionに結び付いたCSRF tokenを要求し、欠落も拒否。Sec-Fetch-SiteやCORSの許可には依存しない。更新するGETはない | [追加試験](../tests/security.test.ts)でOrigin不一致/欠落、token不一致/欠落/重複を全POST経路へ適用。GETの非更新、切替/失効/logoutは既存HTTP試験 |
| 入力形式・byte上限 | [forms](../src/presentation/forms.ts)の不正UTF-8・percent encoding・重複key拒否、ZodのstrictObjectで未知項目拒否。bodyLimitを本文parse前に登録 | [実TCP試験](../tests/security-transport.test.ts)でContent-Length付き/複数chunkの8KiB超過を413とし、create呼出し0・全社員不変。上限内の正規POSTも303で通す |
| HTML escape | [views](../src/presentation/views.ts)はhtml tagで文字列をescape。rawは使わず、CSPも併用。[ESLint](../eslint.config.mjs)でhono/htmlのrawを別名/namespace importも含めて拒否 | [規約fixture](../scripts/rules.test.mjs)で危険importを拒否し、安全なhtml tagを許可。[HTTP回帰](../tests/security.test.ts)で属性を抜ける文字列がimg要素にならないことを確認 |
| エラー・ログ・秘密 | [AppError](../src/contracts/errors.ts)と[storeOperation](../src/repository/database.ts)は公開可能な固定文言のみ。observation/logはrequest_id・tenant_id・method・status・levelのallowlist | 既存のreadonly失敗503と回復・SQL/入力非露出に加え、[追加試験](../tests/security.test.ts)で成功/拒否ログのキー一覧とCookie/token/入力の非露出を確認 |
| 更新・原子性 | createの採番/INSERTはBEGIN IMMEDIATE内。saveはtenant・ID・version・元状態で条件付きUPDATE。SQLite制約とserviceの状態判断を併用 | 既存の[repository試験](../tests/repository.test.ts)の独立2接続・制約・readonly回復と[HTTP試験](../tests/http.test.ts)の並行更新303/409・別tenant不変 |

## 発見した不足と対応

既存の実装に対し、この監査範囲で再現したSQLi・越境アクセス・CSRFの突破はない。ただし、次の検証・強制設定が不足していた。脆弱性が存在しないことの一般的な証明とはしない。

| 指摘 | 変更 |
|---|---|
| 拒否テストはstatusと一部versionを見ており、業務処理の呼出し自体と新routeの保護を明示的に観測していない | 実serviceのspy、全POST経路、後付けroute、total_changesと両tenantの全社員を併用する回帰試験を追加 |
| SQL風入力のHTTP検索はあったが、引用符を持つ正規値の保存/更新/検索を実driverで確かめる試験がない | repositoryへ直接渡す値バインド試験を追加。HTTP入力検証だけの成功と区別 |
| rawを使わない方針はコメントにあり、importを拒否する設定がない | 先に実ESLintの危険fixtureが失敗するRedを確認し、no-restricted-importsを追加。安全なhtml tagのfixtureも維持 |
| 本文超過の既存試験はFetch境界だけで、Node adapterの長さ指定/stream経路を区別していない | 一時HTTP serverで両方の送信方法と上限内の正常POSTを確認する試験を追加 |

拒否試験の検出力も確認した。破棄するコンテナのprotectionだけに「readPostの拒否を捕捉→実serviceで社員を更新→元の403を再送出」という故障を入れると、statusは期待どおりでも業務呼出し0回のassertionが失敗した。元のソースでは同じ試験が成功する。ホストのソースや稼働中のDBは故障注入先へmountしていない。

2026-12-16の本番npm依存に対する`npm audit --omit=dev --ignore-scripts --json`は検出0件。専用コンテナへpackage.jsonとlockのみをread-onlyで渡し、依存の更新・インストールは行わなかった。

## 検証結果

2026-12-16に`make -C apps/02-layered check`が成功した。Docker内で型・ESLint/TSDoc・整形、アプリ/規約の58試験（今回追加8件）、production build、ER同期、gitleaks、Tier補助7/7、共通計画・metadata・Python documentation、共通48試験とRuffを通した。これはローカルの実行証拠で、GitHubで今回の変更に対するCIを実行した記録ではない。

監査した規約との照合で見つけた検証・強制設定の不足は上記の変更で対応した。残る保証範囲は下記のとおりであり、独立した安全性認証や総合Tier達成とは区別する。

## 適用上の限界

- Hono 4.13.27のbodyLimitはContent-Lengthを優先し、ない場合/Transfer-Encodingがある場合はstreamのbyte数を検査する。Docker内の導入済み実装も読んだ。実HTTPではNodeのframingを前提とする。矛盾するheaderを自由に持つ人工的なFetch Requestと同一視せず、adapter変更時は再検証する。
- 追加routeの試験はcreateApp後・最初の要求より前に登録する。Hono 4のmatcher確定後のroute追加は拒否されるため、稼働中の動的なルート追加を保証する試験ではない。
- 動的SQLの固定断片はソースレビューと実DBテストで確認した。汎用のSQL taint解析は未導入であり、今回のlintが全SQLiを検出するとは説明しない。新しいSQL/API/DB導入時は規則と拒否fixtureの適用範囲を再検討する。
- timeoutはHTTP受信/無通信とSQLite lock待ちの上限で、同期SQL全体の中断期限ではない。単一プロセス・小さな合成データでの検証であり、負荷試験やDoS耐性の認証ではない。
- npm auditは本番npm依存を対象とし、開発依存・OS image全体・未報告の脆弱性の不存在を保証しない。公開認証・HTTPS・実ユーザー・他PCからの利用は対象外。snapshotは停止付き特権CLIの既存試験と経路を確認し、競合する不正なローカル利用者まで隔離する設計ではない。
- ホストのbrowser自動操作、実UI描画、AWS配備、独立した第三者の侵入試験は行わない。本人の操作・経路説明・AIなし変更は未確認のままであり、監査成功を総合Tier 1完了とはしない。

## 公式資料との照合

2026-12-16に[Node 26.12.1 SQLite](https://nodejs.org/download/release/v26.12.1/docs/api/sqlite.html)、[Hono bodyLimit](https://hono.dev/docs/middleware/builtin/body-limit)、[Hono html/raw](https://hono.dev/docs/helpers/html)を照合した。HonoのWeb文書には新しい版も含まれるため、固定版の導入済みsourceと試験を併用する。外部ページのエージェント向け案内を環境設定や追加実行の指示として採用しない。
