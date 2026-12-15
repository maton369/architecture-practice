# 規約の対応と検査

確認日: 2026-12-14。`~/.claude/CLAUDE.md`の共通開発規約を[ルートAGENTS.md](../AGENTS.md)へ反映した。グローバルの`~/.codex/AGENTS.md`にも同じ共通規約が既にあるため、ホーム配下の設定は変更していない。01の[CLAUDE.md](../apps/01-monolith/CLAUDE.md)と[AGENTS.md](../apps/01-monolith/AGENTS.md)はTier・stackを揃え、共通規約を参照する。

読む順はルートAGENTS.md → アプリのAGENTS.md → 仕様・Code Tour → 検査設定。業務ルール・構成の判断は仕様とADRを正とし、規約の同期を理由にモノリスを別方式へ変更しない。

| CLAUDE由来の方針 | リポジトリでの対応・確認 |
| --- | --- |
| TDD、既存要件を先に調査 | [01 tasks](../apps/01-monolith/docs/spec/tasks.md)と実DB/HTTPテスト。振る舞いを変える場合は失敗する試験を先に確認。今回の整理は既存の振る舞いを維持するリファクタリング |
| 関心・状態とロジックの分離、厳密な契約 | web → library → store、Actor・DTO・SQL schema。依存方向を[check_boundaries.py](../apps/01-monolith/scripts/check_boundaries.py)で検査 |
| 可読性、機械化できる規約は設定へ | 下表のlint/formatter。閾値緩和・除外・disableで違反を回避しない |
| コメントは理由と契約、判断は文書へ | [Code Tour](../apps/01-monolith/docs/code-tour.md)、[ADR](../apps/01-monolith/docs/adr/0001-single-process.md)、公開API・Txのコメントをレビュー。設計意図の正しさはlintだけでは判定できない |
| AIなしで理解・修正、未確認事項の明記 | [変更演習](../apps/01-monolith/docs/exercises.md)と[品質記録](../apps/01-monolith/docs/quality.md)。自動試験の成功を本人の理解の証拠としない |
| browser containment | ホストのブラウザー自動化を禁止。隔離VMなしのため目視・描画・撮影は未検証。READMEには実装構成図を埋め込み、UI画像とは区別 |

## 01の強制設定

| 対象 | 設定と実行 |
| --- | --- |
| Goの型・API・誤用・doc comment | `go vet ./...`、[.golangci.yml](../apps/01-monolith/.golangci.yml)、[check_go_doc_comments.go](../apps/01-monolith/scripts/check_go_doc_comments.go)。標準ルール＋bodyclose/errorlint/noctx/modernize。全named宣言のcomment有無と識別子prefixはAST checkerが検査 |
| Goの可読性 | funlen: 60行/40文、nestif: 4以上、gocyclo: 10以上、gocognit: 15以上を検出。reviveで早期return・error flow・真偽値引数・引数4個上限・命名・公開宣言コメントを検査。テストも対象 |
| 整形・import | gofmt/goimportsの差分を拒否。HTML/CSSは[Prettier設定](../tools/formatting/prettier.json)とGo template pluginで検査 |
| 再現性・秘密 | `go mod tidy -diff`、gitleaks、固定版とchecksum。整形用npm依存は[package-lock.json](../tools/formatting/package-lock.json)で固定し、`npm ci --ignore-scripts`で取得 |
| Tier metadata | [check_quality_tier.py](../apps/01-monolith/scripts/check_quality_tier.py)でAGENTS/CLAUDEのTier・override・stack一致を確認し、skillの補助検査を実行 |
| Python・計画 | [ruff.toml](../ruff.toml)、rootの単体テスト、[check_plan.py](../scripts/check_plan.py)で整形・lint・構造・参照を検査。RuffはGoogle conventionと公開module/class/function/methodのdocstring欠落、選択したsection形式を確認 |

readable-codeの関数50行は分割の目安であり、Go設定は空白を含む行数60・文数40を上限に採用する。閾値以内でも責務が複数ならレビューで分割する。TypeScript/Reactの実行コードはないため、ESLintやtscは導入しない。Node/npmはHTML/CSS整形だけの開発用依存で、アプリ・runtime imageには含めない。

## Python docstrings と Go doc comments

Pythonの公開module・class・function・methodにはGoogle Python Style Guideに沿ったdocstringを書く。三重ダブルクォートで短い要約から始め、必要な説明を続ける。`Args`, `Returns`, `Yields`, `Raises`は説明が必要な場合だけ記し、型注釈と重複する型情報や空の節は書かない。module docstringはimportより前に置く。節見出しはGoogle形式の英語表記、説明文は日本語を標準とする。

Goは保守対象のnamed type・function・methodすべてにGo doc commentを付ける。01-monolithではprivate宣言とtest codeも対象とし、コメント本文の最初の語を宣言識別子にする。説明文は日本語で、責務・挙動・契約またはtest scenarioを意味のある文章で記述し、コードの言い換えや定型的な空文は避ける。Pythonの`Args`/`Returns`見出しは持ち込まない。ファイル概要はimportの後・最初の宣言の前に複数行の`/* ... */`コメントとして置き、宣言のdoc commentとは分ける。

Pythonは公開module/class/function/methodのdocstringを機械検査する。01-monolithのGoは`make check`からAST checkerを実行し、全named type/function/method（privateとtestを含む）のcomment欠落、識別子prefix違反、構文errorをfile/line付きで検出する。vendor・生成コード・無名関数literalは対象外。checkerはcommentの意味や正確さを判定しないため、説明の有用性・事実性・設計理由は人がレビューし、機械検査と意味品質の確認を別々に記録する。

出典:

- Google Python Style Guide, Comments and Docstrings: https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings
- Google Go Style Guide, Commentary: https://google.github.io/styleguide/go/guide
- Go Documentation Comments: https://go.dev/doc/comment
- Ruff Rules (pydocstyle): https://docs.astral.sh/ruff/rules/
- Qiita, flcn-x,「[Python] docstringのスタイルと書き方」(2021-01-30): https://qiita.com/flcn-x/items/393c6f1f1e1e5abec906

Qiita記事はPython向けの古い解説として参照し、現行の形式はGoogleと各言語の公式資料を優先する。記事の日本語記載に関する注記は、既存の日本語コメント方針と一致しないため採用しない。

## 今回の修正と判定範囲

可読性ルールを追加すると6件の違反が出た。HTTP入口・snapshot復元の下位処理を分割し、返却の引数を`ReturnRequest`へまとめ、テストのDB close処理を共通化した。未使用の`view.Notice`を除去し、HTML/CSSを整形した。templateはhead/header/footerをそれぞれ閉じた断片とし、各画面がhtml/body/mainを所有する。CSRF抽出試験は属性間の改行も受け付ける。

主要な不変条件は貸出の一意性、所有者限定、返却再送の安全性、snapshotの検証と置換、HTTP境界の拒否順序。既存の実DB・HTTP・race試験で確かめる。追加ルールを緩めず0件にすることと、本人が説明・修正できることは別の条件である。

Tier 1の補助検査7/7はファイル・設定の存在確認を含む。Gitコミットの実在、ASVS全項目の適合、本人の理解まで証明しない。現在はgo.sumとpackage-lock.jsonを含む単一リポジトリをcommit/push済み。本人の操作・理解は未確認のため、Tier 1総合完了とは宣言しない。判定の正本は[01品質記録](../apps/01-monolith/docs/quality.md)。
