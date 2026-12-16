import assert from "node:assert/strict";
import { resolve } from "node:path";
import test from "node:test";
import ts from "typescript";

/**
 * @file 実tsconfigと実契約を使い、型の抜け道をcompilerが拒否できることを確かめる。
 *
 * 実 tsconfig と実 TenantContext を compiler へ渡し、暗黙 any・unknown・未確認配列・readonly 等の拒否を確認する。
 * fixture は仮想 source に置き、型不正の file を通常の source tree や生成物へ残さない。
 */

/** 仮想sourceだけを追加し、生成物や不正fixtureを通常のソースへ残さず検査する。 */
const diagnose = (source) => {
  const configuration = ts.readConfigFile("tsconfig.json", ts.sys.readFile);
  assert.equal(configuration.error, undefined);
  const parsed = ts.parseJsonConfigFileContent(
    configuration.config,
    ts.sys,
    resolve("."),
  );
  assert.deepEqual(parsed.errors, []);
  const path = resolve("tests/type-safety.probe.ts");
  const host = ts.createCompilerHost(parsed.options);
  const readSource = host.getSourceFile.bind(host);
  // TypeScript Compiler APIへ実tsconfigを渡す。strict等の文字列が存在するだけでは合格にしない。
  host.getSourceFile = (file, ...args) =>
    file === path
      ? ts.createSourceFile(path, source, parsed.options.target, true)
      : readSource(file, ...args);
  const program = ts.createProgram([path], parsed.options, host);
  return ts.getPreEmitDiagnostics(program).filter((item) => item.file?.fileName === path);
};

test("compilerが暗黙any・null・配列未確認・optional・unknown・実tenant契約の変更を拒否する", () => {
  const source = [
    'import type { TenantContext } from "../src/contracts/employee.ts";',
    "export const implicit = (value) => value;",
    "export const nullable: string = undefined;",
    "const values: string[] = []; export const first: string = values[0];",
    "export const optional: { name?: string } = { name: undefined };",
    "const external: unknown = {}; export const member = external.name;",
    'export const mutate = (actor: TenantContext) => { actor.tenantId = "B"; };',
    'export const safe = (input: unknown): string => typeof input === "string" ? input : "";',
    'export const safeFirst: string = values[0] ?? "";',
  ].join("\n");
  const found = diagnose(source).map((item) => ({
    line: item.file.getLineAndCharacterOfPosition(item.start).line + 1,
    code: item.code,
  }));
  assert.deepEqual(found, [
    { line: 2, code: 7006 },
    { line: 3, code: 2322 },
    { line: 4, code: 2322 },
    { line: 5, code: 2375 },
    { line: 6, code: 18046 },
    { line: 7, code: 2540 },
  ]);
});
