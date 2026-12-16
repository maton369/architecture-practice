import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { fileURLToPath } from "node:url";
import { z } from "zod";
import { migrationDigest, migrationSql } from "../src/repository/database.ts";

/*
 * @file このファイルは実 migration と SQLite catalog から ER 図・DDL を生成する開発用コマンド。
 *
 * Makefile の erd / erd-check と scripts/check.sh から呼ばれる。database.ts と同じ固定 migration を
 * 一時的な memory DB に適用し、列・複合 PK・FK・DDL・digest を読み取って教材へ写す。
 *
 * check は追跡文書と byte 単位で照合し、差分があっても既存文書を変更しない。print の出力を保存するときは
 * Makefile が一時 file を経由する。稼働 app の DB を開いたり、図だけ手書きで更新したりしない。
 */

const tableSchema = z.object({ name: z.string().regex(/^[a-z_]+$/u), sql: z.string() });
const columnSchema = z.object({ name: z.string(), type: z.string(), pk: z.number() });
const foreignKeySchema = z.object({ table: z.string(), from: z.string() });

/** テーブル名をSQLへ連結せずPRAGMAのtable-valued functionへbindする。 */
const describeTable = (db: DatabaseSync, name: string): string[] => {
  const columns = columnSchema
    .array()
    .parse(
      db.prepare("SELECT name,type,pk FROM pragma_table_info(?) ORDER BY cid").all(name),
    );
  return [
    `    ${name} {`,
    ...columns.map(
      (column) => `        ${column.type} ${column.name}${column.pk ? " PK" : ""}`,
    ),
    "    }",
  ];
};

/** 外部キーはSQLiteのcatalogから取得し、図の関係だけ手で更新する運用を避ける。 */
const relations = (db: DatabaseSync, name: string): string[] => {
  const keys = foreignKeySchema
    .array()
    .parse(
      db
        .prepare('SELECT "table","from" FROM pragma_foreign_key_list(?) ORDER BY id,seq')
        .all(name),
    );
  return keys.map((key) => `    ${key.table} ||--o{ ${name} : "${key.from}"`);
};

/** DBの実体を使って図を作り、CHECK/一意制約を含むDDLとdigestも同期対象にする。 */
export const generateSchema = (): string => {
  const db = new DatabaseSync(":memory:");
  try {
    db.exec(migrationSql);
    const tables = tableSchema
      .array()
      .parse(
        db
          .prepare(
            "SELECT name,sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name",
          )
          .all(),
      );
    const diagram = [
      "erDiagram",
      ...tables.flatMap((table) => describeTable(db, table.name)),
      ...tables.flatMap((table) => relations(db, table.name)),
    ];
    const ddl = tables.map((table) => `${table.sql};`).join("\n\n");
    return `# 社員名簿のER図\n\n生成元: [migration](../../src/repository/migrations/0001_directory.sql)。手で編集せずmake erdで再生成する。\n\nMigration SHA-256: ${migrationDigest}\n\n\`\`\`mermaid\n${diagram.join("\n")}\n\`\`\`\n\n## SQLiteが保持するDDL\n\n複合UNIQUE・CHECK等は図だけでは表現しきれないため、実schemaも載せる。\n\n\`\`\`sql\n${ddl}\n\`\`\`\n`;
  } finally {
    db.close();
  }
};

/** sourceと生成資料が一byteでも違えば、古いERを合格にしない。 */
export const checkSchema = (path: string): void => {
  if (readFileSync(path, "utf8") !== generateSchema())
    throw new Error("ER図がmigrationと同期していません。make erdを実行してください。");
};

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const mode = process.argv[2] ?? "check";
  if (mode === "print") process.stdout.write(generateSchema());
  else if (mode === "check") {
    checkSchema(fileURLToPath(new URL("../docs/schema/erd.md", import.meta.url)));
    process.stdout.write("PASS: migration-derived ER and DDL\n");
  } else throw new Error("Use print or check");
}
