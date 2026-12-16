---
inclusion: always
---

# Structure

## ディレクトリ構成

- src/cmd: 起動・運用コマンドと依存の組立て。
- src/contracts: 入出力schema・型・安全なerror。HTTP/SQL非依存。
- src/presentation: Hono、form、escape付きHTML、sessionとHTTP境界。
- src/service: 具体repositoryを呼び、入力・状態/version・権限の業務判断。
- src/repository: SQLite、migration、seed、全read/writeのtenantと原子性。
- tests: 実SQLiteとHTTP境界を使う試験。
- scripts: コメント/依存のESLint規約と試験、ER図同期、smoke。
- docs: ADR・Code Tour・図・debugging・演習・品質証拠。
- .kiro: steeringと社員名簿のspec。

## 命名と規約

閉じたpresentation → service → repository。組立てはcmdのみ。shared contractsは循環しない。01の業務コードはimportしない。全named function/class/method/type/interfaceには日本語TSDoc、モジュールには概要block commentを付け、ESLintで欠落とTSDoc構文違反を拒否する。匿名test callbackは日本語のシナリオ名を持ち、named helperは通常宣言と同じ扱い。

Dockerで依存導入・型/lint/test・build・実行を行う。ESLintのdefault exportはconfigのツール契約だけに限定し、アプリのTypeScriptでは禁止する。[共通規約](../../../../AGENTS.md)・[言語別規約](../../../../docs/CODING_STANDARDS.md)に従う。
