import assert from "node:assert/strict";
import test from "node:test";
import { actorA, actorB, baseQuery, withDirectory } from "./fixtures.ts";
import { Client, origin, withHttp } from "./http-client.ts";

/*
 * @file セキュリティ規約の監査で不足した拒否の観測と値バインドを、実router・実SQLiteで検証する。
 *
 * Hono middlewareの拒否では実serviceのspyと全社員の前後比較を併用し、statusだけで成功としない。
 * SQL風入力はrepositoryで直接保存・検索し、HTTPの入力検証だけが攻撃文字列を止めた状態と区別する。
 * 各試験は専用の一時DBを使い、稼働中の02のデータには接続しない。
 */

/** 同じPOST経路に異なる拒否原因を与え、middlewareより内側へ進まないことを観測する。 */
interface GuardCase {
  label: string;
  status: number;
  body: string;
  origin?: string;
  contentType: string;
}

/** Origin欠落はhelperの自動補完を通さず、実Requestのheader欠落として試す。 */
const guardHeaders = (cookie: string, denied: GuardCase): Headers => {
  const headers = new Headers({ cookie, "content-type": denied.contentType });
  if (denied.origin !== undefined) headers.set("origin", denied.origin);
  return headers;
};

/** 正しいtokenを持つ本文と、tokenだけを壊した本文を区別する。 */
const guardCases = (csrf: string): GuardCase[] => {
  const fields = { csrf, name: "保存されない入力", department: "開発", version: "1" };
  const body = new URLSearchParams(fields).toString();
  const valid = { body, origin, contentType: "application/x-www-form-urlencoded" };
  return [
    { ...valid, label: "別Origin", origin: "https://example.invalid", status: 403 },
    { body, label: "Origin欠落", contentType: valid.contentType, status: 403 },
    {
      ...valid,
      label: "CSRF不一致",
      body: new URLSearchParams({ ...fields, csrf: "wrong" }).toString(),
      status: 403,
    },
    { ...valid, label: "CSRF欠落", body: "name=unsaved", status: 403 },
    { ...valid, label: "JSON本文", contentType: "application/json", status: 415 },
    { ...valid, label: "CSRF重複", body: `${body}&csrf=${csrf}`, status: 400 },
    { ...valid, label: "本文超過", body: `name=${"x".repeat(8193)}`, status: 413 },
  ];
};

await test("全POST経路と後から追加したrouteでもmiddleware拒否後の業務呼出しとDB変更はゼロ", async (t) => {
  await withHttp(async ({ app, client, directory, db }) => {
    let probeCalls = 0;
    // Hono 4のmatcherは初回要求で確定するため、追加routeも最初の要求より前に登録する。
    app.post("/audit/protected", (context) => {
      probeCalls += 1;
      return context.text("passed");
    });
    await client.login();
    assert.equal((await client.form("/audit/protected", {})).status, 200);
    assert.equal(probeCalls, 1);
    probeCalls = 0;
    const calls = [
      t.mock.method(directory, "identify"),
      t.mock.method(directory, "create"),
      t.mock.method(directory, "get"),
      t.mock.method(directory, "list"),
      t.mock.method(directory, "update"),
      t.mock.method(directory, "transition"),
    ];
    const before = db
      .prepare("SELECT * FROM employees ORDER BY tenant_id,local_id")
      .all();
    const changes = db.prepare("SELECT total_changes() AS changes").get();
    const routes = app.routes.filter((route) => route.method === "POST");
    assert.ok(routes.length > 1);
    for (const route of routes) {
      const path = route.path.replace(":id", "1").replace(":action", "retire");
      for (const denied of guardCases(client.csrf)) {
        const response = await app.request(`${origin}${path}`, {
          method: "POST",
          headers: guardHeaders(client.cookie, denied),
          body: denied.body,
        });
        assert.equal(response.status, denied.status, `${path}: ${denied.label}`);
        await response.arrayBuffer();
        assert.ok(calls.every((call) => call.mock.callCount() === 0));
        assert.equal(probeCalls, 0);
        assert.deepEqual(db.prepare("SELECT total_changes() AS changes").get(), changes);
      }
    }
    assert.deepEqual(
      db.prepare("SELECT * FROM employees ORDER BY tenant_id,local_id").all(),
      before,
    );
  });
});

await test("未認証POSTと偽造cookieは業務serviceを呼ばず両tenantの社員を変更しない", async (t) => {
  await withHttp(async ({ client, app, directory, db }) => {
    const calls = [
      t.mock.method(directory, "create"),
      t.mock.method(directory, "update"),
    ];
    const before = db
      .prepare("SELECT * FROM employees ORDER BY tenant_id,local_id")
      .all();
    for (const cookie of ["", "directory_session=forged"]) {
      client.cookie = cookie;
      const result = await client.form("/employees/1", {
        name: "未認証の変更",
        department: "開発",
        version: "1",
      });
      assert.equal(result.status, 401);
    }
    const guest = new Client(app);
    assert.equal((await guest.form("/employees", {})).status, 401);
    assert.ok(calls.every((call) => call.mock.callCount() === 0));
    assert.deepEqual(
      db.prepare("SELECT * FROM employees ORDER BY tenant_id,local_id").all(),
      before,
    );
  });
});

await test("引用符とSQL風の値を実SQLiteへ保存・更新・検索しても命令や他tenantの条件にならない", async () => {
  await withDirectory(({ repository }) => {
    const other = repository.list(actorB, baseQuery);
    const name = "O'Reilly ' OR 1=1 --";
    const department = "x'); DROP TABLE employees; --";
    const row = repository.create(actorA, { employeeNumber: "BIND", name, department });
    assert.equal(repository.get(actorA, row.id)?.name, name);
    const found = repository.list(actorA, { ...baseQuery, name, department });
    assert.equal(found.total, 1);
    assert.deepEqual(found.items, [row]);
    const next = repository.save(actorA, row, { ...row, name: "D'Angelo" });
    assert.equal(next.name, "D'Angelo");
    assert.deepEqual(repository.list(actorA, { ...baseQuery, name: "D'Angelo" }).items, [
      next,
    ]);
    assert.equal(repository.list(actorA, { ...baseQuery, name: "' OR 1=1 --" }).total, 0);
    assert.deepEqual(repository.list(actorB, baseQuery), other);
  });
});

await test("未許可sortと過大pageSizeはrepositoryを呼ぶ前に拒否する", async (t) => {
  await withHttp(async ({ client, repository }) => {
    await client.login();
    const list = t.mock.method(repository, "list");
    for (const query of ["sort=name;DROP TABLE employees", "pageSize=51", "page=1001"]) {
      assert.equal((await client.request(`/employees?${query}`)).status, 400);
      assert.equal(list.mock.callCount(), 0);
    }
    assert.equal(
      (await client.request("/employees?sort=department&pageSize=50")).status,
      200,
    );
    assert.equal(list.mock.callCount(), 1);
  });
});

await test("HTML属性への入力もescapeし成功と拒否のログに本文・cookie・CSRFを含めない", async () => {
  await withHttp(async ({ client, logs, directory }) => {
    await client.login();
    const name = '"><img src=x onerror=alert(1)>';
    const created = await client.form("/employees", {
      employeeNumber: "ATTRIBUTE",
      name,
      department: "開発",
    });
    assert.equal(created.status, 303);
    const page = await client.request(created.headers.get("location") ?? "/employees");
    assert.equal(page.status, 200);
    assert.match(page.body, /&quot;&gt;&lt;img/u);
    assert.doesNotMatch(page.body, /<img\b/u);
    assert.equal(directory.list(actorA, { ...baseQuery, name }).total, 1);
    const [, cookie] = client.cookie.split("=");
    assert.ok(cookie);
    const { csrf } = client;
    assert.equal((await client.form("/employees", { csrf: "wrong" })).status, 403);
    const encoded = JSON.stringify(logs);
    for (const secret of [name, cookie, csrf, "directory_session", "onerror"])
      assert.ok(!encoded.includes(secret));
    for (const event of logs)
      assert.deepEqual(Object.keys(event).sort(), [
        "level",
        "method",
        "request_id",
        "status",
        "tenant_id",
      ]);
    assert.equal(directory.list(actorB, { ...baseQuery, name }).total, 0);
  });
});
