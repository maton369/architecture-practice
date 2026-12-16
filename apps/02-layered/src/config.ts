import { isAbsolute, join } from "node:path";
import { z } from "zod";
import { AppError } from "./contracts/errors.ts";

/*
 * @file このファイルは起動時の環境変数を検証し、HTTP と DB に渡す固定設定を作る。
 *
 * cmd/directory の main から readConfig が呼ばれる。環境変数の読取はここに限定し、他の層が要求ごとに
 * 値を読み直したり、form から保存先や認可用 Origin を上書きしたりしない。
 *
 * Zod で絶対 path・port・明示 boolean・localhost HTTP Origin を検証してから Config へ写す。
 * 未知の OS 環境変数は採用せず、失敗時は設定値の全文を返さない。このファイル自体は DB や待受けを作らない。
 */

// z.objectは未知のOS環境変数を結果から落とす。業務入力のstrictObjectとは用途が異なる。
const environmentSchema = z.object({
  DATA_DIR: z.string().refine(isAbsolute).default("/data"),
  HTTP_HOST: z.enum(["0.0.0.0", "127.0.0.1"]).default("0.0.0.0"),
  HTTP_PORT: z
    .string()
    .regex(/^\d+$/u)
    // Zod 4のtransform後にpipeで数値範囲を検証する。defaultは出力型の8080を返す。
    .transform(Number)
    .pipe(z.number().int().min(1024).max(65535))
    .default(8080), // 非rootで使える内部port。外部の18002はComposeでlocalhostへだけ公開。
  PUBLIC_ORIGIN: z
    .url()
    .refine((value) => {
      const url = new URL(value);
      return (
        url.protocol === "http:" &&
        ["127.0.0.1", "localhost"].includes(url.hostname) &&
        !url.username &&
        !url.password &&
        url.pathname === "/" &&
        !url.search &&
        !url.hash
      );
    })
    .default("http://127.0.0.1:18002"),
  DIRECTORY_READONLY: z
    .enum(["true", "false"])
    .default("false")
    .transform((value) => value === "true"),
});

/**
 * 起動設定を検証し、採用した値だけを固定の Config へ写す。
 *
 * cmd の main が1回読み、HTTP 要求からは設定を上書きしない。未知の OS 環境変数は結果へ含めず、
 * 不正な設定では値の全文を返さず503を投げる。DB や directory を作る副作用は持たない。
 */
export const readConfig = (environment: NodeJS.ProcessEnv = process.env) => {
  const parsed = environmentSchema.safeParse(environment);
  if (!parsed.success)
    throw new AppError(
      503,
      "起動設定が正しくありません。READMEの設定条件を確認してください。",
    );
  const { data } = parsed;
  return {
    dataDir: data.DATA_DIR,
    databasePath: join(data.DATA_DIR, "directory.sqlite"),
    snapshotPath: join(data.DATA_DIR, "directory.snapshot.sqlite"),
    host: data.HTTP_HOST,
    port: data.HTTP_PORT,
    origin: new URL(data.PUBLIC_ORIGIN).origin,
    readOnly: data.DIRECTORY_READONLY,
  };
};

/** HTTP要求から変更できない、検証済みの起動値。 */
export type Config = ReturnType<typeof readConfig>;
