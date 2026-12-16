import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync, symlinkSync, writeFileSync } from "node:fs";
import test from "node:test";
import { readConfig } from "../src/config.ts";
import { openDatabase } from "../src/repository/database.ts";
import { DirectoryRepository } from "../src/repository/directory.ts";
import { backupDatabase, restoreDatabase } from "../src/repository/snapshot.ts";
import { actorA, withDirectory } from "./fixtures.ts";

/*
 * @file Docker運用の設定境界と停止後snapshotの整合性/拒否を実ファイルで試験する。
 *
 * Config と snapshot API を直接呼び、実 SQLite の保存・復元、破損・symlink・異 schema の拒否を確認する。
 * launcher の停止判定や image rollback を自動実行する試験ではなく、実 Compose の確認は演習記録へ分ける。
 */

await test("起動設定は明示的なbooleanとlocalhostの送信元だけを採用する", () => {
  const config = readConfig({ DATA_DIR: "/data", DIRECTORY_READONLY: "false" });
  assert.equal(config.readOnly, false);
  assert.equal(readConfig({ DIRECTORY_READONLY: "true" }).readOnly, true);
  for (const input of [
    { HTTP_PORT: "0" },
    { DIRECTORY_READONLY: "yes" },
    { PUBLIC_ORIGIN: "https://example.invalid" },
    { DATA_DIR: "relative" },
  ]) {
    assert.throws(() => readConfig(input));
  }
});

await test("停止した実DBのsnapshotから更新前の一貫した状態を復元する", async () => {
  await withDirectory(async ({ db, path }) => {
    const snapshot = `${path}.snapshot`;
    db.close();
    await backupDatabase(path, snapshot);
    const changed = openDatabase(path);
    try {
      const repository = new DirectoryRepository(changed);
      const before = repository.get(actorA, 1);
      assert.ok(before);
      repository.save(actorA, before, { ...before, name: "snapshot後の変更" });
    } finally {
      changed.close();
    }
    await restoreDatabase(path, snapshot);
    const restored = openDatabase(path);
    try {
      assert.equal(new DirectoryRepository(restored).get(actorA, 1)?.name, "合成社員A");
    } finally {
      restored.close();
    }
  });
});

await test("破損snapshotを拒否し復元失敗では元DBのbyteを変更しない", async () => {
  await withDirectory(async ({ db, path }) => {
    db.close();
    const before = createHash("sha256").update(readFileSync(path)).digest("hex");
    const snapshot = `${path}.snapshot`;
    writeFileSync(snapshot, "SQLiteではないデータ");
    await assert.rejects(restoreDatabase(path, snapshot), { status: 503 });
    assert.equal(createHash("sha256").update(readFileSync(path)).digest("hex"), before);
  });
});

await test("別schemaやsymlinkのsnapshotを拒否する", async () => {
  await withDirectory(async ({ db, path }) => {
    db.close();
    const snapshot = `${path}.snapshot`;
    symlinkSync(path, snapshot);
    await assert.rejects(restoreDatabase(path, snapshot), { status: 503 });
    const wrong = `${path}.wrong`;
    const copy = openDatabase(wrong);
    copy.exec("UPDATE schema_migrations SET digest='different'");
    copy.close();
    await assert.rejects(restoreDatabase(path, wrong), { status: 503 });
  });
});
