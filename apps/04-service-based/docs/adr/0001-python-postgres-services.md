# ADR 0001: 新しいstackでサービスと共有DBを観察する

- 状態: accepted（2026-12-17、委任されたagent判断）

## 背景

ユーザーが04以前のstack以外を指定した。Go/TypeScript/Rust/SQLiteを避け、粗粒度2サービス/共有DBという04の比較軸を維持する。M4/16GB、Docker、同時1教材、外部サービス禁止が制約。

## 検討した選択肢

- Python/FastAPI＋Psycopg/PostgreSQL: 型付き入口、固定SQL、pool/行lockを明示できる。sync I/Oをthreadへ分け、型と実入力を両方検査する必要がある。
- Java/Spring＋JDBC/PostgreSQL: 独立serviceを表現できるが、JVM2本とbuild/DI設定を今回の小さい教材へ増やす。
- Python/Flask＋SQLAlchemy: 小さいUIに向くが、今回のtyped contractとSQL経路のために選択する利益は限定的。
- 独自Python proxyとCaddy: 前者はCookie/header/timeoutの中継を自作する。後者は固定routeだけを設定し、業務へ集中できる。

## 決定

Python 3.14.11、FastAPI/Pydantic/Jinja2、Psycopg3/psycopg_pool、PostgreSQL18.7、Caddy2.11.9を採用する。Python/PG/Caddyはarm64/amd64の公式manifest digestへ固定する。Python依存はDocker内uvで解決しuv.lockへ固定、Ruff/pytest/coverage/SQLFluff/mypyを使う。ORM/Alembicは導入せず、番号付きSQLとdigestを正本にする。採用したpackageの正確な版はuv.lockと検証記録へ残す。

## 影響

HTML/CSSとDocker等の共通の手段は維持し、backend言語/FW/DBを01〜03から変更する。独立imageのHR/Attendanceと共通identity/schemaの変更調整を体験できる。共有DBは単一障害点のままで、同一Mac上のhost故障分離や分散性能は再現しない。

runtimeは3.14に固定するが、source文法は3.11互換とする。他教材のcontainerでもroot全体のAST doc検査を行うためで、例外tupleの括弧を残す。Ruffのtarget-versionもpy311でこの文法を強制し、違反のdisableやAST対象の除外はしない。
