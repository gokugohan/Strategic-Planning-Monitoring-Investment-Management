// Every text the pages ask for must exist in English, Portuguese and Tetum.
// Run with: npm run check:texts
import { readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join, relative } from "node:path";
import ts from "typescript";

const src = join(import.meta.dirname, "..", "src");
const require = createRequire(import.meta.url);

/** Load a TypeScript file that only holds texts. */
function load(file, cache = new Map()) {
  if (cache.has(file)) return cache.get(file);
  const exports = {};
  cache.set(file, exports);
  const { outputText } = ts.transpileModule(readFileSync(file, "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.React, target: ts.ScriptTarget.ES2022 },
  });
  const local = (name) => {
    if (name === "@/lib/i18n" || !/^[.@]\//.test(name.replace(/^\.\./, "."))) return name === "react" ? require(name) : {};
    const base = name.startsWith("@/") ? join(src, name.slice(2)) : join(file, "..", name);
    for (const end of [".ts", ".tsx", "/index.ts"]) {
      try {
        readFileSync(base + end);
        return load(base + end, cache);
      } catch (error) {
        if (error.code !== "ENOENT" && error.code !== "EISDIR") throw error;
      }
    }
    return {};
  };
  new Function("exports", "require", outputText)(exports, local);
  return exports;
}

const { messages } = load(join(src, "lib", "i18n.tsx"));

const files = readdirSync(src, { recursive: true })
  .filter((name) => /\.tsx?$/.test(name) && !name.includes("public"))
  .map((name) => join(src, name));

const missing = new Map();
/** Codes such as "c.save" need all three; a whole English phrase is its own English text. */
const check = (key, file) => {
  for (const [language, texts] of Object.entries(messages)) {
    if (key in texts || (language === "en" && !/^\w+(\.\w+)+$/.test(key))) continue;
    missing.set(`${language}: ${key}`, relative(src, file));
  }
};
for (const file of files) {
  const source = ts.createSourceFile(file, readFileSync(file, "utf8"), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const literals = (node) => {
    if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) return [node.text];
    if (ts.isConditionalExpression(node)) return [...literals(node.whenTrue), ...literals(node.whenFalse)];
    if (ts.isParenthesizedExpression(node)) return literals(node.expression);
    return [];
  };
  (function visit(node) {
    if (ts.isCallExpression(node) && node.expression.getText() === "t" && node.arguments.length) {
      for (const key of literals(node.arguments[0])) check(key, file);
    }
    // Labels kept in constants and shown later with t(label).
    if (
      ts.isPropertyAssignment(node) &&
      ["label", "help"].includes(node.name.getText()) &&
      ts.isStringLiteral(node.initializer) &&
      /[a-z]{3}/.test(node.initializer.text)
    ) {
      check(node.initializer.text, file);
    }
    ts.forEachChild(node, visit);
  })(source);
}

for (const [text, file] of missing) console.error(`${text}   (${file})`);
if (missing.size) {
  console.error(`${missing.size} texts are missing; add them in src/lib/text.`);
  process.exit(1);
}
console.log(`All texts exist in ${Object.keys(messages).join(", ")}.`);
