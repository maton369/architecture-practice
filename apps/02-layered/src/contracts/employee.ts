import { z } from "zod";
import { AppError } from "./errors.ts";

/*
 * @file このファイルは presentation・service・repository が共有する社員の型と実行時 schema を定める。
 *
 * HTTP の query / form は unknown として service へ渡り、parseInput と Zod の schema で業務入力へ変わる。
 * 保存結果も employeeRowSchema で DTO に変換する。TypeScript の型だけで外部入力が安全になるとは扱わない。
 *
 * TenantContext は session と DB membership から得る主体を運ぶための契約で、入力 form から作らない。
 * DTO は画面に必要な社員項目だけを返し、tenant・権限・session token を含めない。I/O と業務状態の判断は持たない。
 */

/** 不正なUTF-16と制御文字をtrim前に拒否する。氏名長の契約はcode point数で、grapheme数ではない。 */
const label = (maximum: number) =>
  z
    .string()
    .refine((value) => value.isWellFormed() && !/\p{Cc}/u.test(value))
    .transform((value) => value.trim())
    .refine(
      (value) => Array.from(value).length >= 1 && Array.from(value).length <= maximum,
    );

/** version・IDには安全な正整数だけを使い、指数・小数・空値を拒否する。 */
export const positiveInteger = z
  .union([
    z.number(),
    z
      .string()
      .regex(/^[1-9]\d*$/u)
      .transform(Number),
  ])
  .pipe(z.number().int().min(1).max(Number.MAX_SAFE_INTEGER));

/** membershipで照合する合成主体。requestIdは追跡専用で権限ではない。 */
export const contextSchema = z.strictObject({
  tenantId: z.enum(["A", "B"]),
  userId: z.string().min(1).max(40),
  role: z.enum(["editor", "viewer"]),
  requestId: z.string().min(1).max(100),
});
/** 上位から下位へ不変の値として渡す主体。SQLでmembershipも再照合する。 */
export type TenantContext = Readonly<z.infer<typeof contextSchema>>;

/** 画面に必要な自社社員の項目だけ。tenantやsession値は含めない。 */
export const employeeSchema = z.strictObject({
  id: positiveInteger,
  employeeNumber: z.string(),
  name: z.string(),
  department: z.string(),
  status: z.enum(["active", "retired"]),
  archived: z.boolean(),
  version: positiveInteger,
});
/** DTOの型は実行時schemaと同じ定義から得る。 */
export type Employee = Readonly<z.infer<typeof employeeSchema>>;
/** SQLiteの0/1をbooleanへ変換し、壊れた永続値も検出する。 */
export const employeeRowSchema = employeeSchema.extend({
  archived: z.union([z.literal(0), z.literal(1)]).transform((value) => value === 1),
});

/** 登録後に変更できない番号を含む新規入力。未知キーは受け付けない。 */
// Zod 4 strictObjectは未知キーを拒否し、tenant/role等の入力追加を黙って採用しない。
export const createSchema = z.strictObject({
  employeeNumber: label(20).pipe(z.string().regex(/^[A-Za-z0-9-]+$/u)),
  name: label(100),
  department: label(80),
});
/** repositoryへの登録値はserviceで検証済みのものに限定する。 */
export type CreateEmployee = z.infer<typeof createSchema>;
/** 更新ではtenant・社員番号を受け付けず、読取時のversionを必須にする。 */
export const updateSchema = z.strictObject({
  name: label(100),
  department: label(80),
  version: positiveInteger,
});
/** 状態変更は決められた4種類だけを提供する。 */
export const actionSchema = z.enum(["retire", "reinstate", "archive", "restore"]);
/** 退職/再在籍と論理削除/復元を区別する操作。 */
export type Action = z.infer<typeof actionSchema>;
/** archive/restoreの確認値はserviceで必須化する。 */
export const transitionSchema = z.strictObject({
  version: positiveInteger,
  confirm: z.literal("yes").optional(),
});

/** 空の検索条件も許し、文字数と文字の整合性は登録入力と揃える。 */
const searchLabel = (maximum: number) =>
  z.union([z.literal(""), label(maximum)]).default("");
/** SQLの動的部分をallowlistとbounded pageに制限する。 */
// 20件/最大50件・page1000は小さな演習の走査量を抑える暫定予算。実測した本番capacityではない。
export const querySchema = z.strictObject({
  name: searchLabel(100),
  department: searchLabel(80),
  status: z.enum(["all", "active", "retired"]).default("all"),
  archived: z.enum(["hide", "only", "all"]).default("hide"),
  sort: z.enum(["name", "department"]).default("name"),
  page: positiveInteger.pipe(z.number().max(1000)).default(1),
  pageSize: positiveInteger.pipe(z.number().max(50)).default(20),
});
/** queryの解釈をHTTP層に分散させず、この型でrepositoryへ渡す。 */
export type ListQuery = Readonly<z.infer<typeof querySchema>>;
/** 件数とページ情報も現在のtenantだけを対象にする。 */
export interface EmployeePage {
  items: Employee[];
  total: number;
  page: number;
  pageSize: number;
  hasNext: boolean;
}

/** Zodの詳細に入力値を載せず、UIへ返せる固定の400へ変換する。 */
export const parseInput = <T>(schema: z.ZodType<T>, input: unknown): T => {
  // safeParseは例外ではなくsuccessで成否を返す。詳細issues/入力をUIへ流さず固定エラーへ変換する。
  const result = schema.safeParse(input);
  if (!result.success)
    throw new AppError(400, "入力内容・文字数・指定条件を確認してください。");
  return result.data;
};
