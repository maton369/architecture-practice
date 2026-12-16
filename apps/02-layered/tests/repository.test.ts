import assert from "node:assert/strict";
import test from "node:test";
import type { TenantContext } from "../src/contracts/employee.ts";
import { openDatabase } from "../src/repository/database.ts";
import { DirectoryRepository } from "../src/repository/directory.ts";
import { actorA, actorB, baseQuery, viewerA, withDirectory } from "./fixtures.ts";

/*
 * @file membership・tenant-qualifiedなSQL・SQLiteの制約/原子性を実DBで検証する。
 *
 * fixtures.ts の実接続を使い、SQL の tenant / membership、一意制約、transaction と競合を確認する。
 * 別接続を開く試験も含む。service の事前確認やモックの拒否だけで保存境界を通過したとは扱わない。
 */

await test("同じlocal IDでも自社の行だけを返しB専用IDはAから見えない", async () => {
  await withDirectory(({ repository }) => {
    assert.equal(repository.get(actorA, 1)?.name, "合成社員A");
    assert.equal(repository.get(actorB, 1)?.name, "合成社員B");
    assert.equal(repository.get(actorA, 900), undefined);
    assert.equal(repository.get(actorB, 900)?.name, "B専用の社員");
  });
});

await test("一覧件数と次ページもtenantを越えず上限内に収まる", async () => {
  await withDirectory(({ repository }) => {
    const first = repository.list(actorA, baseQuery);
    const second = repository.list(actorA, { ...baseQuery, page: 2 });
    assert.equal(first.total, 24);
    assert.equal(first.items.length, 20);
    assert.equal(first.hasNext, true);
    assert.equal(second.items.length, 4);
    assert.equal(second.hasNext, false);
    assert.equal(repository.list(actorB, baseQuery).total, 2);
    assert.ok([...first.items, ...second.items].every((row) => !row.name.includes("B")));
  });
});

await test("同一tenantの番号重複を拒否し別tenantの同番号は許可する", async () => {
  await withDirectory(({ repository }) => {
    const input = { employeeNumber: "NEW-1", name: "合成の新規社員", department: "開発" };
    repository.create(actorA, input);
    assert.throws(() => repository.create(actorA, input), { status: 409 });
    assert.equal(repository.create(actorB, input).employeeNumber, "NEW-1");
  });
});

await test("再接続しても登録と編集を保持しseedが既存値を上書きしない", async () => {
  await withDirectory(({ db, path, repository }) => {
    const row = repository.create(actorA, {
      employeeNumber: "PERSIST",
      name: "保存する社員",
      department: "総務",
    });
    repository.save(actorA, row, { ...row, name: "変更後の社員" });
    db.close();
    const reopened = openDatabase(path);
    try {
      const next = new DirectoryRepository(reopened);
      assert.equal(next.get(actorA, row.id)?.name, "変更後の社員");
      assert.equal(next.list(actorA, baseQuery).total, 25);
    } finally {
      reopened.close();
    }
  });
});

await test("内部呼出しもcontextなし・偽造membership・viewer書込を拒否する", async () => {
  await withDirectory(({ repository }) => {
    const input = { employeeNumber: "DENY", name: "保存しない社員", department: "総務" };
    assert.throws(() => repository.get(undefined as unknown as TenantContext, 1), {
      status: 401,
    });
    assert.throws(() => repository.get({ ...actorA, tenantId: "B" }, 1), { status: 403 });
    assert.throws(() => repository.create(viewerA, input), { status: 403 });
    assert.throws(() => repository.get({ ...viewerA, role: "editor" }, 1), {
      status: 403,
    });
    assert.equal(repository.list(actorA, baseQuery).total, 24);
  });
});

await test("二つの実接続が読んだ同versionの保存は高々一件だけ成功する", async () => {
  await withDirectory(({ path, repository }) => {
    const secondDb = openDatabase(path);
    try {
      const second = new DirectoryRepository(secondDb);
      const before = repository.get(actorA, 1);
      const stale = second.get(actorA, 1);
      assert.ok(before && stale);
      repository.save(actorA, before, { ...before, name: "先に保存" });
      assert.throws(
        () => second.save(actorA, stale, { ...stale, name: "失敗する上書き" }),
        { status: 409 },
      );
      assert.equal(second.get(actorA, 1)?.name, "先に保存");
      assert.equal(second.get(actorB, 1)?.version, 1);
    } finally {
      secondDb.close();
    }
  });
});

await test("SQLiteも在籍中archive・非正version・番号重複を制約で拒否する", async () => {
  await withDirectory(({ db }) => {
    assert.throws(() =>
      db.exec("UPDATE employees SET archived=1 WHERE tenant_id='A' AND local_id=1"),
    );
    assert.throws(() =>
      db.exec("UPDATE employees SET version=0 WHERE tenant_id='A' AND local_id=1"),
    );
    assert.throws(() =>
      db.exec(
        "UPDATE employees SET employee_number='A001' WHERE tenant_id='A' AND local_id=2",
      ),
    );
  });
});

await test("実DBの書込禁止を503として返し解除後は同じ接続で回復する", async () => {
  await withDirectory(({ db, repository }) => {
    const input = {
      employeeNumber: "AFTER-FAULT",
      name: "回復後の社員",
      department: "総務",
    };
    db.exec("PRAGMA query_only=ON");
    assert.throws(() => repository.create(actorA, input), { status: 503 });
    assert.equal(repository.list(actorA, baseQuery).total, 24);
    db.exec("PRAGMA query_only=OFF");
    assert.equal(repository.create(actorA, input).id, 25);
  });
});
