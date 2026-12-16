import assert from "node:assert/strict";
import { createApp, type AppOptions, type LogEvent } from "../src/presentation/app.ts";
import { withDirectory, type Fixture } from "./fixtures.ts";

/*
 * @file ブラウザーを使わずFetch境界を通し、cookie/CSRFのやり取りも実際のHTMLから得る。
 *
 * http.test.ts が Hono の Fetch 境界を操作するために使う。Cookie / CSRF は実際の応答から得て、
 * form の送信と session 切替を再現する。実 TCP や browser の描画を確認する client ではない。
 */

export const origin = "http://127.0.0.1:18002";

/** 応答本文を一回だけ読み、status/headerと一緒に試験へ渡す。 */
export interface Reply {
  status: number;
  headers: Headers;
  body: string;
}

/** 合成cookieを持つ一利用者。任意header/bodyの拒否側も同じ入口で検証できる。 */
export class Client {
  private readonly app: ReturnType<typeof createApp>;
  cookie = "";
  csrf = "";

  /** 一つのappへ接続し、別Clientとはcookieを共有しない。 */
  constructor(app: ReturnType<typeof createApp>) {
    this.app = app;
  }

  /** Set-Cookieとformのtokenを実際の応答から読み取る。redirectは自動追跡しない。 */
  async request(path: string, options: RequestInit = {}): Promise<Reply> {
    const headers = new Headers(options.headers);
    headers.set("cookie", this.cookie);
    if (options.method === "POST" && !headers.has("origin"))
      headers.set("origin", origin);
    const response = await this.app.request(`${origin}${path}`, { ...options, headers });
    // fixture切替時のsession回転を再現するため、同名cookieは実ブラウザーと同じく最後の値を使う。
    const cookie = response.headers.getSetCookie().at(-1)?.split(";")[0];
    if (cookie) this.cookie = cookie;
    const body = await response.text();
    const csrf = /name="csrf"\s+value="([a-f0-9]+)"/u.exec(body)?.[1];
    if (csrf) this.csrf = csrf;
    return { status: response.status, headers: response.headers, body };
  }

  /** 通常フォームと同じContent-Type/Origin/CSRFを付けて送信する。 */
  form(
    path: string,
    fields: Record<string, string>,
    headers: Record<string, string> = {},
  ): Promise<Reply> {
    return this.request(path, {
      method: "POST",
      body: new URLSearchParams({ csrf: this.csrf, ...fields }),
      headers: { "content-type": "application/x-www-form-urlencoded", ...headers },
    });
  }

  /** fixtureの所属照合を経てログインし、新しいsessionのtokenを取り直す。 */
  async login(userId = "a-editor", tenantId = "A"): Promise<void> {
    await this.request("/employees");
    assert.equal((await this.form("/fixture/session", { userId, tenantId })).status, 303);
    assert.equal((await this.request("/employees")).status, 200);
  }
}

/** DBをmockにせず、HTTPの応答と永続状態・安全なログを一緒に検査する。 */
export interface HttpFixture extends Fixture {
  client: Client;
  app: ReturnType<typeof createApp>;
  logs: LogEvent[];
}

/** appごとにsessionとrate limitを分離し、試験終了時には実DBも撤収する。 */
export const withHttp = async (
  run: (fixture: HttpFixture) => unknown,
  options: Partial<AppOptions> = {},
): Promise<void> => {
  await withDirectory((fixture) => {
    const logs: LogEvent[] = [];
    const app = createApp({
      directory: fixture.directory,
      origin,
      log: (event) => {
        logs.push(event);
      },
      ...options,
    });
    return run({ ...fixture, app, client: new Client(app), logs });
  });
};
