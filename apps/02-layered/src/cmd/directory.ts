import { mkdirSync, readFileSync } from "node:fs";
import { createServer, type Server } from "node:http";
import type { DatabaseSync } from "node:sqlite";
import { getRequestListener } from "@hono/node-server";
import { z } from "zod";
import { readConfig, type Config } from "../config.ts";
import { parseInput } from "../contracts/employee.ts";
import { AppError } from "../contracts/errors.ts";
import { createApp, type LogEvent } from "../presentation/app.ts";
import { openDatabase } from "../repository/database.ts";
import { DirectoryRepository } from "../repository/directory.ts";
import { backupDatabase, restoreDatabase } from "../repository/snapshot.ts";
import { DirectoryService } from "../service/directory.ts";
import { smoke } from "./smoke.ts";

/*
 * @file このファイルは社員名簿の起動と運用コマンドを提供する、3層の組立ての入口（Composition Root）。
 *
 * Docker の entrypoint から呼ばれ、readConfig → SQLite 接続 → DirectoryRepository → DirectoryService →
 * Hono app の順に依存を作る。HTTP・業務・保存の各層が互いの初期化を始めないよう、組立てをここへ集める。
 *
 * 通常は serve で HTTP を待ち受ける。health は実 HTTP と DB の応答、inspect は全合成 tenant の件数・状態を
 * 確認する。backup / restore は停止後の保存・復元、smoke は稼働中の実 TCP 経路を検証するローカル運用用。
 *
 * 副作用は専用 data directory の SQLite、localhost へ公開する待受け、標準出力・標準エラーへの記録。
 * 停止信号では接続を閉じてから DB を閉じ、Docker の猶予内で終了する。
 */

/**
 * 停止信号を受けて HTTP の処理中接続を待ち、接続終了後に DB を閉じる。
 *
 * cmd の serve が起動後に登録する。複数の信号で二重に終了処理を始めず、
 * 5秒で待ち切れない場合は接続を閉じる。同期 SQL 自体の中断期限を保証する処理ではない。
 */
const shutdown = (server: Server, db: DatabaseSync): void => {
  let isClosing = false;
  /** 複数の停止signalでも接続とDBを一回だけ閉じる。 */
  const close = (): void => {
    if (isClosing) return;
    isClosing = true;
    // appのdrain期限5秒をComposeのstop猶予8秒より短くし、強制kill前に接続を閉じる。
    const timer = setTimeout(() => {
      server.closeAllConnections();
      process.exitCode = 1;
    }, 5000);
    // Graceful Shutdownでtimerのためだけに終了を遅らせず、接続が終わってからDBを閉じる。
    timer.unref();
    server.close((error) => {
      clearTimeout(timer);
      if (db.isOpen) db.close();
      if (error) process.exitCode = 1;
    });
  };
  process.once("SIGTERM", close);
  process.once("SIGINT", close);
};

/** Loggerのallowlist型をそのままJSONへし、氏名や例外objectを追加しない。 */
const log = (event: LogEvent): void => {
  process.stdout.write(`${JSON.stringify(event)}\n`);
};

/** Promiseを返すadapterをNodeのvoid listenerへ接続し、adapter例外時も秘密を返さない。 */
const createHttpServer = (app: ReturnType<typeof createApp>): Server => {
  // @hono/node-serverのadapterがNode IncomingMessage/ServerResponseとFetch Request/Responseを変換する。
  const listener = getRequestListener(app.fetch);
  // 16KiBはheader用の上限。別の8KiB本文制約を代替しない。小さなcookie/formに絞る教材用の暫定予算。
  return createServer({ maxHeaderSize: 16_384 }, (request, response) => {
    void listener(request, response).catch(() => {
      response.destroy();
    });
  });
};

/**
 * 設定に従って3層と実接続を組み立て、HTTP の待受けと終了処理を登録する。
 *
 * readonly では既存の data だけを使い、それ以外は専用 directory を用意する。
 * ここが接続を所有し、HTTP 起動失敗と通常の終了で閉じる。保存や入力の業務判断は各層へ渡す。
 */
const serve = (config: Config): void => {
  if (!config.readOnly) mkdirSync(config.dataDir, { recursive: true, mode: 0o700 });
  const db = openDatabase(
    config.databasePath,
    config.readOnly ? "readonly" : "readwrite",
  );
  const repository = new DirectoryRepository(db);
  const directory = new DirectoryService(repository);
  const css = readFileSync(new URL("../../assets/style.css", import.meta.url), "utf8");
  const app = createApp({ directory, origin: config.origin, log, css });
  const server = createHttpServer(app);
  // headersTimeout/requestTimeoutは受信の期限、setTimeoutはsocket無通信の期限。SQL実行のdeadlineではない。
  // 5秒とkeep-aliveの1秒はlocalhost演習で障害を早く観察する暫定予算で、本番負荷の測定値ではない。
  server.headersTimeout = 5000;
  server.requestTimeout = 5000;
  server.keepAliveTimeout = 1000;
  server.setTimeout(5000);
  shutdown(server, db);
  server.on("error", () => {
    if (db.isOpen) db.close();
    process.stderr.write("HTTPを起動できません。portと設定を確認してください。\n");
    process.exitCode = 1;
  });
  server.listen(config.port, config.host, () => {
    process.stdout.write(
      `${JSON.stringify({ level: "info", event: "ready", port: config.port })}\n`,
    );
  });
};

/** DB応答を含むHTTP healthを実際に呼び、別processだけ生きている状態を成功にしない。 */
const health = async (config: Config): Promise<void> => {
  const response = await fetch(`http://127.0.0.1:${config.port}/health`, {
    // health待ちは1.5秒とし、Composeの4秒timeoutより先に失敗を報告する。
    signal: AbortSignal.timeout(1500),
  });
  if (!response.ok || (await response.text()) !== '{"status":"ok"}')
    throw new AppError(503, "HTTPまたはDBのhealthが正常ではありません。");
};

/** ローカル運用専用。HTTPに全tenant閲覧の入口を増やさず、状態と件数だけを出す。 */
const inspect = (config: Config): void => {
  const db = openDatabase(config.databasePath, "readonly");
  try {
    const repository = new DirectoryRepository(db);
    const directory = new DirectoryService(repository);
    const tenants = ["A", "B"].map((tenantId) => {
      const actor = directory.identify(
        `${tenantId.toLowerCase()}-editor`,
        tenantId,
        "local-inspect",
      );
      const page = directory.list(actor, { archived: "all", pageSize: 50 });
      return {
        tenantId,
        total: page.total,
        rows: page.items.map(({ id, employeeNumber, status, archived, version }) => ({
          id,
          employeeNumber,
          status,
          archived,
          version,
        })),
      };
    });
    process.stdout.write(`${JSON.stringify({ schema: 1, tenants }, null, 2)}\n`);
  } finally {
    db.close();
  }
};

/** コンテナのentrypoint引数をallowlist化し、任意ファイル/SQL実行を提供しない。 */
const main = async (): Promise<void> => {
  const config = readConfig();
  const args = process.argv.slice(2);
  let mode = "serve";
  if (args.length) {
    if (args.length !== 2 || args[0] !== "-mode")
      throw new AppError(400, "-mode health/inspect/backup/restoreを指定してください。");
    mode = parseInput(
      z.enum(["health", "inspect", "backup", "restore", "smoke"]),
      args[1],
    );
  }
  if (mode === "serve") {
    serve(config);
    return;
  }
  if (mode === "health") {
    await health(config);
    return;
  }
  if (mode === "inspect") {
    inspect(config);
    return;
  }
  if (mode === "smoke") {
    await smoke(config);
    return;
  }
  if (mode === "backup") await backupDatabase(config.databasePath, config.snapshotPath);
  if (mode === "restore") await restoreDatabase(config.databasePath, config.snapshotPath);
  process.stdout.write(`${JSON.stringify({ mode, status: "ok" })}\n`);
};

try {
  await main();
} catch (error) {
  process.stderr.write(
    `${error instanceof AppError ? error.message : "起動・運用処理を完了できません。設定と保存先を確認してください。"}\n`,
  );
  process.exitCode = 1;
}
