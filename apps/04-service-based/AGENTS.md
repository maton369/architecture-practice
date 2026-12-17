quality-tier: 1

stack: Python 3.14.11, FastAPI/Pydantic/Jinja2, Psycopg3/PostgreSQL18, Caddy, Docker

[共通規約](../../AGENTS.md)、[SQL規約](../../docs/SQL_STANDARDS.md)、.kiro/specs/workforceに従う。SDDの段階判断は委任済み。Docker内で依存/build/型/lint/test/実行を行う。
全first-party module/class/named function/method/test/helperへ日本語Google docstring。Ruffとmypy strict、実PG/HTTPの拒否試験をmake checkへ接続する。
hrとattendanceの相互importを禁止し、employees書込はHR、attendance書込はAttendance。共通schema/sessionと社員行lockの結合を隠さない。固定SQLと値引数を分ける。
合成データ、同時1教材、実passwordの平文保存禁止。AWS作成/配備と05以降の実装へ広げない。スクショはGit除外。一時browserの合成password入力は03の例外を04へ無条件に拡張しない。
