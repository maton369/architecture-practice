import { randomBytes } from "node:crypto";
import type { TenantContext } from "../contracts/employee.ts";
import { AppError } from "../contracts/errors.ts";

/*
 * @file このファイルは localhost の合成利用者を切り替える server-side session を管理する。
 *
 * app.ts の middleware が Cookie から session を解決し、fixture の切替・logout で ID と CSRF を回転する。
 * Cookie へはランダムな ID だけを渡し、Actor・期限・要求数は process 内の map に保存する。
 *
 * 要求間で「現在の tenant」を共有せず、個々の session へ結び付ける。期限切れ・未知 ID は guest として扱い、
 * 件数上限と session ごとの固定窓 rate limit で演習の資源を制限する。保存先はメモリだけで、再起動すると失効する。
 * DB の membership 照合は service / repository が別途行い、この fixture を本番の認証方式へ転用しない。
 */

/** tokenはcookie/form専用とし、社員DTOやログへ渡さない。 */
export interface Session {
  id: string;
  csrf: string;
  actor: TenantContext | null;
  expiresAt: number;
  windowAt: number;
  requests: number;
}

/** 時刻を注入して有効期限/rate limitをsleepなしで検証できる設定。 */
export interface SessionOptions {
  now: () => number;
  ttlMs: number;
  rateLimit: number;
  maximum: number;
}

/** A/Bの要求間でcontextを混ぜず、再起動時には全sessionを失効させる。 */
export class Sessions {
  private readonly records = new Map<string, Session>();
  private readonly options: SessionOptions;

  /** 上限と期限はcmdの設定から受け取り、リクエストで変更しない。 */
  constructor(options: SessionOptions) {
    this.options = options;
  }

  /** cookieが失効/偽造なら主体を返さず、新しいguestを作る。 */
  resolve(id: string | undefined): Session {
    const found = id ? this.records.get(id) : undefined;
    if (found && found.expiresAt > this.options.now()) return found;
    return this.create(null);
  }

  /** 失効分を除去してから固定上限を検査し、未知cookieによるメモリ増加を止める。 */
  create(actor: TenantContext | null): Session {
    const now = this.options.now();
    for (const [id, record] of this.records)
      if (record.expiresAt <= now) this.records.delete(id);
    if (this.records.size >= this.options.maximum)
      throw new AppError(
        429,
        "学習用sessionが上限です。しばらく待って再実行してください。",
      );
    // session/CSRFの偽造を難しくするため、予測困難な256bit tokenを別々に発行する。
    // 操作の繰返しでsessionを無期限に延命しないよう、発行時からの絶対期限とする。
    const session = {
      id: randomBytes(32).toString("hex"),
      csrf: randomBytes(32).toString("hex"),
      actor,
      expiresAt: now + this.options.ttlMs,
      windowAt: now,
      requests: 0,
    };
    this.records.set(session.id, session);
    return session;
  }

  /**
   * fixture 切替・logout 時に古い ID を失効させ、新しい session を発行する。
   *
   * 同じ Cookie と CSRF を使い続ける session 固定化や、切替前の form の再利用を避ける。
   * 利用者切替の所属照合は app / repository が先に済ませ、ここでは保存する主体と期限を結び付ける。
   */
  rotate(before: Session, actor: TenantContext | null): Session {
    this.records.delete(before.id);
    return this.create(actor);
  }

  /** 1分windowの単純上限。信頼しないIP/headerでbucketを選ばない。 */
  rate(session: Session): void {
    const now = this.options.now();
    // fixed windowは境界前後に要求が集中し得る。教材の資源保護であり厳密な分散rate limiterではない。
    if (now - session.windowAt >= 60_000) {
      session.windowAt = now;
      session.requests = 0;
    }
    session.requests += 1;
    if (session.requests > this.options.rateLimit)
      throw new AppError(429, "リクエストが多すぎます。1分待って再実行してください。");
  }
}
