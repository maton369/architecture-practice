# 規約の対応と検査

確認日: 2026-12-14。`~/.claude/CLAUDE.md`の共通開発規約を[ルートAGENTS.md](../AGENTS.md)へ反映した。グローバルの`~/.codex/AGENTS.md`にも同じ共通規約が既にあるため、ホーム配下の設定は変更していない。01の[CLAUDE.md](../apps/01-monolith/CLAUDE.md)と[AGENTS.md](../apps/01-monolith/AGENTS.md)はTier・stackを揃え、共通規約を参照する。

読む順はルートAGENTS.md → アプリのAGENTS.md → 仕様・Code Tour → 検査設定。業務ルール・構成の判断は仕様とADRを正とし、規約の同期を理由にモノリスを別方式へ変更しない。

SQLファイルと埋込みSQLは[SQL規約](SQL_STANDARDS.md)に従う。書式・命名・制約・日本語の責務/判断コメントと、SQLFluffによる03の検査範囲をそこへ集約する。

| CLAUDE由来の方針 | リポジトリでの対応・確認 |
| --- | --- |
| TDD、既存要件を先に調査 | [01 tasks](../apps/01-monolith/docs/spec/tasks.md)と実DB/HTTPテスト。振る舞いを変える場合は失敗する試験を先に確認。今回の整理は既存の振る舞いを維持するリファクタリング |
| 関心・状態とロジックの分離、厳密な契約 | web → library → store、Actor・DTO・SQL schema。依存方向を[check_boundaries.py](../apps/01-monolith/scripts/check_boundaries.py)で検査 |
| 可読性、機械化できる規約は設定へ | 下表のlint/formatter。閾値緩和・除外・disableで違反を回避しない |
| コメントは理由と契約、判断は文書へ | Goは名前付き関数・method・typeに識別子から始まる日本語doc commentを付け、Pythonはmodule・class・functionにGoogle形式の日本語docstringを付ける。AST checkerでprivate・nested・test宣言も検査する。コメントの有用性・正確さ・「なぜ」は人がレビューする |
| AIなしで理解・修正、未確認事項の明記 | [変更演習](../apps/01-monolith/docs/exercises.md)と[品質記録](../apps/01-monolith/docs/quality.md)。自動試験の成功を本人の理解の証拠としない |
| browser操作 | 2026-12-16ユーザー指示でVM必須条件を廃止。既存MCP/Playwrightの新しい一時context・合成データ・対象origin限定で操作し、個人profile/資格情報を使わない。承認・sandboxと外部内容を信頼しない条件は維持。READMEの構成図と実UI画像を区別 |

### コメント品質の検出限界

01の`.golangci.yml`は`revive`の早期return・error flow・引数数・命名などを検査するが、重要なprivate関数にコメントがあるか、コメントが設計意図として正確かは保証しない。lint/testは実装の一部の規則・振る舞いを検査するもので、コメントの意味は人がコードと契約を照合してレビューする。今回[main.go](../apps/01-monolith/cmd/library/main.go)の`run`・`health`・`serve`でこの差を確認し、検証済みの理由と契約をコメントに追加した。関数ごとの定型コメントは追加しない。

### 学べるコメント（全言語共通）

利用者がコードを読みながら、外部ライブラリ・フレームワーク・設計パターン・セキュリティ・運用の判断を理解できるようにする。上の「形式」の規約に加え、コメントの中身を次のようにする。Go/TypeScriptに限らず、今後使う言語すべてに適用する。詳細と例はhuman-maintainability skillの`learning-comments.md`。

- 基本文法（変数・分岐・ループ・関数・型・ジェネリクス・async/await等）と、標準ライブラリのAPIの説明（例: `signal.NotifyContext`、`errors.Join`、`context.WithTimeout`が何をするか）は書かない。コメントはエージェントがコードを読むたびにトークンを使うため。学びたいときは会話で聞くか`/coding-practice`を使う
- 標準ライブラリを使ったコードでも、この実装でなぜその使い方をしたか（期限の値、別の書き方を選ばなかった理由）は書く
- 外部ライブラリ（例: Zod、modernc.org/sqlite）は、ライブラリが担う責務と保証、アプリ側で実装する範囲、固有の制約、選んだ理由を書き、プロジェクト独自の処理と区別できるようにする
- フレームワーク（例: Honoのmiddlewareの実行順序と`await next()`、Context.set/getのリクエストスコープ、net/httpのHandler）は、誰がいつ呼ぶか・context・エラーの伝わり方・暗黙の処理を書く
- パターンは検索できる正式名称（Graceful Shutdown、Repository、Middleware、Idempotency、Rate Limiting等）と採用理由を書く。当てはまらない名前を付けない
- セキュリティ・運用のコードは、防ぐ攻撃や障害、仕組み、対策の効き方、保証できない範囲、外したときの影響を書く。「安全のため」で済ませない
- 主要なファイルの冒頭には、責務・アーキテクチャ上の位置・主な呼び出し元と依存先・処理の流れ・他ファイルとの分担・外部システムとの接続を書く
- タイムアウト・上限・有効期限・レート制限などの値は、意味と理由を書く。根拠が無い暫定値はそう明記し、根拠を作らない
- 説明は日本語。正式な技術用語・API名・パターン名は英語も併記して検索できるようにする。APIの仕様と今回の実装意図、事実と推測を分ける
- 仕様は使用中の版（lockfile・go.mod・型定義・インストール済みのソース・公式ドキュメント）で確かめる。確かめられない仕様は断定しない。セキュリティ上の保証を誇張しない
- 量を増やすことが目的ではない。同じAPIの説明は繰り返さない。説明のためだけに実装を変えない。実装を変えたらコメントも同じ変更で直す
- 実装を終える前に、未知のAPI・フレームワークの実行順序・パターンの目的・依存関係・セキュリティの理由・リソースの生成から解放とエラー時の挙動を、コメントから理解できるか確認する。lint合格はこの確認の代わりにならない


今後のコメントは、ユーザーが01のmain.goへ記した[説明形式](COMMENT_STYLE.md)に揃える。01・02と後続教材に適用し、言語別の記法・検査は以下を維持する。

## 01の強制設定

| 対象 | 設定と実行 |
| --- | --- |
| Goの型・API・誤用 | `go vet ./...`と[.golangci.yml](../apps/01-monolith/.golangci.yml)。標準ルール＋bodyclose/errorlint/noctx/modernize |
| Goの可読性 | funlen: 60行/40文、nestif: 4以上、gocyclo: 10以上、gocognit: 15以上を検出。reviveで早期return・error flow・真偽値引数・引数4個上限・命名を検査。テストも対象 |
| 整形・import | gofmt/goimportsの差分を拒否。HTML/CSSは[Prettier設定](../tools/formatting/prettier.json)とGo template pluginで検査 |
| 再現性・秘密 | `go mod tidy -diff`、gitleaks、固定版とchecksum。整形用npm依存は[package-lock.json](../tools/formatting/package-lock.json)で固定し、`npm ci --ignore-scripts`で取得 |
| Tier metadata | [check_quality_tier.py](../apps/01-monolith/scripts/check_quality_tier.py)から[repository baseline](../scripts/check_quality_baseline.py)と[固定済みTier checker](../scripts/check_tier.py)を実行。個人のSkillがなくてもCIで同じ補助検査を行う。存在検査を総合Tier合格と混同しない |
| Python・計画 | [ruff.toml](../ruff.toml)でGoogle pydocstyleを検査し、rootの単体テストと[check_plan.py](../scripts/check_plan.py)で構造・参照を検査 |
| Go・Pythonのdocumentation | `go run ./scripts`と`python3 scripts/check_python_docstrings.py <repo-root>`でfirst-partyの全module・named class/function/methodとtestを検査。PythonはRuffのGoogle pydocstyle、Goは識別子prefixも検査 |

### 言語別doc commentの契約

- Pythonは全first-party module、named class/function/methodに三重double quoteのGoogle形式docstringを付ける。private・nested・testも対象。module docstringのみimport前に置く。`Args`・`Returns`・`Raises`は型注釈や本文で分からない契約を説明するときだけ付け、Google形式のsummaryはASCII periodで終える（Ruff `D415`）。
- Goは全first-party named type/function/methodに識別子から始まる日本語doc commentを付ける。private宣言とtestも対象。ファイル概要はimport後に複数行commentとして置き、宣言commentとは区別する。anonymous function literalは独立宣言として扱わない。
- Goのdoc commentに`Args`等の固定見出しや、全parameter/local variableの列挙は要求しない。型や識別子から明らかでない入力の意味、戻り値・error条件、副作用、HTTP応答など契約に関わるparameterは文章で説明し、ローカル変数の説明は必要な理由がある場合だけ書く。
- 生成物、third-party/vendor、repository build/cache/VCS directoryは両checkerの対象外。Python checkerは構文error・欠落位置を、Go checkerはparse error・欠落・prefix違反をfailureとして報告する。
- 新しい言語を追加する前に、idiomaticな書式、named宣言とtestのcoverage、生成物・依存物の除外、静的検査方法を本書と関連Skillへ追加する。完全な静的検査が不可能なら、その限界と人によるreviewを明記し、検査済みとは扱わない。Go/Pythonの書式を他言語へ流用しない。
- checkerとlintはdoc commentの存在・一部の形式だけを確認する。責務、業務契約、理由、正確さ、有用性はコードとテストを照合して人がreviewする。

規範の出典は[Google Python Style Guide: Comments and Docstrings](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings)、[Go Doc Comments](https://go.dev/doc/comment)、[Ruff pydocstyle rules](https://docs.astral.sh/ruff/rules/#pydocstyle-d)、Python標準の[ast](https://docs.python.org/3/library/ast.html)とGo標準の[go/ast](https://pkg.go.dev/go/ast)・[go/parser](https://pkg.go.dev/go/parser)。言語固有の書式は各言語の公式仕様を優先する。

readable-codeの関数50行は分割の目安であり、Go設定は空白を含む行数60・文数40を上限に採用する。閾値以内でも責務が複数ならレビューで分割する。02ではTypeScriptを導入し、型付きESLintとtscをDocker内で実行する。Reactは採用しない。01のNode/npmはHTML/CSS整形用でruntimeには含めない。02はNodeをruntimeに含め、開発toolもDocker内だけで使う。既存のホストbrowser MCPは上表の方針で利用し、操作できた範囲だけを検証済みとして記録する。

## 今回の修正と判定範囲

可読性ルールを追加すると6件の違反が出た。HTTP入口・snapshot復元の下位処理を分割し、返却の引数を`ReturnRequest`へまとめ、テストのDB close処理を共通化した。未使用の`view.Notice`を除去し、HTML/CSSを整形した。templateはhead/header/footerをそれぞれ閉じた断片とし、各画面がhtml/body/mainを所有する。CSRF抽出試験は属性間の改行も受け付ける。

主要な不変条件は貸出の一意性、所有者限定、返却再送の安全性、snapshotの検証と置換、HTTP境界の拒否順序。既存の実DB・HTTP・race試験で確かめる。追加ルールを緩めず0件にすることと、本人が説明・修正できることは別の条件である。

Tier 1の補助検査7/7はファイル・設定の存在確認を含む。Gitコミットの実在、ASVS全項目の適合、本人の理解まで証明しない。現在はgo.sumとpackage-lock.jsonを含む単一リポジトリをcommit/push済み。本人の操作・理解は未確認のため、Tier 1総合完了とは宣言しない。判定の正本は[01品質記録](../apps/01-monolith/docs/quality.md)。

## 02のTypeScript/TSDocとDocker規約

2026-12-15ユーザーがTypeScript/Node.js/Hono/SQLite、開発・検査・実行のDocker必須を選択した。ホストにappのnpm依存を導入しない。

- 全first-party TypeScript moduleは通常の`/* @file 日本語の役割 */`をimport後・最初の宣言前に持つ。全named function、constに代入するnamed arrow/function、class/method、type alias/interface、private/test helperは`/** ... */`の日本語TSDocを持つ。`@param`/`@returns`/`@throws`は型だけでは分からない契約がある場合に使う。field/local変数の全列挙はしない。
- 匿名のtest callbackは独立したnamed宣言と数えず、日本語のシナリオ名をnode:testのtest/it/describeに付ける。生成物・node_modules・third-partyは対象外。設定JS/mjsにもmodule概要とnamed helperの契約を記す。
- `eslint-plugin-tsdoc`の`tsdoc/syntax: error`でTSDocの構文・未知タグを検査し、module概要とJavaScriptのJSDocはTSDoc対象へ混ぜない。`@param name - 説明`を使い、TypeScriptで既知の型をタグへ重複記載しない。
- [独自ESLintルール](../apps/02-layered/scripts/rules.mjs)はdoc commentの存在・日本語の有無とimport/re-exportの層契約を検査する。責務や理由の正確さ、複雑なfield契約の意味までは証明しない。検出能力はrules.test.mjsの違反/正常fixtureで試験する。
- [ESLint設定](../apps/02-layered/eslint.config.mjs)は組込みの早期return・const・厳密比較等、typescript-eslint recommendedTypeChecked、独自ASTのnamed export/enum禁止・コメント/層を組み合わせる。全testも対象。React/JSXを使わないためhooks/jsx-a11yは対象外で、HTMLのlabel等はHTTP/ソースと目視で確認する。
- ESLint configだけのdefault exportはツールの仕様。アプリのTypeScriptではdefault exportを禁止する。環境変数はconfig.tsで一度検証し、他の実行コードで直接process.envを参照しない。
- HonoのHTML escapeを省略するrawは、no-restricted-importsで別名/namespace importも拒否する。安全なhtml tagを許可するfixtureと危険importを拒否するfixtureを、実ESLint設定で検証する。規約監査とSQL・HTTPの検証範囲は[02監査書](../apps/02-layered/docs/security-audit.md)に記録する。
- make checkはDocker内でtsc --noEmit、eslint --max-warnings 0、Prettier、node:test、ER同期、gitleaks、rootのPython AST/Ruff/単体試験/計画検査を実行する。テスト成功と本人の操作・理解は別に記録する。

TypeScriptの形式は[TSDoc公式](https://tsdoc.org/)と[構文検査plugin](https://github.com/microsoft/tsdoc/tree/main/eslint-plugin)、JavaScriptは[JSDoc公式](https://jsdoc.app/about-getting-started)、型情報付きlintは[typescript-eslint](https://typescript-eslint.io/getting-started/typed-linting/)を参照。runtime/本番依存と開発toolはmulti-stageで分ける。

2026-12-16: 02の型安全性は設定名の存在だけで判定しない。実tsconfig/実契約を使うcompilerの拒否試験と、実ESLint設定を使うunsafe系/Promise/TSDocの拒否試験を`make check`で実行する。CIのchecks02も同じ経路を使う。型検査では外部入力の妥当性や認可・業務整合性まで証明しないため、Zod/実SQLite試験を併用する。SkillsのTier 1静的補助検査7/7とは別の証拠として記録する。

## SQL・HTTP境界のセキュアコーディング

2026-12-16追加。Go・TypeScriptと今後採用する言語に適用する。共通条件はSkillsのquality-tier、APIごとの差分と公式出典はdev-tipsの`language-security.md`に集約する。SQL・HTTP・ブラウザー資格情報がない機能は、適用しない理由を設計に残す。

- SQLは固定文とdriver/ORMの値引数を分離する。入力の連結・通常の文字列補間・手製escapeに頼らず、先に入力を埋めた文をprepareすることも禁止する。列名・テーブル名・ASC/DESCは値バインドできないため、アプリ側の固定マッピングから選び、未知キーを拒否する。[Go公式](https://go.dev/doc/database/sql-injection)、[OWASP](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html)
- GoはQueryContext/ExecContext/QueryRowContext等へ値を別引数で渡し、placeholderは採用driverに合わせる。TypeScriptも採用SQLite APIの引数バインドを使う。Prismaの直接のtagged templateやEF CoreのFormattableStringはAPIが値を分離するため、通常の補間済み文字列と区別する。Rawという名前だけで安全性を決めない。[Prisma公式](https://www.prisma.io/docs/orm/prisma-client/using-raw-sql/raw-queries)、[EF Core公式](https://learn.microsoft.com/en-us/ef/core/querying/sql-queries)
- middlewareは実際のrouter/serverへ接続し、登録順・path・sub-router・例外を確認する。拒否時は応答後に終了し、下流を呼ばない。入口からstatusに加えて業務呼出し0回・保存状態不変を試験し、新ルート追加時も保護漏れを確認する。
- actor/tenantはサーバー側で検証し、対象リソース・操作の認可をservice/policy/データアクセスでも行う。入力のtenant/ownerをそのまま信頼せず、scopeを掛けた取得・更新・削除で他者アクセスを拒否する。SQLi防御・UUID・型チェックは認可の代わりにならない。
- Cookie等の自動送信資格情報を使う変更操作にはCSRF防御を適用する。GET等に更新を載せない。Go 1.26.12のCrossOriginProtectionはGET/HEAD/OPTIONSとSec-Fetch-Site/Origin両方の欠落を許可するため、信頼元・bypass・欠落時のtoken等の方針を仕様と試験に残す。既存のtoken防御を規約同期だけで削除しない。[固定版の実装](https://github.com/golang/go/blob/go1.26.12/src/net/http/csrf.go)
- body上限は読み込み/parse前、取得上限はDB取得時に掛ける。Content-Type・形・更新可能項目も検証し、HTMLは出力文脈に合うescapeを使う。公開エラーへSQL/stack、ログへtoken/Cookie/秘密やbody全体を流さない。

検証は、採用する実DB/driverで引用符入りの正規値とSQL風入力、安全な固定SQL断片、未許可sort、他利用者/他tenantの取得・更新・削除、適用するCSRF・入力上限の拒否を扱う。APIの形式検証でSQL風入力を拒否する場合も、保存層で値バインドを別に確認する。SQLiはmockの引数一致だけ、拒否はstatusだけで合格としない。

静的に検査できる構文/APIは既存のlint/AST設定へ移し、危険fixtureの失敗と安全fixtureの成功を確認する。Goのgosec G201/G202等は導入候補であり、本変更で追加・実行したものではない。型・lint・補助Tier checkerの成功や規約の存在を総合安全性の証拠とせず、未接続の検査・未実施の試験を品質記録に残す。今回の作業は規約の更新であり、01/02のコード監査や総合Tier判定の更新ではない。

## Goのテスト規約と他言語への展開

2026-12-16ユーザー指定。まず01で実践し、実行方法・読む順番・限界は[Goテスト教材](../apps/01-monolith/docs/testing.md)へ集約する。新規・変更するGo testに適用する。

- 同じ処理に複数の条件を与えるテストは、名前付きcaseのtableと`t.Run`を基本とし、正常・境界・拒否・拒否後の状態を検証する。異なる手順を無理に1つのtableへ押し込まない。
- testing.T/B/TBを受け取るnamed helperは先頭で`t.Helper()`/`b.Helper()`/`tb.Helper()`を呼ぶ。状態の準備と後始末は独立fixtureとCleanupへ置き、thelperで検査する。testing引数のない純粋なデータ生成関数は対象外。
- 主要な公開APIの使い方は、期待出力付きのExampleで実行確認する。testableexamplesで出力欠落を拒否し、出力があるだけでなく通常のgo testで一致も確認する。
- Goの変更後はrace/shuffle付きtestでatomic coverprofileを作り、関数別集計とHTMLを保存する。全体率だけで品質を判断せず、重要な拒否・整合性を率に関係なく検証する。数値目標を指定する場合は別途根拠と対象を定める。
- 代表的な処理にBenchmarkを用意し、setupを計測区間から外し、B.LoopとReportAllocsで反復する。race/coverageなしで別実行し、条件と結果を保存する。性能値の閾値は今回のCIへ追加しない。
- TestMainは01でpackage単位の準備・後始末と終了コードを学ぶ。必要性のないpackageへ一律導入せず、通常のfixtureにはCleanupを優先する。

他言語へは次の対応で展開する計画とし、今回はGoだけを実装する。言語固有の仕組みを採用時に確認し、同名のAPIの存在を前提にしない。

| 目的 | Goでの実践 | 他言語で検討する対応 |
| --- | --- | --- |
| 条件の列挙 | named table + t.Run | parameterized test / data-driven test |
| 使用例の契約 | Output付きExample | 実行可能なdoc example / doctest / API使用例のtest |
| helperの失敗位置 | T/B/TB.Helper | assertion stackの帰属・fixture helperの診断性 |
| 準備・後始末 | Cleanup / 必要時TestMain | fixture scope / before・after hooks / try-finally |
| 通過箇所 | statement profile + 関数別/HTML | 使用toolのstatement/branch/function等の定義を区別 |
| 処理費用 | B.Loop + allocs/op | warm-up、setup分離、反復・統計に対応するbenchmark runner |

## Rust

03で初採用する。Rust 1.100.1 / edition 2024、workspaceのlintsとrust-toolchain.tomlを正とし、導入・実行・検査はDocker内に限る。Rustfmt、cargo check、Clippy --workspace --all-targets --locked（警告0）を必須とする。unsafeは禁止。todo/dbg/unwrap/expect、awaitを跨ぐlock guard、長い関数/過剰な引数を設定で検査し、allowや設定緩和で回避しない。

コメントはRustdoc（crate/module概要は`//!`、named function・method・type・trait・module・constant・static・test/helperは`///`）を使う。日本語で責務と契約・副作用・判断理由をmain.goと同じ自然な段落で書き、識別子の接頭辞やGo固有の文法説明は模倣しない。公開API/公開fieldのmissing_docsはコンパイラーで強制する。private宣言はsyn ASTの開発検査で補い、doc属性の存在だけで説明の正しさを保証したとは扱わない。生成物・外部依存は対象外。

テストはnamed table casesと共通fixtureで正常/拒否・境界を比べ、失敗したcaseが分かるようにする。Example相当は実行doctest、公開禁止/寿命違反はcompile_fail doctestとする。nextestとcargo test --docを別に実行する。Goのt.Helper/TestMain/race detectorに相当する検査を行ったとは書かない。cargo-llvm-covでcoverageを保存し、安定版で動く代表benchmarkを実行する。fixtureの初期化・後片付けは所有権/Dropと明示的Resultで扱い、汚染やpanicの握潰しを避ける。

SQLは固定文と値バインド、sortは固定allowlist。rusqlite/KDFは上限付きspawn_blockingに閉じ、開始済みblocking処理がHTTP timeoutで中断するとは仮定しない。busy_timeout・入力長・KDF cost・同時実行数を制限する。外部入力はSerdeのdeny_unknown_fields等で明示的に検証し、秘密をDebug/logへ含めない。private moduleや所有権はtenant/role認可の代替にしない。

設定/検査の実装先: apps/03-modular-monolith/Cargo.toml、clippy.toml、rustfmt.toml、rust-toolchain.toml、crates/codecheck。現時点の実行結果・未達は03の演習/品質記録へ残す。

Rust 1.100ではCargoの依存警告はrustc/Clippyの`-D warnings`とは別なので、workspace.lints.cargoのunused_dependencies/unused_workspace_dependenciesをdenyにする。[公式Cargo lints](https://doc.rust-lang.org/cargo/reference/lints.html)で確認した。dev-dependencyの未使用まで完全に検出するとは扱わない。compiler fixtureのartifact pathは内部build layoutを推測せず、CargoのJSON出力を使う。
