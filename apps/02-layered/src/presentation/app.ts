import { randomUUID, timingSafeEqual } from "node:crypto";
import { Hono, type Context, type MiddlewareHandler } from "hono";
import { bodyLimit } from "hono/body-limit";
import { getCookie, setCookie } from "hono/cookie";
import { z } from "zod";
import { parseInput, type TenantContext } from "../contracts/employee.ts";
import { AppError } from "../contracts/errors.ts";
import type { DirectoryService } from "../service/directory.ts";
import { parseBody, parseEncoded, registrationDraft } from "./forms.ts";
import { Sessions, type Session } from "./sessions.ts";
import { renderEmployee, renderError, renderList, renderWelcome } from "./views.ts";

/*
 * @file このファイルは Hono の route と共通 middleware を組み立て、HTTP と DirectoryService の境界を担当する。
 *
 * cmd/directory の createApp 呼出しで service を受け取り、Hono context に要求固有の session と request ID を置く。
 * 処理順は観測 → 本文上限 → session / Origin / CSRF → handler。共通保護は未知の route にも適用する。
 *
 * handler は form / query を service へ渡し、結果を views の HTML か成功後の303へ変換する。DB を直接呼ばず、
 * query / body / header の tenant や role を認可の根拠にしない。合成利用者の切替も DB membership を照合する。
 *
 * 既知の AppError だけを公開文言へ戻し、未知の失敗は安全な503へ写す。ログは request ID・tenant・method・status・level に
 * 限定し、名前・本文・token を含めない。session はローカル合成 fixture 用で、本番認証とは扱わない。
 */

/** ログへ出す項目をallowlistで固定し、名前・本文・cookie・SQLを含めない。 */
export interface LogEvent {
  request_id: string;
  tenant_id: string;
  method: string;
  status: number;
  level: "info" | "warn" | "error";
}

/** cmdまたは試験だけが構成する値。HTTP要求から上限/接続先を上書きしない。 */
export interface AppOptions {
  directory: DirectoryService;
  origin: string;
  log: (event: LogEvent) => void;
  css?: string;
  now?: () => number;
  sessionTtlMs?: number;
  rateLimit?: number;
  maxSessions?: number;
}

/** リクエストごとの値だけをHono contextへ入れ、グローバルな現在tenantを作らない。 */
type WebEnv = {
  Variables: { session: Session; fields: Record<string, string>; requestId: string };
};
/** Handlerで使う型を統一し、未検証bodyを型castで信頼しない。 */
type WebContext = Context<WebEnv>;

const identitySchema = z.strictObject({
  userId: z.string().regex(/^[ab]-(editor|viewer)$/u),
  tenantId: z.enum(["A", "B"]),
});

/** 同じsessionを同時利用してもrequest IDを共有/上書きしないcontextを作る。 */
const actorFor = (context: WebContext): TenantContext => {
  const { actor } = context.get("session");
  if (!actor) throw new AppError(401, "下の学習用の利用者を選択してください。");
  return { ...actor, requestId: context.get("requestId") };
};

/** tokenは長さも確認してからconstant-time比較し、比較エラーやログ出力を避ける。 */
const csrfMatches = (actual: string | undefined, expected: string): boolean => {
  // Timing Attack対策としてtokenを比較し、長さ違いの例外も防ぐ。処理全体の一定時間は保証しない。
  const left = Buffer.from(actual ?? "");
  const right = Buffer.from(expected);
  return left.length === right.length && timingSafeEqual(left, right);
};

/** localhost HTTPのfixture用cookie。実認証へ転用しない。 */
const writeCookie = (context: WebContext, session: Session, ttlMs: number): void => {
  // Hono setCookieでHttpOnlyとSameSite=Strictを指定。localhost HTTPの教材ではSecureを付けず、HTTPS公開用には転用しない。
  // Max-Ageはcookieの秒数であり、server側の絶対期限はSessions.resolveでも別に検証する。
  setCookie(context, "directory_session", session.id, {
    httpOnly: true,
    sameSite: "Strict",
    path: "/",
    maxAge: Math.ceil(ttlMs / 1000),
  });
};

/** headerを毎回適用し、内部エラーの応答にもrequest IDと保存禁止を付ける。 */
const observation =
  (options: AppOptions): MiddlewareHandler<WebEnv> =>
  async (context, next) => {
    // 外部x-request-idによるログの混同を避けるため、識別子はserver側で生成する。
    const requestId = randomUUID();
    context.set("requestId", requestId);
    context.header("x-request-id", requestId);
    context.header("cache-control", "no-store");
    // CSPはJS/埋込object/frameを禁止し、HTML escapeと併用する。nosniffでContent-Typeの推測を抑える。
    context.header(
      "content-security-policy",
      "default-src 'self'; script-src 'none'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    );
    context.header("x-content-type-options", "nosniff");
    // no-referrerは通常のHTML form POSTでOriginをnullにし、厳密なOrigin/CSRF検査と衝突する。
    // same-originで外部へのRefererを抑えつつ、同一Originのform送信を成立させる。null Originは許可しない。
    context.header("referrer-policy", "same-origin");
    // Hono middlewareはnextをawaitした後に確定応答を読める。失敗応答も同じallowlistで観測する。
    await next();
    let level: LogEvent["level"] = "info";
    if (context.res.status >= 400) level = "warn";
    if (context.res.status >= 500) level = "error";
    options.log({
      request_id: requestId,
      tenant_id: context.get("session")?.actor?.tenantId ?? "-",
      method: context.req.method,
      status: context.res.status,
      level,
    });
  };

/**
 * POST の主体・Origin・本文形式・CSRF を確認し、業務入力だけを context へ渡す。
 *
 * fixture の初回切替以外は利用者を要求する。拒否時は handler へ進めず、入力や token を公開しない。
 * 字句の厳密な解釈は forms、業務上の許可項目と editor 判定は service でも確認する。
 */
const readPost = async (
  context: WebContext,
  session: Session,
  origin: string,
): Promise<void> => {
  if (context.req.path !== "/fixture/session") actorFor(context);
  if (context.req.header("origin") !== origin)
    throw new AppError(403, "許可しない送信元です。");
  const contentType = context.req.header("content-type")?.split(";")[0]?.trim();
  if (contentType !== "application/x-www-form-urlencoded")
    throw new AppError(415, "HTMLフォームで送信してください。");
  const fields = parseBody(await context.req.arrayBuffer());
  if (!csrfMatches(fields.csrf, session.csrf))
    throw new AppError(403, "画面を読み直してから再実行してください。");
  delete fields.csrf;
  context.set("fields", fields);
};

/** sessionをHTTP境界で確定し、healthと静的CSSはsession枠を消費しない。 */
const protection =
  (sessions: Sessions, options: AppOptions): MiddlewareHandler<WebEnv> =>
  async (context, next) => {
    if (context.req.path === "/health" || context.req.path === "/style.css") {
      await next();
      return;
    }
    const session = sessions.resolve(getCookie(context, "directory_session"));
    context.set("session", session);
    writeCookie(context, session, options.sessionTtlMs ?? 1_800_000);
    sessions.rate(session);
    if (context.req.method === "POST") await readPost(context, session, options.origin);
    await next();
  };

/** fixtureの切替でもmembershipを照合し、成功時だけsessionとCSRFを回転する。 */
const registerIdentity = (
  app: Hono<WebEnv>,
  sessions: Sessions,
  options: AppOptions,
): void => {
  app.post("/fixture/session", (context) => {
    const { userId, tenantId } = parseInput(identitySchema, context.get("fields"));
    const actor = options.directory.identify(userId, tenantId, context.get("requestId"));
    const session = sessions.rotate(context.get("session"), actor);
    context.set("session", session);
    writeCookie(context, session, options.sessionTtlMs ?? 1_800_000);
    return context.redirect("/employees", 303);
  });
  app.post("/fixture/logout", (context) => {
    parseInput(z.strictObject({}), context.get("fields"));
    const session = sessions.rotate(context.get("session"), null);
    context.set("session", session);
    writeCookie(context, session, options.sessionTtlMs ?? 1_800_000);
    return context.redirect("/employees", 303);
  });
};

/** HTTP層はqueryを厳密に分解するだけで、filterの業務上の意味はserviceが判断する。 */
const registerReads = (app: Hono<WebEnv>, options: AppOptions): void => {
  app.get("/", (context) => context.redirect("/employees", 303));
  app.get("/health", (context) => {
    options.directory.health();
    return context.json({ status: "ok" });
  });
  app.get("/style.css", (context) =>
    context.body(options.css ?? "", 200, { "content-type": "text/css; charset=utf-8" }),
  );
  app.get("/employees", (context) => {
    const actor = actorFor(context);
    const query = parseEncoded(new URL(context.req.url).search.slice(1));
    const page = options.directory.list(actor, query);
    return context.html(renderList(context.get("session"), page, query));
  });
  app.get("/employees/new", (context) => {
    if (actorFor(context).role !== "editor")
      throw new AppError(403, "閲覧者は登録できません。");
    return context.html(renderEmployee(context.get("session")));
  });
  app.get("/employees/:id", (context) =>
    context.html(
      renderEmployee(
        context.get("session"),
        options.directory.get(actorFor(context), context.req.param("id")),
      ),
    ),
  );
};

/** 値の検証・業務判断・保存はserviceへ委ね、成功後だけ303で読取画面へ戻す。 */
const registerWrites = (app: Hono<WebEnv>, directory: DirectoryService): void => {
  app.post("/employees", (context) => {
    try {
      const row = directory.create(actorFor(context), context.get("fields"));
      return context.redirect(`/employees/${row.id}`, 303);
    } catch (error) {
      // 既知の登録エラーだけをformへ戻す。認可・CSRF・保存障害と更新のversion競合は共通の拒否経路に残す。
      if (!(error instanceof AppError) || (error.status !== 400 && error.status !== 409))
        throw error;
      return context.html(
        renderEmployee(context.get("session"), undefined, {
          message: error.message,
          draft: registrationDraft(context.get("fields")),
        }),
        error.status,
      );
    }
  });
  app.post("/employees/:id", (context) => {
    const row = directory.update(
      actorFor(context),
      context.req.param("id"),
      context.get("fields"),
    );
    return context.redirect(`/employees/${row.id}`, 303);
  });
  app.post("/employees/:id/:action", (context) => {
    const row = directory.transition(
      actorFor(context),
      context.req.param("id"),
      context.req.param("action"),
      context.get("fields"),
    );
    return context.redirect(`/employees/${row.id}`, 303);
  });
};

/**
 * service と固定した HTTP 設定を受け取り、共通保護と route を持つ Hono app を返す。
 *
 * cmd が実 HTTP へ接続し、結合試験も同じ middleware / handler を Fetch 境界から通す。
 * DB は直接受け取らず、session はこの app instance に閉じる。生成だけでは待受けを始めない。
 */
export const createApp = (options: AppOptions): Hono<WebEnv> => {
  const app = new Hono<WebEnv>();
  // 30分・120要求/分・128sessionは一人用演習のメモリ/連打を制限する暫定予算。本番SLOではない。
  const sessions = new Sessions({
    now: options.now ?? Date.now,
    ttlMs: options.sessionTtlMs ?? 1_800_000,
    rateLimit: options.rateLimit ?? 120,
    maximum: options.maxSessions ?? 128,
  });
  // Hono onErrorは例外の公開窓口。既知AppError以外のstack/SQL/入力は応答へ載せない。
  app.onError((error, context) => {
    const safe =
      error instanceof AppError
        ? error
        : new AppError(503, "処理を完了できません。状態を確認してください。");
    if (
      safe.status === 401 &&
      context.req.method === "GET" &&
      context.req.path === "/employees"
    )
      return context.html(renderWelcome(context.get("session")), 401);
    return context.html(
      renderError(safe.message, safe.status, context.get("session")),
      safe.status,
    );
  });
  app.notFound((context) =>
    context.html(
      renderError("対象の画面が見つかりません。", 404, context.get("session")),
      404,
    ),
  );
  // 登録順にmiddlewareを通す。観測→本文上限→session/CSRF→handlerとし、拒否応答も観測する。
  app.use("*", observation(options));
  app.use(
    "*",
    // Hono 4 bodyLimitのmaxSizeはbyte数。8KiBは短い社員form用の暫定予算で、文字数制約とは別。
    bodyLimit({
      maxSize: 8192,
      onError: () => {
        throw new AppError(413, "本文は8KiB以下にしてください。");
      },
    }),
  );
  app.use("*", protection(sessions, options));
  registerIdentity(app, sessions, options);
  registerReads(app, options);
  registerWrites(app, options.directory);
  return app;
};
