import type { DatabaseSync, SQLInputValue } from "node:sqlite";
import {
  contextSchema,
  employeeRowSchema,
  type CreateEmployee,
  type Employee,
  type EmployeePage,
  type ListQuery,
  type TenantContext,
} from "../contracts/employee.ts";
import { AppError } from "../contracts/errors.ts";
import { storeOperation, transaction } from "./database.ts";

/*
 * @file このファイルは社員の検索・保存 SQL と、tenant / membership の保存境界を担当する。
 *
 * DirectoryService が具体 repository を呼び、cmd が作った1つの実 SQLite 接続を使う。HTTP は参照せず、
 * service が検証した入力を受け取るが、主体の型・membership・write 権限は保存層でも確認する。
 *
 * 社員は tenant_id と local_id の組で特定する。件数・検索・ページ・詳細・保存の条件に tenant を含め、
 * 同じ local ID の他社データを混ぜない。DTO へ必要な列だけを戻す。
 *
 * 新規登録は番号確認と採番を同じ transaction に置く。更新は1つの条件付き SQL で version を進め、
 * 0行なら競合として返す。HTTP status の描画や退職の業務ルールは service / presentation に任せる。
 */

const projection =
  "local_id AS id,employee_number AS employeeNumber,name,department,status,archived,version";

/** 全検索の先頭にtenant条件を置き、入力はSQL値としてbindする。 */
const filter = (actor: TenantContext, query: ListQuery) => {
  const clauses = ["tenant_id=?"];
  const values: SQLInputValue[] = [actor.tenantId];
  if (query.name) {
    // SQLite instrは文字列の位置を返すため、LIKEの%や_をwildcardにせず部分一致を扱える。
    clauses.push("instr(name,?)>0");
    values.push(query.name);
  }
  if (query.department) {
    clauses.push("department=?");
    values.push(query.department);
  }
  if (query.status !== "all") {
    clauses.push("status=?");
    values.push(query.status);
  }
  if (query.archived !== "all") {
    clauses.push("archived=?");
    values.push(query.archived === "only" ? 1 : 0);
  }
  return { where: clauses.join(" AND "), values };
};

/** 業務policyはserviceに置き、この層では帰属・制約・保存の原子性を強制する。 */
export class DirectoryRepository {
  private readonly db: DatabaseSync;

  /** 全操作が同じ実接続を使うことを明示し、HTTPには接続を渡さない。 */
  constructor(db: DatabaseSync) {
    this.db = db;
  }

  /** 有効なcontextとDBのmembershipを照合し、内部からのrole偽造も拒否する。 */
  private authorize(actor: TenantContext, capability: "read" | "write"): void {
    if (!contextSchema.safeParse(actor).success)
      throw new AppError(401, "学習用の利用者を選択してください。");
    const membership = this.db
      .prepare("SELECT role FROM memberships WHERE user_id=? AND tenant_id=?")
      .get(actor.userId, actor.tenantId);
    if (
      !membership ||
      membership.role !== actor.role ||
      (capability === "write" && actor.role !== "editor")
    )
      throw new AppError(403, "この操作を行う権限がありません。");
  }

  /** クライアントのroleを使わず、fixtureの所属先からcontextを生成する。 */
  identify(userId: string, tenantId: string, requestId: string): TenantContext {
    return storeOperation(() => {
      const row = this.db
        .prepare("SELECT role FROM memberships WHERE user_id=? AND tenant_id=?")
        .get(userId, tenantId);
      if (!row) throw new AppError(403, "選択した利用者はこの会社に所属していません。");
      return contextSchema.parse({ userId, tenantId, role: row.role, requestId });
    });
  }

  /** 同じlocal IDでもtenantが違えば見えない。存在の有無を上位で404へ変換する。 */
  get(actor: TenantContext, id: number): Employee | undefined {
    return storeOperation(() => {
      this.authorize(actor, "read");
      const row = this.db
        .prepare(`SELECT ${projection} FROM employees WHERE tenant_id=? AND local_id=?`)
        .get(actor.tenantId, id);
      return row ? employeeRowSchema.parse(row) : undefined;
    });
  }

  /** 件数・行・ページ情報に同一のtenant/filter条件を使う。sortは固定SQLだけを選ぶ。 */
  list(actor: TenantContext, query: ListQuery): EmployeePage {
    return storeOperation(() => {
      this.authorize(actor, "read");
      const { where, values } = filter(actor, query);
      const total = Number(
        this.db
          .prepare(`SELECT COUNT(*) AS total FROM employees WHERE ${where}`)
          .get(...values)?.total,
      );
      // ORDER BYの識別子は値bindできないため固定SQLの二択。local_idを末尾に置き同名でも順序を確定する。
      const order =
        query.sort === "department" ? "department,name,local_id" : "name,local_id";
      const offset = (query.page - 1) * query.pageSize;
      const rows = this.db
        .prepare(
          `SELECT ${projection} FROM employees WHERE ${where} ORDER BY ${order} LIMIT ? OFFSET ?`,
        )
        .all(...values, query.pageSize, offset);
      return {
        items: rows.map((row) => employeeRowSchema.parse(row)),
        total,
        page: query.page,
        pageSize: query.pageSize,
        hasNext: offset + rows.length < total,
      };
    });
  }

  /** 採番とINSERTを同じTxに閉じ、番号重複と書込失敗時に部分状態を残さない。 */
  create(actor: TenantContext, input: CreateEmployee): Employee {
    return storeOperation(() =>
      transaction(this.db, () => {
        this.authorize(actor, "write");
        if (
          this.db
            .prepare("SELECT 1 FROM employees WHERE tenant_id=? AND employee_number=?")
            .get(actor.tenantId, input.employeeNumber)
        )
          throw new AppError(409, "社員番号は既に使われています。");
        const id = Number(
          this.db
            .prepare(
              "SELECT COALESCE(MAX(local_id),0)+1 AS next FROM employees WHERE tenant_id=?",
            )
            .get(actor.tenantId)?.next,
        );
        const row = this.db
          .prepare(
            `INSERT INTO employees (tenant_id,local_id,employee_number,name,department,status) VALUES (?,?,?,?,?,'active') RETURNING ${projection}`,
          )
          .get(actor.tenantId, id, input.employeeNumber, input.name, input.department);
        return employeeRowSchema.parse(row);
      }),
    );
  }

  /**
   * 読取時の version / 状態に一致する自社の1行だけを更新する。
   *
   * tenant / ID / version / 状態を WHERE に含め、0行なら409を返す。社員番号と tenant は変更しない。
   * service の確認後に別接続の更新が確定しても、その値を黙って上書きしない。
   */
  save(actor: TenantContext, before: Employee, next: Employee): Employee {
    return storeOperation(() => {
      this.authorize(actor, "write");
      const row = this.db
        .prepare(
          `UPDATE employees SET name=?,department=?,status=?,archived=?,version=version+1 WHERE tenant_id=? AND local_id=? AND version=? AND status=? AND archived=? RETURNING ${projection}`,
        )
        .get(
          next.name,
          next.department,
          next.status,
          next.archived ? 1 : 0,
          actor.tenantId,
          before.id,
          before.version,
          before.status,
          before.archived ? 1 : 0,
        );
      // 楽観的排他制御（optimistic locking）: WHERE一致とversion加算は単一UPDATE内。
      // RETURNINGをgetしてundefinedなら更新0行であり、先に読んだ値を使って成功と判断しない。
      if (!row)
        throw new AppError(409, "別の更新と競合しました。再読込して確認してください。");
      return employeeRowSchema.parse(row);
    });
  }

  /** process生存だけでなく、接続からSQLiteが応答することを確かめる。 */
  health(): void {
    storeOperation(() => this.db.prepare("SELECT 1").get());
  }
}
