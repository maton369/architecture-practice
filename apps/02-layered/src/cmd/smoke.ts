import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import type { Config } from "../config.ts";

/*
 * @file このファイルは稼働中の社員名簿へ実 TCP で接続し、主要導線と拒否を確認する運用用 client。
 *
 * cmd/directory の smoke mode から呼ばれ、container 内の loopback HTTP を操作する。Cookie と HTML の CSRF を
 * 引き継いで合成利用者を選び、CRUD・version・越境・viewer の代表的な拒否を確認する。
 *
 * 通常 mode では専用の合成社員を作るため稼働 DB を変更する。readonly 演習では read 成功・write 503を確認する。
 * console へ Cookie / token / 社員本文を出さない。browser の実描画や全拒否パターンの網羅は別の確認とする。
 */

/** 応答を消費してcookie/CSRFを次の実リクエストへ引き継ぐ一利用者。 */
class SmokeClient {
  private readonly config: Config;
  private cookie = "";
  private csrf = "";

  /** Docker内のloopbackへだけ接続し、外部サービスを呼ばない。 */
  constructor(config: Config) {
    this.config = config;
  }

  /** redirectを自動追跡せず、API/フォームと同じstatusを確認する。 */
  async request(path: string, fields?: Record<string, string>) {
    const headers = new Headers({ cookie: this.cookie });
    const options: RequestInit = {
      headers,
      redirect: "manual",
      signal: AbortSignal.timeout(5000),
    };
    if (fields) {
      headers.set("origin", this.config.origin);
      headers.set("content-type", "application/x-www-form-urlencoded");
      options.method = "POST";
      options.body = new URLSearchParams({ csrf: this.csrf, ...fields });
    }
    const response = await fetch(`http://127.0.0.1:${this.config.port}${path}`, options);
    // fixture切替時のsession回転を再現するため、同名cookieは実ブラウザーと同じく最後の値を使う。
    const cookie = response.headers.getSetCookie().at(-1)?.split(";")[0];
    if (cookie) this.cookie = cookie;
    const body = await response.text();
    const csrf = /name="csrf"\s+value="([a-f0-9]+)"/u.exec(body)?.[1];
    if (csrf) this.csrf = csrf;
    return { status: response.status, body, location: response.headers.get("location") };
  }

  /** 合成利用者の所属照合も実HTTPの入口を通す。 */
  async login(userId = "a-editor", tenantId = "A"): Promise<void> {
    await this.request("/employees");
    assert.equal(
      (await this.request("/fixture/session", { userId, tenantId })).status,
      303,
    );
    assert.equal((await this.request("/employees")).status, 200);
  }
}

/** 正常CRUD相当・version/越境/roleの拒否を、専用の合成社員で実行する。 */
const normalSmoke = async (client: SmokeClient): Promise<void> => {
  const created = await client.request("/employees", {
    employeeNumber: `SMOKE-${randomUUID().slice(0, 8)}`,
    name: "smoke用合成社員",
    department: "開発",
  });
  assert.equal(created.status, 303);
  assert.ok(created.location);
  const path = created.location;
  assert.match((await client.request(path)).body, /smoke用合成社員/u);
  assert.equal(
    (
      await client.request(path, {
        name: "smoke変更後",
        department: "営業",
        version: "1",
      })
    ).status,
    303,
  );
  assert.equal(
    (await client.request(path, { name: "再送", department: "営業", version: "1" }))
      .status,
    409,
  );
  assert.equal((await client.request(`${path}/retire`, { version: "2" })).status, 303);
  assert.equal(
    (await client.request(path, { name: "拒否", department: "別部署", version: "3" }))
      .status,
    409,
  );
  assert.equal(
    (await client.request(`${path}/archive`, { version: "3", confirm: "yes" })).status,
    303,
  );
  assert.equal(
    (await client.request(`${path}/restore`, { version: "4", confirm: "yes" })).status,
    303,
  );
  assert.equal((await client.request("/employees/900")).status, 404);
  await client.login("a-viewer");
  assert.equal(
    (
      await client.request("/employees", {
        employeeNumber: "DENY",
        name: "拒否",
        department: "営業",
      })
    ).status,
    403,
  );
};

/** 故障演習では実read-only volumeへの保存を503として検出し、readは維持する。 */
export const smoke = async (config: Config): Promise<void> => {
  const client = new SmokeClient(config);
  assert.equal((await client.request("/health")).status, 200);
  assert.equal((await client.request("/employees")).status, 401);
  await client.login();
  if (config.readOnly) {
    assert.equal(
      (
        await client.request("/employees", {
          employeeNumber: "FAULT",
          name: "保存しない社員",
          department: "営業",
        })
      ).status,
      503,
    );
    assert.equal((await client.request("/employees")).status, 200);
  } else await normalSmoke(client);
  process.stdout.write(
    `PASS: real HTTP smoke (${config.readOnly ? "read-only fault detected" : "CRUD, state, version, tenancy, role"})\n`,
  );
};
