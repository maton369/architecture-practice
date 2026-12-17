"""固定migrationを実SQLiteへ適用し、DDLとERを生成/照合する。seedやhash値は出さない."""

import argparse
import sqlite3
from pathlib import Path

APP = Path(__file__).resolve().parents[1]


def render():
    """migration由来のschema metadataだけを読み、複合FKを関連ごとにまとめる."""
    connection = sqlite3.connect(":memory:")
    connection.executescript(
        (APP / "crates/db/migrations/0001_commerce.sql").read_text()
    )
    tables = connection.execute(
        "SELECT name, sql FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    ddl = "-- Generated from the actual migration. Do not edit.\n\n"
    diagram = "erDiagram\n"
    relations = set()
    for table, sql in tables:
        ddl += sql + ";\n\n"
        diagram += f"    {table} {{\n"
        for column, kind, pk in connection.execute(
            "SELECT name, type, pk FROM pragma_table_info(?)", (table,)
        ):
            diagram += f"        {kind} {column}" + (" PK" if pk else "") + "\n"
        diagram += "    }\n"
        for (parent,) in connection.execute(
            'SELECT DISTINCT "table" FROM pragma_foreign_key_list(?)', (table,)
        ):
            relations.add((parent, table))
    connection.close()
    for parent, child in sorted(relations):
        diagram += f'    {parent} ||--o{{ {child} : "tenantを含む所属"\n'
    return ddl.rstrip() + "\n", diagram


def main():
    """照合modeは差分を失敗にし、通常modeだけ生成物を更新する."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    ddl, diagram = render()
    files = {
        "ddl.sql": ddl,
        "er.mmd": diagram,
        "erd.md": "# 03の実schema\n\n```mermaid\n"
        + diagram
        + "```\n\nmigrationを実SQLiteへ適用して生成。値やseed/hashは含めない。\n",
    }
    directory = APP / "docs/schema"
    for name, content in files.items():
        path = directory / name
        if options.check:
            if not path.is_file() or path.read_text() != content:
                raise ValueError(f"Schema documentation differs: {path}")
        else:
            directory.mkdir(parents=True, exist_ok=True)
            path.write_text(content)


if __name__ == "__main__":
    main()
