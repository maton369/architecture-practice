import { randomUUID } from "node:crypto";
import { existsSync, lstatSync, renameSync, rmSync } from "node:fs";
import { resolve } from "node:path";
import { backup, DatabaseSync } from "node:sqlite";
import { AppError } from "../contracts/errors.ts";
import { verifySchema } from "./database.ts";

/*
 * @file このファイルは停止後の SQLite snapshot の作成と、検証後だけの DB 置換を担当する。
 *
 * cmd/directory の backup / restore から呼ばれるローカル運用用で、HTTP 経由では公開しない。
 * app の停止確認と固定した専用 path の選択は launcher / Config が行う。
 *
 * 通常 file と schema・整合性・合成 membership を確認し、読み取り専用の元 DB から一時 DB を作る。
 * コピー後の検査を通った場合だけ同じ directory 内で置換し、不正 snapshot やコピー失敗で既存 DB を壊さない。
 * 接続と一時 file は処理内で片付ける。検査はこの教材との照合で、任意の実データの安全性の証明ではない。
 */

/** symlinkやdirectoryをDBとして扱わず、指定外の保存先を上書きしない。 */
const requireRegularFile = (path: string): void => {
  const stat = lstatSync(path);
  if (!stat.isFile() || stat.isSymbolicLink())
    throw new AppError(503, "通常のSQLiteファイルを指定してください。");
};

/** SQLite自身の整合性とschema、固定した合成所属を照合する。実データの安全性は証明しない。 */
const validateSnapshot = (db: DatabaseSync): void => {
  verifySchema(db);
  const integrity = db.prepare("PRAGMA integrity_check").all();
  if (
    integrity.length !== 1 ||
    integrity[0]?.integrity_check !== "ok" ||
    db.prepare("PRAGMA foreign_key_check").all().length
  )
    throw new AppError(503, "snapshotの整合性を確認できません。");
  const members = db
    .prepare("SELECT user_id,tenant_id,role FROM memberships ORDER BY user_id")
    .all();
  const expected = [
    { user_id: "a-editor", tenant_id: "A", role: "editor" },
    { user_id: "a-viewer", tenant_id: "A", role: "viewer" },
    { user_id: "b-editor", tenant_id: "B", role: "editor" },
    { user_id: "b-viewer", tenant_id: "B", role: "viewer" },
  ];
  if (JSON.stringify(members) !== JSON.stringify(expected))
    throw new AppError(503, "合成fixtureの所属構成が一致しません。");
};

/**
 * 読取専用の元 DB から検証済みの一時 DB を作り、完成後だけ宛先を置換する。
 *
 * 同一 path・元 DB の非通常 file・異 schema・破損は置換前に拒否する。接続と一時 file はここで片付ける。
 * 呼出元は app を停止済みにし、稼働中 DB との取り合いをこの関数へ持ち込まない。
 */
const copyDatabase = async (sourcePath: string, targetPath: string): Promise<void> => {
  // 検証前に既存DBを壊さないため、同じdirectory内の一時fileを使う。
  const temporary = `${targetPath}.${randomUUID()}.tmp`;
  try {
    if (resolve(sourcePath) === resolve(targetPath))
      throw new AppError(503, "元と宛先を同じにできません。");
    requireRegularFile(sourcePath);
    if (existsSync(targetPath)) requireRegularFile(targetPath);
    const source = new DatabaseSync(sourcePath, { readOnly: true });
    try {
      validateSnapshot(source);
      // DB fileの単純copyで整合性を失わないようにし、launcherの停止条件でも復元との競合を避ける。
      await backup(source, temporary);
      const copied = new DatabaseSync(temporary, { readOnly: true });
      try {
        validateSnapshot(copied);
      } finally {
        copied.close();
      }
      // Linuxコンテナの同一filesystem内renameで、検証済みの完全なfileへ原子的に置換する。
      renameSync(temporary, targetPath);
    } finally {
      source.close();
    }
  } catch (error) {
    if (error instanceof AppError) throw error;
    throw new AppError(
      503,
      "snapshotの作成・復元に失敗しました。元のDBは保持しています。",
    );
  } finally {
    if (existsSync(temporary)) rmSync(temporary);
  }
};

/** launcherがapp停止を確認した後に呼ぶ。書込先は教材専用のsnapshotだけ。 */
export const backupDatabase = async (path: string, snapshot: string): Promise<void> => {
  await copyDatabase(path, snapshot);
};

/** schemaと整合性が確認できない入力では現行DBを一byteも置き換えない。 */
export const restoreDatabase = async (path: string, snapshot: string): Promise<void> => {
  await copyDatabase(snapshot, path);
};
