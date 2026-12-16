import assert from "node:assert/strict";
import { once } from "node:events";
import { createServer, request } from "node:http";
import test from "node:test";
import { getRequestListener } from "@hono/node-server";
import { actorA, baseQuery } from "./fixtures.ts";
import { origin, withHttp } from "./http-client.ts";

/*
 * @file Honoの本文上限を、Node adapterと実HTTPのContent-Length／chunked経路で確かめる。
 *
 * networkなしのDocker内loopbackへ一時serverを作り、実SQLiteのfixtureへ接続する。
 * 稼働中のapp・host公開port・実データは使わない。試験用serverは待受け終了後に必ず閉じる。
 * cmdの起動設定／timeoutやhostからの疎通は別のsmoke検証であり、この試験の保証範囲には含めない。
 */

/** 送信先と資格情報を固定し、本文のHTTP framingだけを切り替える。 */
interface Submission {
  port: number;
  cookie: string;
  body: string;
  framing: "length" | "chunked";
}

/** 同じ本文をContent-Length付きか複数chunkで送り、応答を読み切って接続を残さない。 */
const submit = (input: Submission): Promise<number> =>
  new Promise((resolve, reject) => {
    const headers = {
      origin,
      cookie: input.cookie,
      "content-type": "application/x-www-form-urlencoded",
      ...(input.framing === "length"
        ? { "content-length": String(Buffer.byteLength(input.body)) }
        : { "transfer-encoding": "chunked" }),
    };
    const outgoing = request(
      {
        host: "127.0.0.1",
        port: input.port,
        path: "/employees",
        method: "POST",
        headers,
        agent: false,
      },
      (response) => {
        response.resume();
        response.once("error", reject);
        response.once("end", () => resolve(response.statusCode ?? 0));
      },
    );
    outgoing.setTimeout(2000, () =>
      outgoing.destroy(new Error("監査試験のHTTP待機期限")),
    );
    outgoing.once("error", reject);
    for (let offset = 0; offset < input.body.length; offset += 4096)
      outgoing.write(input.body.slice(offset, offset + 4096));
    outgoing.end();
  });

await test("実Node HTTPでも長さ指定とchunkedの8KiB超過を業務処理前に413で拒否する", async (t) => {
  await withHttp(async ({ app, client, directory, db }) => {
    await client.login();
    const listener = getRequestListener(app.fetch);
    const server = createServer((incoming, outgoing) => {
      void listener(incoming, outgoing).catch(() => outgoing.destroy());
    });
    server.listen(0, "127.0.0.1");
    await once(server, "listening");
    try {
      const address = server.address();
      assert.ok(address && typeof address !== "string");
      const create = t.mock.method(directory, "create");
      const before = db
        .prepare("SELECT * FROM employees ORDER BY tenant_id,local_id")
        .all();
      const body = new URLSearchParams({
        csrf: client.csrf,
        name: "x".repeat(8193),
      }).toString();
      for (const framing of ["length", "chunked"] as const) {
        assert.equal(
          await submit({ port: address.port, cookie: client.cookie, body, framing }),
          413,
        );
        assert.equal(create.mock.callCount(), 0);
        assert.deepEqual(
          db.prepare("SELECT * FROM employees ORDER BY tenant_id,local_id").all(),
          before,
        );
      }
      const valid = new URLSearchParams({
        csrf: client.csrf,
        employeeNumber: "TCP-BIND",
        name: "O'Reilly",
        department: "開発",
      }).toString();
      assert.equal(
        await submit({
          port: address.port,
          cookie: client.cookie,
          body: valid,
          framing: "length",
        }),
        303,
      );
      assert.equal(create.mock.callCount(), 1);
      assert.equal(directory.list(actorA, { ...baseQuery, name: "O'Reilly" }).total, 1);
    } finally {
      const closed = once(server, "close");
      server.close();
      server.closeAllConnections();
      await closed;
    }
  });
});
