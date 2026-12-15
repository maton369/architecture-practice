# 規約の対応と検査

確認日: 2026-12-14。`~/.claude/CLAUDE.md`の共通開発規約を[ルートAGENTS.md](../AGENTS.md)へ反映した。グローバルの`~/.codex/AGENTS.md`にも同じ共通規約が既にあるため、ホーム配下の設定は変更していない。01の[CLAUDE.md](../apps/01-monolith/CLAUDE.md)と[AGENTS.md](../apps/01-monolith/AGENTS.md)はTier・stackを揃え、共通規約を参照する。

読む順はルートAGENTS.md → アプリのAGENTS.md → 仕様・Code Tour → 検査設定。業務ルール・構成の判断は仕様とADRを正とし、規約の同期を理由にモノリスを別方式へ変更しない。

| CLAUDE由来の方針 | リポジトリでの対応・確認 |
| --- | --- |
| TDD、既存要件を先に調査 | [01 tasks](../apps/01-monolith/docs/spec/tasks.md)と実DB/HTTPテスト。振る舞いを変える場合は失敗する試験を先に確認。今回の整理は既存の振る舞いを維持するリファクタリング |
| 関心・状態とロジックの分離、厳密な契約 | web → library → store、Actor・DTO・SQL schema。依存方向を[check_boundaries.py](../apps/01-monolith/scripts/check_boundaries.py)で検査 |
| 可読性、機械化できる規約は設定へ | 下表のlint/formatter。閾値緩和・除外・disableで違反を回避しない |
| コメントは理由と契約、判断は文書へ | Goは名前付き関数・method・typeに識別子から始まる日本語doc commentを付け、Pythonはmodule・class・functionにGoogle形式の日本語docstringを付ける。AST checkerでprivate・nested・test宣言も検査する。コメントの有用性・正確さ・「なぜ」は人がレビューする |
| AIなしで理解・修正、未確認事項の明記 | [変更演習](../apps/01-monolith/docs/exercises.md)と[品質記録](../apps/01-monolith/docs/quality.md)。自動試験の成功を本人の理解の証拠としない |
| browser containment | ホストのブラウザー自動化は禁止。過去の一回限りの実行記録を、将来の許可に流用しない。今後はhome/repo/認証情報を持たず、host/LAN/metadataへ接続できない使い捨てVMを用意する。contextやorigin制限だけでは不十分。READMEの構成図とUI画像を区別 |

### コメント品質の検出限界

01の`.golangci.yml`は`revive`の早期return・error flow・引数数・命名などを検査するが、重要なprivate関数にコメントがあるか、コメントが設計意図として正確かは保証しない。lint/testは実装の一部の規則・振る舞いを検査するもので、コメントの意味は人がコードと契約を照合してレビューする。今回[main.go](../apps/01-monolith/cmd/library/main.go)の`run`・`health`・`serve`でこの差を確認し、検証済みの理由と契約をコメントに追加した。関数ごとの定型コメントは追加しない。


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

readable-codeの関数50行は分割の目安であり、Go設定は空白を含む行数60・文数40を上限に採用する。閾値以内でも責務が複数ならレビューで分割する。TypeScript/Reactの実行コードはないため、ESLintやtscは導入しない。Node/npmはHTML/CSS整形と任意のPlaywright UI検証に使い、アプリ・runtime imageには含めない。Playwright package/browserはこのrepoの依存としてpinせず、ローカル利用可能性を検査し、無い場合は明示的に未実行とする。

## 今回の修正と判定範囲

可読性ルールを追加すると6件の違反が出た。HTTP入口・snapshot復元の下位処理を分割し、返却の引数を`ReturnRequest`へまとめ、テストのDB close処理を共通化した。未使用の`view.Notice`を除去し、HTML/CSSを整形した。templateはhead/header/footerをそれぞれ閉じた断片とし、各画面がhtml/body/mainを所有する。CSRF抽出試験は属性間の改行も受け付ける。

主要な不変条件は貸出の一意性、所有者限定、返却再送の安全性、snapshotの検証と置換、HTTP境界の拒否順序。既存の実DB・HTTP・race試験で確かめる。追加ルールを緩めず0件にすることと、本人が説明・修正できることは別の条件である。

Tier 1の補助検査7/7はファイル・設定の存在確認を含む。Gitコミットの実在、ASVS全項目の適合、本人の理解まで証明しない。現在はgo.sumとpackage-lock.jsonを含む単一リポジトリをcommit/push済み。本人の操作・理解は未確認のため、Tier 1総合完了とは宣言しない。判定の正本は[01品質記録](../apps/01-monolith/docs/quality.md)。
