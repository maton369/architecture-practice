import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import type { DatabaseSync } from "node:sqlite";
import type { ListQuery, TenantContext } from "../src/contracts/employee.ts";
import { openDatabase } from "../src/repository/database.ts";
import { DirectoryRepository } from "../src/repository/directory.ts";
import { DirectoryService } from "../src/service/directory.ts";

/*
 * @file 試験ごとの実SQLiteを分離し、失敗時もfileと接続を必ず撤収する。
 *
 * callback 内の操作を終えたら接続と一時 directory を片付ける。使うのは合成の A/B editor と viewer。
 * 稼働 app の volume や外部 service を使わず、service / repository を実 SQLite へ接続して組み立てる。
 */

/** A社の合成editor。requestIdは追跡用で認可の根拠にはしない。 */
export const actorA: TenantContext = {
  tenantId: "A",
  userId: "a-editor",
  role: "editor",
  requestId: "test-a",
};
/** B社の合成editor。同じlocal IDのデータをAと共有しない。 */
export const actorB: TenantContext = {
  tenantId: "B",
  userId: "b-editor",
  role: "editor",
  requestId: "test-b",
};
/** 自社readだけを許された合成主体。 */
export const viewerA: TenantContext = {
  tenantId: "A",
  userId: "a-viewer",
  role: "viewer",
  requestId: "test-viewer",
};
/** tenant条件とは独立に指定する既定の一覧条件。 */
export const baseQuery: ListQuery = {
  name: "",
  department: "",
  status: "all",
  archived: "hide",
  sort: "name",
  page: 1,
  pageSize: 20,
};

/** 試験用の実接続・3層の下2層と保存先をまとめる。 */
export interface Fixture {
  db: DatabaseSync;
  path: string;
  repository: DirectoryRepository;
  directory: DirectoryService;
}

/** callbackが成功しても失敗しても、当該試験の接続と合成データだけを削除する。 */
export const withDirectory = async (
  run: (fixture: Fixture) => unknown,
): Promise<void> => {
  const folder = mkdtempSync(join(tmpdir(), "directory-test-"));
  const path = join(folder, "directory.sqlite");
  const db = openDatabase(path);
  const repository = new DirectoryRepository(db);
  try {
    await run({ db, path, repository, directory: new DirectoryService(repository) });
  } finally {
    if (db.isOpen) db.close();
    rmSync(folder, { recursive: true });
  }
};
