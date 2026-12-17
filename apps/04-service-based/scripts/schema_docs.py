"""専用test schemaへ実migrationを適用し、PG catalogからER/metadataを生成する."""

import argparse
import json
import os
from pathlib import Path

import psycopg

from workforce.common.db import Database


def render() -> tuple[str, str]:
    """通常DBを拒否し、実catalogから列/制約を得てseed値は出力しない."""
    dsn = os.environ["TEST_DATABASE_URL"]
    if psycopg.conninfo.conninfo_to_dict(dsn).get("dbname") != "lab_test":
        raise ValueError("Schema generation requires lab_test")
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute("DROP SCHEMA IF EXISTS schema_docs CASCADE")
        admin.execute("CREATE SCHEMA schema_docs")
    database = Database(dsn, schema="schema_docs")
    diagram = "erDiagram\n"
    metadata: list[dict[str, object]] = []
    try:
        database.initialize()
        with database.connection() as conn:
            tables = conn.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname = %s ORDER BY tablename",
                ("schema_docs",),
            ).fetchall()
            for table in tables:
                name = str(table["tablename"])
                columns = conn.execute(
                    "SELECT column_name, data_type, is_nullable, column_default "
                    "FROM information_schema.columns WHERE table_schema = %s "
                    "AND table_name = %s ORDER BY ordinal_position",
                    ("schema_docs", name),
                ).fetchall()
                constraints = conn.execute(
                    "SELECT pg_get_constraintdef(k.oid, true) AS definition "
                    "FROM pg_constraint AS k JOIN pg_class AS c ON c.oid = k.conrelid "
                    "WHERE k.connamespace = 'schema_docs'::regnamespace AND c.relname = %s "
                    "ORDER BY k.conname",
                    (name,),
                ).fetchall()
                metadata.append(
                    {"table": name, "columns": columns, "constraints": constraints}
                )
                diagram += f"    {name} {{\n"
                for column in columns:
                    kind = str(column["data_type"]).replace(" ", "_")
                    diagram += f"        {kind} {column['column_name']}\n"
                diagram += "    }\n"
            links = conn.execute(
                "SELECT c.relname AS child, p.relname AS parent, "
                "EXISTS (SELECT 1 FROM pg_attribute AS a WHERE a.attrelid = k.conrelid "
                "AND a.attnum = ANY(k.conkey) AND NOT a.attnotnull) AS optional_parent, "
                "EXISTS (SELECT 1 FROM pg_constraint AS u WHERE u.conrelid = k.conrelid "
                "AND u.contype IN ('p', 'u') AND u.conkey <@ k.conkey) AS unique_child, "
                "EXISTS (SELECT 1 FROM pg_constraint AS u WHERE u.conrelid = k.conrelid "
                "AND u.contype = 'p' AND k.conkey <@ u.conkey) AS identifying "
                "FROM pg_constraint AS k "
                "JOIN pg_class AS c ON c.oid = k.conrelid JOIN pg_class AS p ON p.oid = k.confrelid "
                "WHERE k.contype = 'f' AND k.connamespace = 'schema_docs'::regnamespace "
                "ORDER BY c.relname, p.relname"
            ).fetchall()
            for link in links:
                # FK列のNULL許可・一意制約・PK包含を実catalogから読み、線の意味も固定しない。
                parent = "|o" if link["optional_parent"] else "||"
                child = "o|" if link["unique_child"] else "o{"
                relation = "--" if link["identifying"] else ".."
                diagram += f'    {link["parent"]} {parent}{relation}{child} {link["child"]} : "所属"\n'
    finally:
        database.close()
        with psycopg.connect(dsn, autocommit=True) as admin:
            admin.execute("DROP SCHEMA schema_docs CASCADE")
    return json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", diagram


def main() -> None:
    """Check modeは差分を失敗にし、通常modeだけ生成物を書き込む."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    metadata, diagram = render()
    directory = Path("docs/schema")
    directory.mkdir(parents=True, exist_ok=True)
    files = {
        "schema.json": metadata,
        "er.mmd": diagram,
        "erd.md": "# 04の実schema\n\n```mermaid\n"
        + diagram
        + "```\n\nPostgreSQL catalogから生成。値は含めない。実線はFK列が子のPKに含まれる関係、"
        "点線はそれ以外。端点はNULL許可と一意制約から生成する。\n",
    }
    for name, content in files.items():
        path = directory / name
        if options.check:
            if not path.is_file() or path.read_text() != content:
                raise ValueError("Schema documentation differs: " + str(path))
        else:
            path.write_text(content)


if __name__ == "__main__":
    main()
