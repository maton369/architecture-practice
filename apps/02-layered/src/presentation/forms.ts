import { AppError } from "../contracts/errors.ts";
import { createSchema, type CreateEmployee } from "../contracts/employee.ts";

/*
 * @file このファイルは HTTP query / form の文字列を厳密に読み、service に渡す辞書を作る。
 *
 * app.ts が query を parseEncoded、本文 byte を parseBody に渡す。ここでは文字表現と重複 key を確認し、
 * どの業務項目が許されるか・権限があるかは contracts / service に任せる。
 *
 * 不正 UTF-8 や percent encoding を黙って補正せず400にし、同名項目の採用値が層ごとに変わることを防ぐ。
 * 登録の失敗はregistrationDraftで有効な許可項目だけを表示へ戻す。全文や未知キーは反射しない。
 * DB・session・外部通信は使わない。
 */

/** 登録を再試行するための表示値。tenant・role・CSRF等は保持対象へ含めない。 */
export type EmployeeDraft = Readonly<CreateEmployee>;

/** 有効な許可項目だけを復帰用に残し、不正値や未知の入力をHTMLへ反射しない。 */
export const registrationDraft = (fields: Record<string, string>): EmployeeDraft => {
  // 業務schemaの各fieldを再利用するのは表示の復帰用。保存の検証・認可はserviceで必ず再実行する。
  const number = createSchema.shape.employeeNumber.safeParse(fields.employeeNumber);
  const name = createSchema.shape.name.safeParse(fields.name);
  const department = createSchema.shape.department.safeParse(fields.department);
  return {
    employeeNumber: number.success ? number.data : "",
    name: name.success ? name.data : "",
    department: department.success ? department.data : "",
  };
};

/** decodeURIComponentの例外を、入力を含めない400へ変換する。 */
const decode = (value: string): string => {
  try {
    // 同じ入力を層ごとに別解釈しないよう、不正なpercent encoding/UTF-8は補正せず拒否する。
    return decodeURIComponent(value.replace(/\+/gu, " "));
  } catch {
    throw new AppError(400, "文字の形式が正しくありません。");
  }
};

/** null prototypeと重複拒否で、特殊なkeyやHTTP層ごとの値選択の違いを避ける。 */
export const parseEncoded = (text: string): Record<string, string> => {
  if (text.length > 8192) throw new AppError(400, "指定条件が長すぎます。");
  // __proto__等を入力keyからprototypeの操作へ変えないよう、継承propertyのない辞書へ格納する。
  const fields = Object.create(null) as Record<string, string>;
  for (const item of text.split("&")) {
    if (!item) continue;
    const separator = item.indexOf("=");
    const key = decode(separator < 0 ? item : item.slice(0, separator));
    const value = decode(separator < 0 ? "" : item.slice(separator + 1));
    if (Object.hasOwn(fields, key))
      throw new AppError(400, "同じ項目を複数回指定できません。");
    fields[key] = value;
  }
  return fields;
};

/**
 * 本文 byte を補正せず UTF-8 として確認し、form の項目へ分解する。
 *
 * Hono の本文 byte 上限を通った値を受け取る。不正文字・重複項目は400にし、
 * CSRF や業務 schema の検査は呼出元に残す。query と本文で項目の解釈を分けない。
 */
export const parseBody = (bytes: ArrayBuffer): Record<string, string> => {
  let text: string;
  try {
    // 不正byteの置換で検証対象が変わらないように拒否し、percent encoding内だけの検証で済ませない。
    text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw new AppError(400, "本文の文字コードが正しくありません。");
  }
  return parseEncoded(text);
};
