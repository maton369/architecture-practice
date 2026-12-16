import assert from "node:assert/strict";
import test from "node:test";
import { actorA } from "./fixtures.ts";
import { withHttp } from "./http-client.ts";

/*
 * @file 初回の案内と登録エラーの修正経路を、HTTPから実SQLiteまで確認する。
 *
 * 認証前は401のまま社員を隠す。新規登録の失敗では許可した有効な項目だけを表示へ戻し、
 * CSRFを含む実応答からの再送で登録できることを確かめる。更新のversion契約は変更しない。
 */

/** 応答の本文やCSRFを失敗ログへ出さず、必要な表示だけを確認する。 */
const contains = (body: string, pattern: RegExp): void => {
  assert.ok(pattern.test(body), `必要な表示がありません: ${pattern.source}`);
};

/** 非表示の契約を確認し、失敗時にも本文やCSRFを出力しない。 */
const excludes = (body: string, pattern: RegExp): void => {
  assert.ok(!pattern.test(body), `禁止した表示があります: ${pattern.source}`);
};

await test("初回は401を維持し社員データを隠して利用者の選択を案内する", async () => {
  await withHttp(async ({ client }) => {
    const page = await client.request("/employees");
    assert.equal(page.status, 401);
    contains(page.body, /学習用の利用者を選んで開始/u);
    excludes(page.body, /操作を確認してください|合成社員A|合成社員B/u);
    excludes(page.body, /role="alert"/u);
    await client.login();
    assert.equal((await client.request("/employees")).status, 200);
  });
});

await test("番号重複では409のformへ有効入力をescapeして戻し番号の修正後だけ登録する", async () => {
  await withHttp(async ({ client, directory, logs }) => {
    await client.login();
    const before = directory.get(actorA, 1);
    const input = {
      employeeNumber: "A001",
      name: '<img src=x onerror="bad">',
      department: "研究",
    };
    const rejected = await client.form("/employees", input);
    assert.equal(rejected.status, 409);
    contains(rejected.body, /登録できませんでした/u);
    contains(rejected.body, /name="employeeNumber"[^>]*value="A001"/u);
    contains(rejected.body, /&lt;img src=x onerror=&quot;bad&quot;&gt;/u);
    excludes(rejected.body, /<img\b/u);
    contains(rejected.body, /value="研究"/u);
    contains(rejected.body, /登録する/u);
    assert.deepEqual(directory.get(actorA, 1), before);
    excludes(JSON.stringify(logs), /onerror|研究/u);
    const accepted = await client.form("/employees", {
      ...input,
      employeeNumber: "RETRY-1",
    });
    assert.equal(accepted.status, 303);
    const path = accepted.headers.get("location");
    assert.ok(path);
    const id = Number(path.split("/").at(-1));
    assert.equal(directory.get(actorA, id).name, input.name);
  });
});

await test("入力違反では有効項目だけを保持し未知の項目や不正値をformへ戻さない", async () => {
  await withHttp(async ({ client, db }) => {
    await client.login();
    const changes = db.prepare("SELECT total_changes() AS changes").get();
    const rejected = await client.form("/employees", {
      employeeNumber: "INVALID?",
      name: "保持する合成氏名",
      department: "営業",
      role: "FORBIDDEN-DRAFT",
    });
    assert.equal(rejected.status, 400);
    contains(rejected.body, /登録できませんでした/u);
    contains(rejected.body, /value="保持する合成氏名"/u);
    contains(rejected.body, /value="営業"/u);
    excludes(rejected.body, /INVALID\?|FORBIDDEN-DRAFT/u);
    assert.deepEqual(db.prepare("SELECT total_changes() AS changes").get(), changes);
  });
});

await test("一覧の横スクロールをfocusでき案内に関連付け閲覧者には詳細の読取を案内する", async () => {
  await withHttp(async ({ client }) => {
    await client.login("a-viewer");
    const page = await client.request("/employees");
    assert.equal(page.status, 200);
    contains(page.body, /aria-label="社員一覧の横スクロール"/u);
    contains(page.body, /tabindex="0"/u);
    contains(page.body, /aria-describedby="table-help"/u);
    contains(page.body, /id="table-help"/u);
    contains(page.body, /詳細を見る/u);
    excludes(page.body, /詳細・編集 →|＋ 社員を登録/u);
    assert.equal((await client.request("/employees/new")).status, 403);
  });
});
