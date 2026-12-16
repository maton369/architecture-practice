import assert from "node:assert/strict";
import test from "node:test";
import { actorA, actorB } from "./fixtures.ts";
import { Client, origin, withHttp } from "./http-client.ts";

/*
 * @file HTTPの正常/拒否・cookie・入力上限から実DBまでを同じ経路で検証する。
 *
 * 実 service / repository と一時 SQLite を組み、Hono middleware と handler を Fetch 境界から通す。
 * 入力・Origin / CSRF・tenant・role・version の拒否後には応答と保存状態を確認し、正常に見えるだけの漏れを防ぐ。
 */

await test("未ログインは401と合成利用者選択を返し会社Aのreadだけを許可する", async () => {
  await withHttp(async ({ client }) => {
    const denied = await client.request("/employees");
    assert.equal(denied.status, 401);
    assert.doesNotMatch(denied.body, /合成社員A|合成社員B/u);
    assert.match(denied.headers.get("set-cookie") ?? "", /HttpOnly/u);
    assert.match(denied.headers.get("set-cookie") ?? "", /SameSite=Strict/u);
    await client.login();
    const page = await client.request("/employees");
    assert.match(page.body, /合成社員A/u);
    assert.doesNotMatch(page.body, /合成社員B|B専用の社員/u);
    assert.match(page.body, /24件/u);
  });
});

await test("HTTPから登録・表示・編集し更新のGETを提供しない", async () => {
  await withHttp(async ({ client, directory }) => {
    await client.login();
    const created = await client.form("/employees", {
      employeeNumber: "HTTP-1",
      name: "HTTP合成社員",
      department: "開発",
    });
    assert.equal(created.status, 303);
    const path = created.headers.get("location");
    assert.ok(path && /^\/employees\/\d+$/u.test(path));
    const page = await client.request(path);
    assert.match(page.body, /HTTP合成社員/u);
    assert.equal(
      (await client.form(path, { name: "HTTP変更後", department: "営業", version: "1" }))
        .status,
      303,
    );
    const id = Number(path.split("/").at(-1));
    assert.equal(directory.get(actorA, id).name, "HTTP変更後");
    assert.equal((await client.request(`${path}/retire`)).status, 404);
    assert.equal(directory.get(actorA, id).status, "active");
  });
});

await test("HTTPで退職・削除・復元しても復元だけで復職しない", async () => {
  await withHttp(async ({ client, directory }) => {
    await client.login();
    assert.equal(
      (await client.form("/employees/1/retire", { version: "1" })).status,
      303,
    );
    assert.equal(
      (await client.form("/employees/1/archive", { version: "2", confirm: "yes" }))
        .status,
      303,
    );
    assert.equal(
      (await client.form("/employees/1/restore", { version: "3", confirm: "yes" }))
        .status,
      303,
    );
    assert.equal(directory.get(actorA, 1).status, "retired");
    assert.equal(directory.get(actorA, 1).archived, false);
    assert.equal(
      (
        await client.form("/employees/1", {
          name: "氏名",
          department: "別部署",
          version: "4",
        })
      ).status,
      409,
    );
  });
});

await test("viewerは自社一覧と詳細だけを読めて全書込を403で拒否する", async () => {
  await withHttp(async ({ client, directory }) => {
    await client.login("a-viewer");
    assert.equal((await client.request("/employees/1")).status, 200);
    assert.equal(
      (
        await client.form("/employees", {
          employeeNumber: "DENY",
          name: "不可",
          department: "営業",
        })
      ).status,
      403,
    );
    assert.equal(
      (
        await client.form("/employees/1", {
          name: "不可",
          department: "営業",
          version: "1",
        })
      ).status,
      403,
    );
    for (const action of ["retire", "reinstate", "archive", "restore"]) {
      assert.equal(
        (await client.form(`/employees/1/${action}`, { version: "1", confirm: "yes" }))
          .status,
        403,
      );
    }
    assert.equal(directory.get(actorA, 1).version, 1);
  });
});

await test("越境したread・更新・全状態操作は404でBの内容も副作用も返さない", async () => {
  await withHttp(async ({ client, directory }) => {
    await client.login();
    const before = directory.get(actorB, 900);
    const read = await client.request("/employees/900");
    assert.equal(read.status, 404);
    assert.doesNotMatch(read.body, /B専用の社員/u);
    assert.equal(
      (
        await client.form("/employees/900", {
          name: "越境",
          department: "営業",
          version: "1",
        })
      ).status,
      404,
    );
    for (const action of ["retire", "reinstate", "archive", "restore"]) {
      assert.equal(
        (await client.form(`/employees/900/${action}`, { version: "1", confirm: "yes" }))
          .status,
        404,
      );
    }
    assert.deepEqual(directory.get(actorB, 900), before);
  });
});

await test("所属しない会社や外部tenant・roleの書換えから権限を得られない", async () => {
  await withHttp(async ({ client, directory }) => {
    await client.login();
    assert.equal(
      (await client.form("/fixture/session", { userId: "a-editor", tenantId: "B" }))
        .status,
      403,
    );
    const page = await client.request("/employees/1", {
      headers: { "x-tenant-id": "B", "x-role": "admin" },
    });
    assert.match(page.body, /合成社員A/u);
    assert.doesNotMatch(page.body, /合成社員B/u);
    assert.equal((await client.request("/employees?tenantId=B")).status, 400);
    assert.equal(
      (
        await client.form("/employees/1", {
          name: "不可",
          department: "開発",
          version: "1",
          role: "admin",
          tenantId: "B",
        })
      ).status,
      400,
    );
    assert.equal(directory.get(actorA, 1).version, 1);
  });
});

await test("CSRFとOriginの不一致を拒否し認証なし書込は401にする", async () => {
  await withHttp(async ({ client, app, directory }) => {
    const guest = new Client(app);
    assert.equal((await guest.form("/employees", {})).status, 401);
    await client.login();
    const input = { name: "未保存", department: "営業", version: "1" };
    assert.equal(
      (await client.form("/employees/1", { ...input, csrf: "wrong" })).status,
      403,
    );
    assert.equal(
      (await client.form("/employees/1", input, { origin: "https://example.invalid" }))
        .status,
      403,
    );
    assert.equal(directory.get(actorA, 1).version, 1);
  });
});

await test("同一Originの実フォームPOSTを妨げないReferrerPolicyを使いnull Originは拒否する", async () => {
  await withHttp(async ({ client, directory }) => {
    const initial = await client.request("/employees");
    assert.equal(initial.headers.get("referrer-policy"), "same-origin");
    await client.login();
    assert.equal(
      (
        await client.form(
          "/employees/1",
          { name: "拒否する変更", department: "開発", version: "1" },
          { origin: "null" },
        )
      ).status,
      403,
    );
    assert.equal(directory.get(actorA, 1).version, 1);
  });
});

await test("本文8KiB超過と不正UTF8・重複field・許可しない型を拒否する", async () => {
  await withHttp(async ({ client, directory }) => {
    await client.login();
    assert.equal(
      (
        await client.form("/employees/1", {
          name: "あ".repeat(9000),
          department: "営業",
          version: "1",
        })
      ).status,
      413,
    );
    const headers = { "content-type": "application/x-www-form-urlencoded" };
    assert.equal(
      (await client.request("/employees", { method: "POST", body: "name=%FF", headers }))
        .status,
      400,
    );
    assert.equal(
      (
        await client.request("/employees", {
          method: "POST",
          body: "name=a&name=b",
          headers,
        })
      ).status,
      400,
    );
    assert.equal(
      (
        await client.request("/employees", {
          method: "POST",
          body: new Uint8Array([255]),
          headers,
        })
      ).status,
      400,
    );
    assert.equal(
      (
        await client.request("/employees", {
          method: "POST",
          body: "{}",
          headers: { "content-type": "application/json" },
        })
      ).status,
      415,
    );
    assert.equal(directory.get(actorA, 1).version, 1);
  });
});

await test("一覧のfilterと次ページは自社だけを返し不正sortと深すぎるpageを拒否する", async () => {
  await withHttp(async ({ client }) => {
    await client.login();
    const second = await client.request("/employees?page=2");
    assert.equal(second.status, 200);
    assert.doesNotMatch(second.body, /合成社員B|B専用の社員/u);
    for (const query of ["sort=unsafe", "page=1001", "pageSize=51", "page=1&page=2"])
      assert.equal((await client.request(`/employees?${query}`)).status, 400);
    const literal = await client.request(
      `/employees?name=${encodeURIComponent("';DROP TABLE employees;--")}`,
    );
    assert.equal(literal.status, 200);
    assert.match(literal.body, /0件/u);
  });
});

await test("同じ画面versionの並行HTTP更新は一件だけ成功して他社は不変", async () => {
  await withHttp(async ({ client, directory }) => {
    await client.login();
    const results = await Promise.all(
      ["先の値", "後の値"].map((name) =>
        client.form("/employees/1", { name, department: "開発", version: "1" }),
      ),
    );
    assert.deepEqual(results.map((result) => result.status).sort(), [303, 409]);
    assert.equal(directory.get(actorA, 1).version, 2);
    assert.equal(directory.get(actorB, 1).version, 1);
  });
});

await test("保存不能時は503で内部SQLを隠し解除後にHTTPから回復できる", async () => {
  await withHttp(async ({ client, db, directory, logs }) => {
    await client.login();
    db.exec("PRAGMA query_only=ON");
    const result = await client.form("/employees/1", {
      name: "秘密にする入力氏名",
      department: "営業",
      version: "1",
    });
    assert.equal(result.status, 503);
    assert.doesNotMatch(
      result.body,
      /SQLITE|UPDATE employees|readonly|directory\.sqlite/u,
    );
    assert.doesNotMatch(
      JSON.stringify(logs),
      /秘密にする入力氏名|directory_session|SELECT|UPDATE/u,
    );
    assert.equal(directory.get(actorA, 1).version, 1);
    db.exec("PRAGMA query_only=OFF");
    assert.equal(
      (
        await client.form("/employees/1", {
          name: "回復した値",
          department: "営業",
          version: "1",
        })
      ).status,
      303,
    );
  });
});

await test("入力HTMLをescapeし秘密値と外部由来request IDを表示やログへ流さない", async () => {
  await withHttp(async ({ client, logs }) => {
    await client.login();
    const name = "<script>alert(1)</script>";
    const created = await client.form("/employees", {
      employeeNumber: "XSS",
      name,
      department: "開発",
    });
    const page = await client.request(created.headers.get("location") ?? "/employees", {
      headers: { "x-request-id": "caller-controlled" },
    });
    assert.match(page.body, /&lt;script&gt;/u);
    assert.doesNotMatch(page.body, /<script>/u);
    assert.equal(page.headers.get("cache-control"), "no-store");
    assert.match(
      page.headers.get("content-security-policy") ?? "",
      /default-src 'self'/u,
    );
    assert.notEqual(page.headers.get("x-request-id"), "caller-controlled");
    assert.doesNotMatch(JSON.stringify(logs), /caller-controlled|alert\(1\)/u);
    assert.ok(!page.body.includes(client.cookie.split("=")[1] ?? "impossible"));
  });
});

await test("sessionのリクエスト上限を超えると429を返す", async () => {
  await withHttp(
    async ({ client }) => {
      await client.login();
      assert.equal((await client.request("/employees")).status, 200);
      assert.equal((await client.request("/employees")).status, 429);
    },
    { rateLimit: 2 },
  );
});

await test("session期限切れ・偽造cookie・ログアウト後は再選択を要求する", async () => {
  let now = 0;
  await withHttp(
    async ({ client }) => {
      await client.login();
      now = 100;
      assert.equal((await client.request("/employees")).status, 401);
      await client.login();
      assert.equal((await client.form("/fixture/logout", {})).status, 303);
      assert.equal((await client.request("/employees")).status, 401);
      client.cookie = "directory_session=forged";
      assert.equal((await client.request("/employees")).status, 401);
    },
    { now: () => now, sessionTtlMs: 50 },
  );
});

await test("healthは社員データを返さずDB故障を検知する", async () => {
  await withHttp(async ({ client, db }) => {
    const healthy = await client.request("/health");
    assert.equal(healthy.status, 200);
    assert.equal(healthy.body, '{"status":"ok"}');
    assert.doesNotMatch(healthy.body, /社員|tenant|session/u);
    db.close();
    assert.equal((await client.request("/health", { headers: { origin } })).status, 503);
  });
});

await test("sessionの件数上限でも既存利用者を追い出さず新しいguestを429で拒否する", async () => {
  await withHttp(
    async ({ client, app }) => {
      await client.login();
      const extra = new Client(app);
      assert.equal((await extra.request("/employees")).status, 429);
      assert.equal((await client.request("/employees")).status, 200);
    },
    { maxSessions: 1 },
  );
});
