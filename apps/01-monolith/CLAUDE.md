quality-tier: 1

stack: Go 1.26.12, net/http, html/template, SQLite (modernc.org/sqlite)

仕様と検証: docs/spec/、docs/quality.md、README.md。

共通規約とCodex向けの対応: [AGENTS.md](AGENTS.md)、[root AGENTS.md](https://github.com/maton369/architecture-practice/blob/main/AGENTS.md)。
保守対象のGo型・関数・methodはprivateやtestを含め全て、識別子名から始まるGo doc commentを付ける。`make check`でAST検査する。詳細とTier 1の証拠はルートのdocs/CODING_STANDARDS.mdとdocs/QUALITY_TIER1.mdを参照する。
