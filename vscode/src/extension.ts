/**
 * VS Code extension for LAMDA files: outline, folding, status bar and pylamda checks.
 */

import * as vscode from "vscode";
import { PylamdaChecker } from "./diagnostics";
import { hoverText, inlayHints } from "./info";
import { levelByIndex, targetAt } from "./locate";
import { ReferenceCodeActions, SEARCH_COMMAND, searchReference } from "./refcommand";
import { DEFAULT_OPTIONS, folds, NodeKind, outline, OutlineNode, OutlineOptions } from "./outline";
import { scan, ScanResult } from "./scanner";

const KIND: Record<NodeKind, vscode.SymbolKind> = {
  molecule: vscode.SymbolKind.Module,
  mass: vscode.SymbolKind.Constant,
  levels: vscode.SymbolKind.Array,
  level: vscode.SymbolKind.EnumMember,
  lines: vscode.SymbolKind.Array,
  line: vscode.SymbolKind.Event,
  partners: vscode.SymbolKind.Namespace,
  partner: vscode.SymbolKind.Struct,
  rates: vscode.SymbolKind.Field,
  group: vscode.SymbolKind.Package,
  notes: vscode.SymbolKind.String,
};

/** Scan results, kept per document version. */
class ScanCache {
  private readonly cache = new Map<string, { version: number; result: ScanResult }>();

  get(doc: vscode.TextDocument): ScanResult {
    const key = doc.uri.toString();
    const hit = this.cache.get(key);
    if (hit && hit.version === doc.version) {
      return hit.result;
    }
    const lines: string[] = new Array(doc.lineCount);
    for (let i = 0; i < doc.lineCount; i++) {
      lines[i] = doc.lineAt(i).text;
    }
    const result = scan(lines);
    this.cache.set(key, { version: doc.version, result });
    return result;
  }

  drop(doc: vscode.TextDocument): void {
    this.cache.delete(doc.uri.toString());
  }
}

function options(): OutlineOptions {
  const cfg = vscode.workspace.getConfiguration("lamda");
  return { ...DEFAULT_OPTIONS, maxRows: cfg.get<number>("outline.maxRows", DEFAULT_OPTIONS.maxRows) };
}

function toSymbol(doc: vscode.TextDocument, n: OutlineNode): vscode.DocumentSymbol {
  const last = Math.min(n.range.end, doc.lineCount - 1);
  const range = new vscode.Range(n.range.start, 0, last, doc.lineAt(last).text.length);
  const sel = doc.lineAt(Math.min(n.selection, last)).range;
  const sym = new vscode.DocumentSymbol(n.name, n.detail, KIND[n.kind], range, sel);
  sym.children = n.children.map((c) => toSymbol(doc, c));
  return sym;
}

function statusText(s: ScanResult): string | undefined {
  if (!s.molecule) {
    return undefined;
  }
  const parts = [s.molecule.value.trim()];
  parts.push(`${s.levels.rows.length} lev`);
  parts.push(`${s.lines.rows.length} lin`);
  parts.push(`${s.blocks.length} partner${s.blocks.length === 1 ? "" : "s"}`);
  return parts.join(" · ");
}

export function activate(context: vscode.ExtensionContext): void {
  const selector: vscode.DocumentSelector = { language: "lamda" };
  const cache = new ScanCache();
  const log = vscode.window.createOutputChannel("LAMDA");
  const checker = new PylamdaChecker(log);
  const status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 100);
  status.tooltip = "LAMDA file: molecule, levels, radiative transitions, collision partners";
  status.command = "workbench.action.gotoSymbol";
  let statusTimer: ReturnType<typeof setTimeout> | undefined;

  const updateStatus = (editor: vscode.TextEditor | undefined): void => {
    const text = editor && editor.document.languageId === "lamda" ? statusText(cache.get(editor.document)) : undefined;
    if (text) {
      status.text = `$(symbol-structure) ${text}`;
      status.show();
    } else {
      status.hide();
    }
  };

  context.subscriptions.push(
    log,
    checker,
    status,
    vscode.languages.registerDocumentSymbolProvider(
      selector,
      { provideDocumentSymbols: (doc) => outline(cache.get(doc), options()).map((n) => toSymbol(doc, n)) },
      { label: "LAMDA" },
    ),
    vscode.languages.registerFoldingRangeProvider(selector, {
      provideFoldingRanges: (doc) =>
        folds(cache.get(doc)).map(
          (f) => new vscode.FoldingRange(f.start, f.end, f.comment ? vscode.FoldingRangeKind.Comment : undefined),
        ),
    }),
    vscode.languages.registerHoverProvider(selector, {
      provideHover: (doc, pos) => {
        const s = cache.get(doc);
        const t = targetAt(s, (i) => doc.lineAt(i).text, pos.line, pos.character);
        const text = t && hoverText(s, t);
        if (!t || !text) {
          return undefined;
        }
        return new vscode.Hover(new vscode.MarkdownString(text), new vscode.Range(pos.line, t.tok.start, pos.line, t.tok.end));
      },
    }),
    vscode.languages.registerDefinitionProvider(selector, {
      provideDefinition: (doc, pos) => {
        const s = cache.get(doc);
        const t = targetAt(s, (i) => doc.lineAt(i).text, pos.line, pos.character);
        const row = t?.kind === "levelRef" ? levelByIndex(s, t.level) : undefined;
        return row ? new vscode.Location(doc.uri, doc.lineAt(row.line).range) : undefined;
      },
    }),
    vscode.languages.registerInlayHintsProvider(selector, {
      provideInlayHints: (doc, range) => {
        const cfg = vscode.workspace.getConfiguration("lamda.inlayHints");
        const opt = {
          partnerNames: cfg.get<boolean>("partnerNames", true),
          temperatures: cfg.get<boolean>("temperatures", false),
        };
        const getLine = (i: number): string => doc.lineAt(i).text;
        return inlayHints(cache.get(doc), getLine, range.start.line, range.end.line, opt).map((h) => {
          const hint = new vscode.InlayHint(new vscode.Position(h.line, h.ch), h.label, vscode.InlayHintKind.Type);
          hint.paddingLeft = !h.before;
          hint.paddingRight = h.before;
          return hint;
        });
      },
    }),
    vscode.commands.registerCommand(SEARCH_COMMAND, (line?: unknown) =>
      // from the editor context menu the argument is the file URI: only a number is a line
      searchReference((doc) => cache.get(doc), log, typeof line === "number" ? line : undefined),
    ),
    vscode.languages.registerCodeActionsProvider(selector, new ReferenceCodeActions((doc) => cache.get(doc)), {
      providedCodeActionKinds: ReferenceCodeActions.kinds,
    }),
    vscode.commands.registerCommand("lamda.check", () => {
      const doc = vscode.window.activeTextEditor?.document;
      if (doc) {
        checker.check(doc);
      }
    }),
    vscode.workspace.onDidOpenTextDocument((doc) => checker.check(doc)),
    vscode.workspace.onDidSaveTextDocument((doc) => checker.check(doc)),
    vscode.workspace.onDidCloseTextDocument((doc) => {
      checker.clear(doc);
      cache.drop(doc);
    }),
    vscode.window.onDidChangeActiveTextEditor(updateStatus),
    vscode.workspace.onDidChangeTextDocument((e) => {
      if (e.contentChanges.length > 0) {
        checker.changed(e.document);
      }
      // Debounced: a scan of a large file (10^5 rate rows) takes a noticeable time.
      if (e.document.languageId === "lamda" && e.document === vscode.window.activeTextEditor?.document) {
        clearTimeout(statusTimer);
        statusTimer = setTimeout(() => updateStatus(vscode.window.activeTextEditor), 500);
      }
    }),
    { dispose: () => clearTimeout(statusTimer) },
    vscode.workspace.onDidChangeConfiguration((e) => {
      if (e.affectsConfiguration("lamda.pylamda") || e.affectsConfiguration("lamda.inlayHints")) {
        vscode.workspace.textDocuments.forEach((doc) => checker.check(doc));
      }
    }),
  );

  vscode.workspace.textDocuments.forEach((doc) => checker.check(doc));
  updateStatus(vscode.window.activeTextEditor);
}

export function deactivate(): void {}
