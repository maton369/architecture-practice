quality-tier: 1

stack: Go 1.26.12, net/http, html/template, SQLite (modernc.org/sqlite)

[リポジトリ共通規約](https://github.com/maton369/architecture-practice/blob/main/AGENTS.md)を適用する。
仕様と検証: docs/spec/、docs/quality.md、README.md。
検査設定: .golangci.yml、Makefile、scripts/check_boundaries.py。
保守対象のGo型・関数・methodはprivateやtestを含め全て、識別子名から始まるGo doc commentを付ける。`make check`でAST検査する。詳細とTier 1の証拠はルートのdocs/CODING_STANDARDS.mdとdocs/QUALITY_TIER1.mdを参照する。
学習上承認済みの依存はweb → library → 具体store。規約対応を理由に別サービスや汎用DI層へ変更しない。
