quality-tier: 1

stack: TypeScript 6.0.3, Node 26.12.1, Hono 4.13.27, SQLite (node:sqlite), Docker Compose

[共通規約](../../AGENTS.md)と[TypeScript規約](../../docs/CODING_STANDARDS.md)を適用する。
環境構築・依存導入・build・lint・型・test・実行はDocker必須。ホストへのnpm依存導入を行わない。
契約: .kiro/specs/employee-directory/。検査: Makefile、eslint.config.mjs、scripts/rules.mjs。
TypeScriptの全named function/class/method/type/interfaceとnamed test helperに日本語TSDocを付け、tsdoc/syntaxで検査する。module概要は通常block comment、設定JS/mjsはJSDoc。匿名test callbackは日本語シナリオ名。意味のレビューをlint合格と区別する。
presentation → service → 具体repositoryの閉じた依存を維持し、cmdだけで組み立てる。React/ORM/DI/外部認証を追加しない。
browser操作はルートAGENTS.mdに従い、既存MCPの一時contextと合成データで行う。AWS・実データ・他教材の実装へ進めない。
