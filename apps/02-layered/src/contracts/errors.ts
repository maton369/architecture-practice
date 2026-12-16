/*
 * @file このファイルは層を越えて伝える既知の失敗 AppError を定義する。
 *
 * service と repository は公開可能な status / message をここで揃え、presentation の onError が応答へ変換する。
 * DB の例外そのものや入力の全文は message に渡さない。未知の例外の公開判断は presentation に任せる。
 */

/** HTTPで識別する失敗。messageには入力値・SQL・秘密を含めない。 */
export class AppError extends Error {
  readonly status: 400 | 401 | 403 | 404 | 409 | 413 | 415 | 429 | 503;

  /** 公開してよい固定messageとstatusだけを保持する。 */
  constructor(status: AppError["status"], message: string) {
    super(message);
    this.name = "AppError";
    this.status = status;
  }
}
