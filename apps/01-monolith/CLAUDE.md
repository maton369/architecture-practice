quality-tier: 1

stack: Go 1.26.12, net/http, html/template, SQLite (modernc.org/sqlite)

仕様と検証: docs/spec/、docs/quality.md、README.md。

共通規約とCodex向けの対応: [AGENTS.md](AGENTS.md)、[root AGENTS.md](https://github.com/maton369/architecture-practice/blob/main/AGENTS.md)。
コメント規約: 全Go named type/function/method（private・testを含む）に識別子から始まる日本語doc commentを付け、`make check`のAST検査を通す。意味の正確さは人がreviewする。新しい言語の形式と検査範囲は[共通コーディング規約](../../docs/CODING_STANDARDS.md)に従う。
