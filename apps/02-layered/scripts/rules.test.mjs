import assert from "node:assert/strict";
import test from "node:test";
import { ESLint, Linter } from "eslint";
import parser from "@typescript-eslint/parser";
import { rules } from "./rules.mjs";

/**
 * @file 規約が欠落コメントや層の飛越しを検出することを独立fixtureで確かめる。
 *
 * 独自 rule の fixture と実 ESLint 設定を使う拒否試験を分け、欠落・逆依存・TSDoc・unsafe / Promise を確認する。
 * 試験の診断は tool 設定の検出力の証拠で、コメントの意味や本人の理解の合格には使わない。
 */

/** 実際のESLintとTypeScript parserで、独自ルールの診断だけを取得する。 */
const inspect = (code, filename = "src/service/example.ts") => {
  const linter = new Linter();
  return linter.verify(
    code,
    [
      {
        files: ["**/*.ts"],
        languageOptions: { parser },
        plugins: { project: { rules } },
        rules: { "project/documentation": "error", "project/layers": "error" },
      },
    ],
    { filename },
  );
};

test("日本語のmodule概要と関数契約があれば文書検査を通る", () => {
  assert.deepEqual(
    inspect(
      "/** @file 検査対象。 */\n/** 不変条件を保って値を返す。 */\nexport const run = () => 1;",
    ),
    [],
  );
});

test("module概要とprivate関数の契約がなければ検出する", () => {
  assert.equal(inspect("const missing = () => 1;").length, 2);
});

test("exportやclass methodやtypeのコメント欠落を検出する", () => {
  const errors = inspect(
    "/** @file 検査対象。 */\nexport type Missing = string;\n/** 状態を持つ。 */\nexport class A { run() {} }",
  );
  assert.equal(errors.length, 2);
});

test("presentationがrepositoryを飛び越して呼ぶimportを拒否する", () => {
  const errors = inspect(
    "/** @file 検査対象。 */\nimport { repository } from '../repository/directory.ts';",
    "src/presentation/app.ts",
  );
  assert.equal(errors.length, 1);
});

test("serviceから具体repositoryへの正規の依存は許可する", () => {
  assert.deepEqual(
    inspect(
      "/** @file 検査対象。 */\nimport { repository } from '../repository/directory.ts';",
    ),
    [],
  );
});

test("repositoryの逆依存とpresentationの直接SQLite利用を拒否する", () => {
  for (const [filename, specifier] of [
    ["src/repository/dir.ts", "../service/directory.ts"],
    ["src/presentation/app.ts", "node:sqlite"],
  ]) {
    assert.equal(
      inspect(`/** @file 検査対象。 */\nimport x from '${specifier}';`, filename).length,
      1,
    );
  }
});

await test("実際のESLint設定でもコメント欠落とdefault exportを見逃さない", async () => {
  const eslint = new ESLint();
  const results = await eslint.lintText(
    "export default function missing() { return 1; }",
    { filePath: "tests/http.test.ts" },
  );
  const messages = results.flatMap((result) => result.messages);
  assert.ok(messages.some((message) => message.ruleId === "project/documentation"));
  assert.ok(messages.some((message) => message.ruleId === "no-restricted-syntax"));
});

await test("実際のESLint設定でTSDocの未知タグとparam書式違反を拒否する", async () => {
  const eslint = new ESLint();
  const results = await eslint.lintText(
    "/* @file 検査対象。 */\n/** 契約を検査する。\n * @unknownTag 未定義タグ。\n * @param value 区切りがない。\n */\nexport const probe = (value: string): string => value;",
    { filePath: "tests/http.test.ts" },
  );
  const errors = results.flatMap((result) => result.messages);
  const syntaxErrors = errors.filter((error) => error.ruleId === "tsdoc/syntax");
  assert.ok(syntaxErrors.some((error) => error.message.includes("@unknownTag")));
  assert.ok(syntaxErrors.some((error) => error.message.includes("hyphen")));
});

await test("実際のESLint設定でHonoのrawを別名やnamespaceでimportする抜け道を拒否する", async () => {
  const eslint = new ESLint();
  for (const statement of [
    "import { raw as unchecked } from 'hono/html';",
    "import * as markup from 'hono/html';",
  ]) {
    const results = await eslint.lintText(
      `/* @file 生HTMLへの変換を検査する。 */\n${statement}`,
      {
        filePath: "src/presentation/views.ts",
      },
    );
    assert.ok(
      results
        .flatMap((result) => result.messages)
        .some((message) => message.ruleId === "no-restricted-imports"),
    );
  }
});

await test("実際のESLint設定でHonoの安全なhtml tagのimportは許可する", async () => {
  const eslint = new ESLint();
  const results = await eslint.lintText(
    "/* @file escapeを保つ表示。 */\nimport { html } from 'hono/html';\n/** 外部文字列をescapeする。 */\nexport const render = (value: string) => html`<p>${value}</p>`;",
    { filePath: "src/presentation/views.ts" },
  );
  assert.deepEqual(
    results.flatMap((result) => result.messages),
    [],
  );
});

await test("実際の型情報付きlintがany漏出と未処理Promiseを拒否する", async () => {
  const eslint = new ESLint();
  const results = await eslint.lintText(
    "/** @file 検査対象。 */\n/** 型の抜け道を検査する。 */\nexport const probe = (input: any) => { const value: string = input.name; Promise.resolve(value); return input(); };",
    { filePath: "tests/http.test.ts" },
  );
  const rulesFound = new Set(
    results.flatMap((result) => result.messages.map((message) => message.ruleId)),
  );
  for (const rule of [
    "no-explicit-any",
    "no-unsafe-assignment",
    "no-unsafe-member-access",
    "no-unsafe-call",
    "no-unsafe-return",
    "no-floating-promises",
  ])
    assert.ok(rulesFound.has(`@typescript-eslint/${rule}`), rule);
});

await test("TSDoc形式のparamとreturnsを持つ契約は構文検査を通る", async () => {
  const eslint = new ESLint();
  const results = await eslint.lintText(
    "/* @file 検査対象。 */\n/** 入力をそのまま返す契約。\n * @param value - 検証済みの値。\n * @returns 入力と同じ値。\n */\nexport const probe = (value: string): string => value;",
    { filePath: "tests/http.test.ts" },
  );
  assert.deepEqual(
    results.flatMap((result) => result.messages),
    [],
  );
});
