/**
 * Command "LAMDA: Search reference in SciX" (`pylamda ref-search`) and its code action on F03.
 */

import { execFile } from "child_process";
import * as path from "path";
import * as vscode from "vscode";
import { pylamdaCommand } from "./pylamda";
import {
  doiLink,
  lineReferenceText,
  linkInsertion,
  PickEntry,
  pickEntries,
  referenceContext,
  RefResult,
  scixLink,
} from "./references";
import { ScanResult } from "./scanner";

export const SEARCH_COMMAND = "lamda.searchReference";

/** Run `pylamda ref-search`; the results, or an error text. */
function runSearch(
  args: string[],
  log: vscode.OutputChannel,
  token: vscode.CancellationToken,
): Promise<{ results?: RefResult[]; error?: string }> {
  const { file, args: all } = pylamdaCommand(["ref-search", ...args]);
  log.appendLine(`$ ${file} ${all.map((a) => (/\s/.test(a) ? JSON.stringify(a) : a)).join(" ")}`);
  const ctrl = new AbortController();
  token.onCancellationRequested(() => ctrl.abort());
  return new Promise((resolve) => {
    execFile(file, all, { signal: ctrl.signal, timeout: 180_000, maxBuffer: 16 * 1024 * 1024 }, (err, stdout, stderr) => {
      if (stderr) {
        log.appendLine(stderr.trimEnd());
      }
      if (ctrl.signal.aborted) {
        resolve({ error: "cancelled" });
        return;
      }
      if ((err as NodeJS.ErrnoException | null)?.code === "ENOENT") {
        resolve({ error: `pylamda was not found ("${file}"); set "lamda.pylamda.path"` });
        return;
      }
      if (/invalid choice: 'ref-search'/.test(stderr)) {
        resolve({ error: "this pylamda has no 'ref-search' command: update pylamda" });
        return;
      }
      try {
        const results = JSON.parse(stdout) as RefResult[];
        // exit 1 with results: no token or SciX failed; the message is in stderr
        const msg = err ? stderr.trim().split("\n").pop() : undefined;
        resolve({ results, error: msg });
      } catch {
        resolve({ error: stderr.trim().split("\n").pop() || err?.message || "no result" });
      }
    });
  });
}

/** Show the results; returns the chosen entry. */
async function choose(entries: PickEntry[], title: string): Promise<PickEntry | undefined> {
  const items = entries.map((e) => ({ label: e.label, description: e.description, detail: e.detail || undefined, entry: e }));
  const pick = await vscode.window.showQuickPick(items, {
    title,
    placeHolder: "Pick a paper (★ = pylamda's proposal)",
    matchOnDescription: true,
    matchOnDetail: true,
  });
  return pick?.entry;
}

/** Ask what to do with the chosen paper, and do it. */
async function act(
  entry: PickEntry,
  result: RefResult,
  doc: vscode.TextDocument,
  line: number,
  selEnd: number | undefined,
): Promise<void> {
  type Action = vscode.QuickPickItem & { run: () => Thenable<unknown> };
  const actions: Action[] = [];
  const bibcode = entry.bibcode;
  if (bibcode) {
    const ins = linkInsertion(doc.lineAt(line).text, result.segment, bibcode, selEnd);
    if (ins) {
      actions.push({
        label: "$(insert) Insert SciX link after the citation",
        description: scixLink(bibcode),
        run: () => {
          const edit = new vscode.WorkspaceEdit();
          edit.insert(doc.uri, new vscode.Position(line, ins.ch), ins.text);
          return vscode.workspace.applyEdit(edit);
        },
      });
    } else {
      actions.push({ label: "$(check) The line has this bibcode already", run: () => Promise.resolve() });
    }
    actions.push({
      label: "$(link-external) Open in SciX",
      description: scixLink(bibcode),
      run: () => vscode.env.openExternal(vscode.Uri.parse(scixLink(bibcode))),
    });
    actions.push({ label: "$(copy) Copy bibcode", description: bibcode, run: () => vscode.env.clipboard.writeText(bibcode) });
  }
  if (entry.doi) {
    const doi = entry.doi;
    if (!bibcode) {
      actions.push({
        label: "$(link-external) Open DOI",
        description: doiLink(doi),
        run: () => vscode.env.openExternal(vscode.Uri.parse(doiLink(doi))),
      });
    }
    actions.push({ label: "$(copy) Copy DOI", description: doi, run: () => vscode.env.clipboard.writeText(doi) });
  }
  const pick = await vscode.window.showQuickPick(actions, { title: entry.label.replace(/^\$\([^)]*\)\s*/, "") });
  await pick?.run();
}

/**
 * Search the selected reference text (or the reference of a line) with pylamda.
 *
 * @param getScan Returns the scan result of a document.
 * @param log The output channel.
 * @param line A line to search without a selection (from the code action); else the
 *   selection of the active editor (or its line, if nothing is selected).
 */
export async function searchReference(
  getScan: (doc: vscode.TextDocument) => ScanResult,
  log: vscode.OutputChannel,
  line?: number,
): Promise<void> {
  const editor = vscode.window.activeTextEditor;
  if (!editor || editor.document.languageId !== "lamda") {
    void vscode.window.showWarningMessage("LAMDA: open a LAMDA file to search a reference.");
    return;
  }
  const doc = editor.document;
  const sel = editor.selection;
  const fromSelection = typeof line !== "number" && !sel.isEmpty;
  const lineNo = typeof line === "number" ? line : sel.start.line;
  const lineText = doc.lineAt(lineNo).text;
  const s = getScan(doc);
  const ctx = referenceContext(s, lineNo);
  const text = fromSelection ? doc.getText(sel).replace(/\s+/g, " ").trim() : lineReferenceText(lineText, ctx.isPartnerLine);
  const molecule = s.molecule?.value.trim();
  if (!text) {
    void vscode.window.showWarningMessage("LAMDA: select a reference text, e.g. 'Flower (2001)'.");
    return;
  }
  if (!molecule) {
    void vscode.window.showWarningMessage("LAMDA: the molecule of this file is not known (line 2).");
    return;
  }

  const args = ["--format", "json", "--molecule", molecule, `--file=${path.basename(doc.fileName)}`, `--line=${lineText}`];
  if (ctx.partner) {
    args.push("--partner", ctx.partner);
  }
  args.push("--", text);

  const short = text.length > 50 ? `${text.slice(0, 47)}...` : text;
  const { results, error } = await vscode.window.withProgress(
    { location: vscode.ProgressLocation.Notification, title: `pylamda: searching "${short}"`, cancellable: true },
    (_progress, token) => runSearch(args, log, token),
  );
  if (!results || results.length === 0) {
    if (error !== "cancelled") {
      void vscode.window.showErrorMessage(`LAMDA: ${error ?? "no paper found in the text"}`);
    }
    return;
  }
  const entries = pickEntries(results);
  if (entries.every((e) => e.info)) {
    const why = results.map((r) => `${r.segment}: ${r.comment || "nothing found"}`).join("; ");
    void vscode.window.showInformationMessage(`LAMDA: ${why}${error ? ` (${error})` : ""}`);
    return;
  }
  if (error) {
    void vscode.window.showWarningMessage(`LAMDA: ${error}`);
  }
  const entry = await choose(entries, `References for "${short}" (${molecule}${ctx.partner ? `, ${ctx.partner}` : ""})`);
  if (!entry || entry.info) {
    return;
  }
  const selEnd = fromSelection && sel.end.line === lineNo ? sel.end.character : undefined;
  await act(entry, results[entry.result], doc, lineNo, selEnd);
}

/** Code action on F03 (reference without an identifier): search the references of the line. */
export class ReferenceCodeActions implements vscode.CodeActionProvider {
  static readonly kinds = [vscode.CodeActionKind.QuickFix];

  constructor(private readonly getScan: (doc: vscode.TextDocument) => ScanResult) {}

  provideCodeActions(
    doc: vscode.TextDocument,
    _range: vscode.Range,
    context: vscode.CodeActionContext,
  ): vscode.CodeAction[] {
    const out: vscode.CodeAction[] = [];
    for (const d of context.diagnostics) {
      const line = d.range.start.line;
      // only where a reference text is: a partner line or a comment line
      const hasText = referenceContext(this.getScan(doc), line).isPartnerLine || doc.lineAt(line).text.trim().startsWith("!");
      if (d.source === "pylamda" && d.code === "F03" && hasText) {
        const a = new vscode.CodeAction("Search SciX for the references on this line", vscode.CodeActionKind.QuickFix);
        a.command = { command: SEARCH_COMMAND, title: a.title, arguments: [d.range.start.line] };
        a.diagnostics = [d];
        out.push(a);
      }
    }
    return out;
  }
}
