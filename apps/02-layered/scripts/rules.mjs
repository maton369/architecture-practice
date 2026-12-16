import { dirname, resolve } from "node:path";

/**
 * @file コメントの存在と3層の依存を検査する。内容の正しさは人のreviewで確かめる。
 *
 * ESLint 設定が読み込み、module と宣言の説明の有無、承認した依存方向を AST から調べる。
 * 文言・呼出元・副作用が実装と合うかまでは判定せず、source との review に残す。
 */

/** export/constの外側に付いたJSDocも、その宣言の契約として扱う。 */
const commentTarget = (node) => {
  let target = node;
  if (target.parent?.type === "VariableDeclaration") target = target.parent;
  if (target.parent?.type === "ExportNamedDeclaration") target = target.parent;
  return target;
};

/** 短い日本語doc commentを要求し、空文や通常commentを合格にしない。 */
const hasDocumentation = (context, node) => {
  const comment = context.sourceCode.getTokenBefore(commentTarget(node), {
    includeComments: true,
  });
  return (
    comment?.type === "Block" &&
    comment.value.startsWith("*") &&
    !/@file\b/u.test(comment.value) &&
    /[ぁ-んァ-ヶ一-龠]/u.test(comment.value)
  );
};

/** 依存先を正規化し、層の飛越しと逆依存を検出する。 */
const forbiddenImport = (filename, specifier) => {
  const source = resolve(filename);
  const target = specifier.startsWith(".")
    ? resolve(dirname(source), specifier)
    : specifier;
  if (source.includes("/src/contracts/"))
    return target.includes("/src/") && !target.includes("/src/contracts/");
  if (source.includes("/src/presentation/"))
    return target.includes("/src/repository/") || target === "node:sqlite";
  if (source.includes("/src/service/"))
    return (
      target.includes("/src/presentation/") ||
      target === "node:sqlite" ||
      target.startsWith("hono")
    );
  if (source.includes("/src/repository/"))
    return (
      target.includes("/src/service/") ||
      target.includes("/src/presentation/") ||
      target.startsWith("hono")
    );
  return false;
};

/** 全named宣言とモジュール概要の存在を検査する。 */
const documentation = {
  meta: {
    schema: [],
    messages: {
      missing: "日本語doc commentで責務・契約を記す。",
      module: "@fileを含む日本語block commentでmoduleの役割を記す。",
      scenario: "testには日本語のシナリオ名を付ける。",
    },
  },
  create: (context) => {
    /** 近接する宣言自身のcommentだけを要求し、module概要を流用しない。 */
    const requireDoc = (node) => {
      if (!hasDocumentation(context, node))
        context.report({ node, messageId: "missing" });
    };
    return {
      Program: (node) => {
        if (
          !context.sourceCode
            .getAllComments()
            .some(
              (comment) =>
                comment.type === "Block" &&
                /@file\b[\s\S]*[ぁ-んァ-ヶ一-龠]/u.test(comment.value),
            )
        ) {
          context.report({ node, messageId: "module" });
        }
      },
      "FunctionDeclaration, ClassDeclaration, TSInterfaceDeclaration, TSTypeAliasDeclaration, MethodDefinition":
        requireDoc,
      "VariableDeclarator[init.type='ArrowFunctionExpression'], VariableDeclarator[init.type='FunctionExpression']":
        requireDoc,
      CallExpression: (node) => {
        if (
          node.callee.type === "Identifier" &&
          ["test", "it", "describe"].includes(node.callee.name) &&
          !/[ぁ-んァ-ヶ一-龠]/u.test(node.arguments[0]?.value ?? "")
        ) {
          context.report({ node, messageId: "scenario" });
        }
      },
    };
  },
};

/** importと再exportの両方で同じ依存契約を強制する。 */
const layers = {
  meta: {
    schema: [],
    messages: { forbidden: "presentation → service → repositoryの依存契約に反する。" },
  },
  create: (context) => ({
    "ImportDeclaration, ExportNamedDeclaration, ExportAllDeclaration": (node) => {
      if (node.source && forbiddenImport(context.filename, node.source.value))
        context.report({ node, messageId: "forbidden" });
    },
  }),
};

/** 設定とfixture試験が同じルール実装を読み込む。 */
export const rules = { documentation, layers };
