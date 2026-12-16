import {
  actionSchema,
  contextSchema,
  createSchema,
  parseInput,
  positiveInteger,
  querySchema,
  transitionSchema,
  updateSchema,
  type Action,
  type Employee,
  type EmployeePage,
  type TenantContext,
} from "../contracts/employee.ts";
import { AppError } from "../contracts/errors.ts";
import type { DirectoryRepository } from "../repository/directory.ts";

/*
 * @file このファイルは社員 CRUD・状態遷移・version の業務判断を担当し、Hono handler から呼ばれる。
 *
 * cmd が渡した具体 DirectoryRepository を使う、閉じた presentation → service → repository の中間層。
 * HTTP や SQL を扱わず、共有 contracts で入力を検証して、誰が何を変更できるかをここで決める。
 *
 * 更新は editor・現在の状態・読取時の version を確認して save に渡す。保存 SQL も元の version / 状態を条件にし、
 * 確認後に別更新が割り込んでも上書きしない。退職と論理削除、復職と削除取消しを別の操作として扱う。
 *
 * tenant の帰属と membership の最終照合・保存の原子性は repository が担当する。ここでの事前確認だけを
 * 唯一の認可や排他の仕組みにはしない。
 */

const transitions = {
  retire: { from: "active", archived: false, to: "retired", nextArchived: false },
  reinstate: { from: "retired", archived: false, to: "active", nextArchived: false },
  archive: { from: "retired", archived: false, to: "retired", nextArchived: true },
  restore: { from: "retired", archived: true, to: "retired", nextArchived: false },
} as const;

/** HTTP以外の呼出しも同じeditor条件を満たす必要がある。 */
const requireEditor = (actor: TenantContext): void => {
  if (!contextSchema.safeParse(actor).success)
    throw new AppError(401, "学習用の利用者を選択してください。");
  if (actor.role !== "editor") throw new AppError(403, "閲覧者は変更できません。");
};

/** 画面で読んだversionを要求し、再送を暗黙の成功にしない。 */
const requireVersion = (employee: Employee, version: number): void => {
  if (employee.version !== version)
    throw new AppError(409, "古い画面からの更新です。再読込して確認してください。");
};

/** 状態遷移は表で一意に決め、復元を復職へ読み替えない。 */
const applyAction = (employee: Employee, action: Action): Employee => {
  const rule = transitions[action];
  if (employee.status !== rule.from || employee.archived !== rule.archived)
    throw new AppError(409, "現在の状態ではこの操作はできません。");
  return { ...employee, status: rule.to, archived: rule.nextArchived };
};

/** 01との比較に使う閉じた3層。DB interface/汎用DIを挟まず具体repositoryへ依存する。 */
export class DirectoryService {
  private readonly repository: DirectoryRepository;

  /** repositoryを一つだけ受け取り、HTTPやSQLの詳細はこの層へ渡さない。 */
  constructor(repository: DirectoryRepository) {
    this.repository = repository;
  }

  /** fixture切替ではサーバー側の所属とroleだけを採用する。 */
  identify(userId: string, tenantId: string, requestId: string): TenantContext {
    return this.repository.identify(userId, tenantId, requestId);
  }

  /**
   * actor が属する会社の社員だけを取得する。
   *
   * 不正 ID は400、他社専用 ID と不存在は同じ404にする。他社の存在を応答から区別させない。
   * 取得時にも repository の membership 照合を通す。
   */
  get(actor: TenantContext, id: unknown): Employee {
    const found = this.repository.get(actor, parseInput(positiveInteger, id));
    if (!found) throw new AppError(404, "対象の社員が見つかりません。");
    return found;
  }

  /** queryの解釈をここに集め、HTTPが変わっても同じ検索契約を保つ。 */
  list(actor: TenantContext, input: unknown): EmployeePage {
    return this.repository.list(actor, parseInput(querySchema, input));
  }

  /** 全入力を検証した後で、自社の新規社員を作る。tenant/roleの上書き入力は受け付けない。 */
  create(actor: TenantContext, input: unknown): Employee {
    requireEditor(actor);
    return this.repository.create(actor, parseInput(createSchema, input));
  }

  /**
   * editor の更新入力を検証し、現在の社員へ許可された変更だけを保存する。
   *
   * 退職者は氏名だけ訂正でき、削除中は先に復元する。古い version や禁止状態は409で拒否し、
   * 保存する tenant・社員番号・状態を入力で上書きしない。事前確認後の競合は保存 SQL でも検出する。
   */
  update(actor: TenantContext, id: unknown, input: unknown): Employee {
    requireEditor(actor);
    const command = parseInput(updateSchema, input);
    const before = this.get(actor, id);
    requireVersion(before, command.version);
    if (
      before.archived ||
      (before.status === "retired" && before.department !== command.department)
    )
      throw new AppError(409, "退職済みの部署変更や削除中の編集はできません。");
    return this.repository.save(actor, before, {
      ...before,
      name: command.name,
      department: command.department,
    });
  }

  /**
   * version と状態遷移の契約を満たす1回の操作だけを保存する。
   *
   * 削除・復元には明示確認が必要。同状態への再送も409にし、復元を復職へ読み替えない。
   * 失敗時は save に進まず、保存時の競合でも成功応答を返さない。
   */
  transition(
    actor: TenantContext,
    id: unknown,
    actionInput: unknown,
    input: unknown,
  ): Employee {
    requireEditor(actor);
    const action = parseInput(actionSchema, actionInput);
    const command = parseInput(transitionSchema, input);
    const before = this.get(actor, id);
    requireVersion(before, command.version);
    if ((action === "archive" || action === "restore") && command.confirm !== "yes")
      throw new AppError(400, "削除・復元の確認を選択してください。");
    return this.repository.save(actor, before, applyAction(before, action));
  }

  /** health判定でもDBの応答を確認し、生存だけの成功にしない。 */
  health(): void {
    this.repository.health();
  }
}
