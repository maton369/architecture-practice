quality-tier: 1

stack: Go 1.26.12, net/http, html/template, SQLite (modernc.org/sqlite)

[リポジトリ共通規約](https://github.com/maton369/architecture-practice/blob/main/AGENTS.md)を適用する。
仕様と検証: docs/spec/、docs/quality.md、README.md。
検査設定: .golangci.yml、Makefile、scripts/check_boundaries.py。
コメント規約: すべてのGo named type/function/method（private・testを含む）に識別子から始まる日本語doc commentを付ける。`make check`のAST検査で欠落とprefixを検出し、意味の正確さはreviewする。Python等の新言語も[共通規約](../../docs/CODING_STANDARDS.md)で形式・対象・検査方法を定める。
学習上承認済みの依存はweb → library → 具体store。規約対応を理由に別サービスや汎用DI層へ変更しない。

Goテスト規約と実行経路は[testing教材](docs/testing.md)・[共通規約](../../docs/CODING_STANDARDS.md)を参照する。環境構築と検査はDocker内で行い、make checkでtable-drivenの実践、Example実行、thelper/testableexamplesの拒否試験、race/coverage、benchmarkを確認する。TestMainはlibrary packageで実践し、全packageへ強制しない。
