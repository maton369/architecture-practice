import assert from "node:assert/strict";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { checkSchema, generateSchema } from "./schema-docs.ts";

/**
 * @file migrationから作った実schemaと教材ERの同期を検査する。
 *
 * generator が実 migration の PK / FK と DDL を読み、生成物の差分を検出することを確認する。
 * 一時 directory と memory DB を使い、稼働 app の DB と追跡文書を書き換えない。
 */

await test("migrationを実行したDBの主キー・外部キーをERへ反映する", () => {
  const text = generateSchema();
  assert.match(text, /erDiagram/u);
  assert.match(text, /tenants \|\|--o\{ employees/u);
  assert.match(text, /users \|\|--o\{ memberships/u);
  assert.match(text, /local_id PK/u);
  assert.match(text, /Migration SHA-256: [0-9a-f]{64}/u);
});

await test("資料の改変や空ファイルを不一致として拒否する", () => {
  const folder = mkdtempSync(join(tmpdir(), "directory-schema-"));
  const path = join(folder, "erd.md");
  try {
    writeFileSync(path, generateSchema());
    assert.doesNotThrow(() => checkSchema(path));
    writeFileSync(path, "# 空のER\n");
    assert.throws(() => checkSchema(path), /make erd/u);
  } finally {
    rmSync(folder, { recursive: true });
  }
});
