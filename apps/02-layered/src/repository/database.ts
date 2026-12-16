import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
import { AppError } from "../contracts/errors.ts";

/*
 * @file このファイルは SQLite の接続・migration・合成 seed と、同期 transaction の境界を担当する。
 *
 * cmd/directory が openDatabase を呼び、接続を具体 repository へ渡す。HTTP と service には依存しない。
 * module 読込時には固定 migration を読むが、DB の作成・変更は openDatabase から行う。
 *
 * 書込可能な起動では新規 schema を適用し、版と digest を照合して冪等 seed を入れる。readonly では
 * 既存 schema の検査だけを行い、seed しない。既存の社員編集を起動のたびに上書きしない。
 *
 * 採番と INSERT の transaction は同じ同期 callback に閉じる。SQL 例外は安全な 503 へ変換し、
 * path・SQL・入力値を上位の応答へ流さない。接続を閉じる責任は呼出元が持つ。
 */

/** 変更済みmigrationを既存DBへ黙って適用しないための版とdigest。 */
export const migrationSql = readFileSync(
  new URL("./migrations/0001_directory.sql", import.meta.url),
  "utf8",
);
// migrationの取り違えを検出するだけで、配布元の信頼性を証明する署名として使わない。
export const migrationDigest = createHash("sha256").update(migrationSql).digest("hex");

/**
 * 同期 callback の操作を1つの即時 transaction に閉じる。
 *
 * 採番・INSERT や seed の一部だけを残さないよう、成功時だけ確定し例外時は取り消す。
 * callback は同期処理を渡す契約で、await をまたぐ処理には使わない。
 */
export const transaction = <T>(db: DatabaseSync, run: () => T): T => {
  // BEGIN IMMEDIATEは採番の読取前にwrite transactionを確保し、MAX+1とINSERTを不可分にする。
  // execは固定DDL/Txだけに使い、外部の値はprepareしたstatementへbindする。
  db.exec("BEGIN IMMEDIATE");
  try {
    const value = run();
    db.exec("COMMIT");
    return value;
  } catch (error) {
    if (db.isTransaction) db.exec("ROLLBACK");
    throw error;
  }
};

/** 公開する失敗を固定し、SQLiteのSQL/パス/入力をmessageへ出さない。 */
export const storeOperation = <T>(run: () => T): T => {
  try {
    return run();
  } catch (error) {
    if (error instanceof AppError) throw error;
    throw new AppError(503, "保存先を利用できません。状態を確認して再実行してください。");
  }
};

/** schemaの版とdigestを照合し、snapshotや古いartifactの取り違えを止める。 */
export const verifySchema = (db: DatabaseSync): void => {
  const record = db.prepare("SELECT digest FROM schema_migrations WHERE version=1").get();
  if (
    record?.digest !== migrationDigest ||
    db.prepare("PRAGMA user_version").get()?.user_version !== 1
  ) {
    throw new AppError(503, "保存先のschemaがこの教材と一致しません。");
  }
};

/** 会社/利用者/所属を固定し、同じIDのA/B社員とB専用IDを再現する。 */
const seed = (db: DatabaseSync): void =>
  transaction(db, () => {
    const tenant = db.prepare("INSERT OR IGNORE INTO tenants VALUES (?, ?)");
    const user = db.prepare("INSERT OR IGNORE INTO users VALUES (?, ?)");
    const membership = db.prepare("INSERT OR IGNORE INTO memberships VALUES (?, ?, ?)");
    for (const id of ["A", "B"]) {
      tenant.run(id, `合成会社${id}`);
      for (const role of ["editor", "viewer"]) {
        const userId = `${id.toLowerCase()}-${role}`;
        user.run(userId, `会社${id} ${role}`);
        membership.run(userId, id, role);
      }
    }
    const insert = db.prepare(
      "INSERT OR IGNORE INTO employees (tenant_id,local_id,employee_number,name,department,status) VALUES (?,?,?,?,?,?)",
    );
    insert.run("A", 1, "A001", "合成社員A", "開発", "active");
    insert.run("A", 2, "A002", "退職済みA", "営業", "retired");
    for (let id = 3; id <= 24; id += 1)
      insert.run(
        "A",
        id,
        `A${String(id).padStart(3, "0")}`,
        `合成社員A${String(id).padStart(2, "0")}`,
        "総務",
        "active",
      );
    insert.run("B", 1, "B001", "合成社員B", "財務", "active");
    insert.run("B", 900, "B900", "B専用の社員", "営業", "active");
  });

/**
 * schema を照合した SQLite 接続を返し、書込可能な起動だけ migration / seed を行う。
 *
 * readonly では既存 DB だけを検査する。接続設定や初期化に失敗したら接続を閉じて503を返す。
 * 正常に返した接続の Close は cmd または試験の呼出元が担当する。
 */
export const openDatabase = (
  path: string,
  mode: "readwrite" | "readonly" = "readwrite",
): DatabaseSync =>
  storeOperation(() => {
    // 小さな教材に同期SQLiteを選んだため、SQL中はHTTPのevent loopも待つ。大規模処理の構成へ転用しない。
    const db = new DatabaseSync(path, { readOnly: mode === "readonly" });
    try {
      // foreign_keysは接続ごとに有効化。busy_timeout=1000はlock待ちの1秒上限で、SQL全体のdeadlineではない。
      // 1秒は演習で競合を早く観察する暫定予算であり、本番負荷測定から決めた値ではない。
      db.exec("PRAGMA foreign_keys=ON; PRAGMA busy_timeout=1000;");
      if (mode === "readwrite") {
        if (db.prepare("PRAGMA user_version").get()?.user_version === 0) {
          transaction(db, () => {
            db.exec(migrationSql);
            db.prepare("INSERT INTO schema_migrations VALUES (1, ?)").run(
              migrationDigest,
            );
          });
        }
        verifySchema(db);
        seed(db);
      } else verifySchema(db);
      return db;
    } catch (error) {
      db.close();
      throw error;
    }
  });
