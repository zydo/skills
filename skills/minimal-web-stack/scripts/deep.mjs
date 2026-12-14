// Resolve parsers from this tool's pinned dependencies. Never import target code.
import ts from "typescript";
import { parse } from "yaml";
import path from "node:path";
export function parseBlueprint(text) {
  return parse(text, { maxAliasCount: 30, uniqueKeys: true });
}
export function inspect(file, source, report) {
  const tree = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true);
  for (const d of tree.parseDiagnostics)
    report(
      d.start,
      "Cannot parse source: " +
        ts.flattenDiagnosticMessageText(d.messageText, " "),
    );
  const owner = file.match(/^src\/modules\/([^/]+)\//)?.[1];
  function visit(node) {
    const spec =
      ts.isImportDeclaration(node) || ts.isExportDeclaration(node)
        ? node.moduleSpecifier
        : ts.isCallExpression(node) &&
            ["import", "require"].includes(node.expression.getText(tree))
          ? node.arguments[0]
          : undefined;
    if (spec && ts.isStringLiteral(spec)) {
      const target = (
        spec.text.startsWith(".")
          ? path.posix.join(path.posix.dirname(file), spec.text)
          : spec.text.replace(/^@\//, "src/")
      ).replace(/\.[cm]?[jt]sx?$/, "");
      const other = target.match(/^src\/modules\/([^/]+)\/(.+)$/);
      if (
        (file.startsWith("src/app/") && target === "src/lib/db") ||
        (owner && other && other[1] !== owner && other[2] !== "service") ||
        (file.startsWith("src/worker") && target.startsWith("src/app/"))
      )
        report(spec.getStart(tree), "Module boundary violation: " + spec.text);
    }
    ts.forEachChild(node, visit);
  }
  visit(tree);
}
