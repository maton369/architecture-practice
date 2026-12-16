import assert from "node:assert/strict";
import test from "node:test";
import { actorA, actorB, baseQuery, viewerA, withDirectory } from "./fixtures.ts";

/*
 * @file 業務ルールを具体repositoryと実SQLiteへ接続したまま検証する。
 *
 * 実 repository / SQLite につないだ DirectoryService を呼び、CRUD・状態遷移・version・入力契約を確認する。
 * HTTP status の描画は http.test.ts に任せ、この試験では公開 error と保存状態、失敗後の回復を読む。
 */

await test("登録・参照・氏名部署更新で入力をtrimしversionを進める", async () => {
  await withDirectory(({ directory }) => {
    const created = directory.create(actorA, {
      employeeNumber: " NEW-1 ",
      name: " 新規社員 ",
      department: " 開発 ",
    });
    assert.equal(created.employeeNumber, "NEW-1");
    const updated = directory.update(actorA, created.id, {
      name: "変更後",
      department: "営業",
      version: created.version,
    });
    assert.equal(updated.version, 2);
    assert.equal(directory.get(actorA, created.id).department, "営業");
  });
});

await test("Unicode文字数の上限を守り制御文字・壊れた文字・変更不可fieldを拒否する", async () => {
  await withDirectory(({ directory }) => {
    const base = {
      employeeNumber: "UNICODE",
      name: "😀".repeat(100),
      department: "開発",
    };
    const created = directory.create(actorA, base);
    assert.equal(Array.from(created.name).length, 100);
    for (const name of ["😀".repeat(101), "", "改行\n不可", "\ud800", "\t制御文字"]) {
      assert.throws(
        () => directory.create(actorA, { ...base, employeeNumber: "INVALID", name }),
        { status: 400 },
      );
    }
    assert.throws(
      () =>
        directory.update(actorA, created.id, {
          name: "社員",
          department: "開発",
          version: 1,
          employeeNumber: "REPLACE",
        }),
      { status: 400 },
    );
    assert.throws(() => directory.create(actorA, { ...base, employeeNumber: "日本語" }), {
      status: 400,
    });
  });
});

await test("退職とarchiveを分け復元だけでは復職せず番号も予約し続ける", async () => {
  await withDirectory(({ directory }) => {
    const retired = directory.transition(actorA, 1, "retire", { version: 1 });
    const archived = directory.transition(actorA, 1, "archive", {
      version: retired.version,
      confirm: "yes",
    });
    assert.equal(archived.status, "retired");
    assert.equal(archived.archived, true);
    assert.equal(directory.list(actorA, {}).total, 23);
    assert.equal(directory.list(actorA, { archived: "only" }).total, 1);
    assert.throws(
      () =>
        directory.create(actorA, {
          employeeNumber: "A001",
          name: "別人",
          department: "営業",
        }),
      { status: 409 },
    );
    const restored = directory.transition(actorA, 1, "restore", {
      version: archived.version,
      confirm: "yes",
    });
    assert.equal(restored.status, "retired");
    assert.equal(restored.archived, false);
    assert.equal(
      directory.transition(actorA, 1, "reinstate", { version: restored.version }).status,
      "active",
    );
  });
});

await test("退職済みの部署変更を拒否し氏名だけの訂正は区別して扱う", async () => {
  await withDirectory(({ directory }) => {
    const before = directory.get(actorA, 2);
    assert.throws(
      () =>
        directory.update(actorA, 2, {
          name: before.name,
          department: "別部署",
          version: before.version,
        }),
      { status: 409 },
    );
    assert.deepEqual(directory.get(actorA, 2), before);
    assert.equal(
      directory.update(actorA, 2, {
        name: "氏名を訂正",
        department: before.department,
        version: before.version,
      }).status,
      "retired",
    );
  });
});

await test("在籍中archive・同状態遷移・確認なし削除・archive中の編集復職を拒否する", async () => {
  await withDirectory(({ directory }) => {
    for (const action of ["archive", "reinstate", "restore"]) {
      assert.throws(
        () => directory.transition(actorA, 1, action, { version: 1, confirm: "yes" }),
        { status: 409 },
      );
    }
    assert.throws(() => directory.transition(actorA, 2, "retire", { version: 1 }), {
      status: 409,
    });
    assert.throws(() => directory.transition(actorA, 2, "archive", { version: 1 }), {
      status: 400,
    });
    const archived = directory.transition(actorA, 2, "archive", {
      version: 1,
      confirm: "yes",
    });
    assert.throws(
      () => directory.transition(actorA, 2, "reinstate", { version: archived.version }),
      { status: 409 },
    );
    assert.throws(
      () =>
        directory.update(actorA, 2, {
          name: "訂正",
          department: "営業",
          version: archived.version,
        }),
      { status: 409 },
    );
  });
});

await test("古い画面の再送と同versionの状態変更は成功済みの値を上書きしない", async () => {
  await withDirectory(({ directory }) => {
    const current = directory.update(actorA, 1, {
      name: "成功値",
      department: "開発",
      version: 1,
    });
    assert.throws(
      () =>
        directory.update(actorA, 1, { name: "再送値", department: "営業", version: 1 }),
      { status: 409 },
    );
    assert.throws(() => directory.transition(actorA, 1, "retire", { version: 1 }), {
      status: 409,
    });
    assert.deepEqual(directory.get(actorA, 1), current);
    assert.equal(directory.get(actorB, 1).version, 1);
  });
});

await test("検索・部署在籍filter・安定sortとbounded pageを同じ契約で解釈する", async () => {
  await withDirectory(({ directory }) => {
    assert.equal(
      directory.list(actorA, { department: "営業", status: "retired" }).items[0]?.id,
      2,
    );
    assert.equal(directory.list(actorA, { name: "B" }).total, 0);
    const first = directory.create(actorA, {
      employeeNumber: "SORT-1",
      name: "同名",
      department: "同部署",
    });
    const second = directory.create(actorA, {
      employeeNumber: "SORT-2",
      name: "同名",
      department: "同部署",
    });
    assert.deepEqual(
      directory
        .list(actorA, { name: "同名", sort: "department" })
        .items.map((row) => row.id),
      [first.id, second.id],
    );
    for (const input of [
      { page: 0 },
      { page: 1001 },
      { pageSize: 51 },
      { sort: "name;DROP TABLE" },
      { status: "unknown" },
      { tenantId: "B" },
    ]) {
      assert.throws(() => directory.list(actorA, input), { status: 400 });
    }
    assert.equal(directory.list(actorA, { page: "2", pageSize: "20" }).items.length, 6);
  });
});

await test("viewerは自社readだけ可能で越境やrole改変からは権限を得られない", async () => {
  await withDirectory(({ directory }) => {
    assert.equal(directory.get(viewerA, 1).name, "合成社員A");
    assert.throws(
      () =>
        directory.update(viewerA, 1, { name: "不可", department: "開発", version: 1 }),
      { status: 403 },
    );
    assert.throws(() => directory.transition(viewerA, 1, "retire", { version: 1 }), {
      status: 403,
    });
    assert.throws(() => directory.get(actorA, 900), { status: 404 });
    assert.throws(() => directory.identify("a-editor", "B", "request"), { status: 403 });
    assert.deepEqual(directory.identify("a-editor", "A", "request"), {
      ...actorA,
      requestId: "request",
    });
  });
});

await test("DBの保存失敗は成功にせずAの失敗後もBと元データを保つ", async () => {
  await withDirectory(({ db, directory, repository }) => {
    const before = directory.get(actorA, 1);
    db.exec("PRAGMA query_only=ON");
    assert.throws(
      () =>
        directory.update(actorA, 1, {
          name: "未保存",
          department: "営業",
          version: before.version,
        }),
      { status: 503 },
    );
    db.exec("PRAGMA query_only=OFF");
    assert.deepEqual(directory.get(actorA, 1), before);
    assert.equal(
      directory.transition(actorB, 1, "retire", { version: 1 }).status,
      "retired",
    );
    assert.equal(repository.list(actorA, baseQuery).total, 24);
  });
});
