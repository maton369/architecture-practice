import js from "@eslint/js";
import tseslint from "typescript-eslint";
import tsdoc from "eslint-plugin-tsdoc";
import { rules } from "./scripts/rules.mjs";

/**
 * @file 組込み・型情報・独自AST規約の3層をDocker内で強制する。
 *
 * npm run lint から読み込まれ、全 TS / test に型情報付き rule と TSDoc 構文・欠落・層契約を適用する。
 * 設定 JS は JSDoc、TS 宣言は TSDoc に分ける。意味の review を構文合格で置き換えない。
 */

export default [
  { ignores: [".build/**", "node_modules/**", "docs/**"] },
  js.configs.recommended,
  {
    files: ["**/*.mjs"],
    plugins: { project: { rules } },
    rules: { "project/documentation": "error" },
  },
  ...tseslint.configs.recommendedTypeChecked.map((config) => ({
    ...config,
    files: ["**/*.ts"],
  })),
  {
    files: ["**/*.ts"],
    languageOptions: {
      // projectServiceでtsconfigの型情報を取得し、recommendedTypeCheckedのunsafe系検査を有効にする。
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
    plugins: { project: { rules }, tsdoc },
    rules: {
      "tsdoc/syntax": "error",
      "prefer-const": "error",
      "no-var": "error",
      eqeqeq: ["error", "always"],
      "prefer-template": "error",
      "no-else-return": "error",
      "prefer-arrow-callback": "error",
      "prefer-destructuring": ["error", { object: true, array: false }],
      "no-duplicate-imports": "error",
      "no-console": "warn",
      "no-eval": "error",
      "no-new-func": "error",
      "no-nested-ternary": "error",
      // 深さ3/引数4/分岐10/実行行60は、人が追う範囲を抑える規約上の予算。コメントは行数へ数えない。
      "max-depth": ["error", 3],
      "max-params": ["error", 4],
      complexity: ["error", 10],
      "max-lines-per-function": [
        "error",
        { max: 60, skipBlankLines: true, skipComments: true },
      ],
      "project/documentation": "error",
      "project/layers": "error",
      // Hono rawはescapeを省略するAPI。別名・namespace importも拒否し、外部値はhtml tagでescapeする。
      "no-restricted-imports": [
        "error",
        {
          paths: [
            {
              name: "hono/html",
              importNames: ["raw"],
              message: "外部入力を生HTMLに変換せず、html tagでescapeする。",
            },
          ],
        },
      ],
      "no-restricted-syntax": [
        "error",
        { selector: "ExportDefaultDeclaration", message: "named exportを使う。" },
        {
          selector: "TSEnumDeclaration",
          message: "union typeまたはconst objectを使う。",
        },
        { selector: "TSParameterProperty", message: "明示fieldと代入で構築する。" },
        { selector: "ImportExpression", message: "依存を静的importで明示する。" },
      ],
    },
  },
  {
    files: ["src/**/*.ts"],
    ignores: ["src/config.ts"],
    rules: {
      "no-restricted-properties": [
        "error",
        {
          object: "process",
          property: "env",
          message: "環境変数はconfig.tsで検証する。",
        },
      ],
    },
  },
];
