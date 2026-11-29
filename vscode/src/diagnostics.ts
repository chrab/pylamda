/**
 * Diagnostics from `pylamda check --format json`.
 *
 * The check runs on the saved file (on open and on save). pylamda is the only source of
 * the checks; the extension does not repeat them.
 */

import { execFile } from "child_process";
import * as vscode from "vscode";

/** One issue as `Issue.as_dict()` in pylamda gives it. */
export interface PylamdaIssue {
  code: string;
  severity: "error" | "warning" | "info";
  message: string;
  line: number | null;
  fixable: boolean;
  count?: number;
}

/** One file of the JSON output of `pylamda check`. */
export interface PylamdaResult {
  path: string;
  readable: boolean;
  error: string | null;
  issues: PylamdaIssue[];
}

const SEVERITY: Record<string, vscode.DiagnosticSeverity> = {
  error: vscode.DiagnosticSeverity.Error,
  warning: vscode.DiagnosticSeverity.Warning,
  info: vscode.DiagnosticSeverity.Information,
};

/** The whole line `line` (0-based) of a document; line 0 if out of range. */
function lineRange(doc: vscode.TextDocument, line: number): vscode.Range {
  const l = Math.min(Math.max(line, 0), Math.max(doc.lineCount - 1, 0));
  const text = doc.lineAt(l);
  return new vscode.Range(l, text.firstNonWhitespaceCharacterIndex, l, text.text.length);
}

/**
 * Convert the result of pylamda for one file to diagnostics.
 *
 * @param doc The document the result is for.
 * @param res The result of `pylamda check --format json` for this file.
 * @returns The diagnostics.
 */
export function toDiagnostics(doc: vscode.TextDocument, res: PylamdaResult): vscode.Diagnostic[] {
  const out: vscode.Diagnostic[] = [];
  if (res.error) {
    const d = new vscode.Diagnostic(lineRange(doc, 0), `pylamda: ${res.error}`, vscode.DiagnosticSeverity.Error);
    d.source = "pylamda";
    out.push(d);
  }
  for (const issue of res.issues) {
    const line = issue.line === null ? 0 : issue.line - 1;
    const count = issue.count !== undefined && issue.count > 1 ? ` (${issue.count}×)` : "";
    const fix = issue.fixable ? " [fixable: pylamda fix]" : "";
    const d = new vscode.Diagnostic(
      lineRange(doc, line),
      `${issue.message}${count}${fix}`,
      SEVERITY[issue.severity] ?? vscode.DiagnosticSeverity.Information,
    );
    d.source = "pylamda";
    d.code = issue.code;
    out.push(d);
  }
  return out;
}

/** The pylamda command and its first arguments, from the settings. */
function command(): { file: string; args: string[] } {
  const cfg = vscode.workspace.getConfiguration("lamda");
  const path = cfg.get<string>("pylamda.path", "pylamda").trim() || "pylamda";
  const extra = cfg.get<string[]>("pylamda.args", []);
  // A Python interpreter is run as "python -m pylamda".
  const isPython = /(^|[\\/])python[\d.]*(\.exe)?$/i.test(path);
  return { file: path, args: [...(isPython ? ["-m", "pylamda"] : []), "check", "--format", "json", ...extra] };
}

/** Runs pylamda for LAMDA documents and keeps their diagnostics. */
export class PylamdaChecker implements vscode.Disposable {
  private readonly collection = vscode.languages.createDiagnosticCollection("pylamda");
  private readonly running = new Map<string, AbortController>();
  private warnedMissing = false;

  constructor(private readonly log: vscode.OutputChannel) {}

  /** Check a document (saved content) and replace its diagnostics. */
  check(doc: vscode.TextDocument): void {
    if (doc.languageId !== "lamda" || doc.uri.scheme !== "file") {
      return;
    }
    if (!vscode.workspace.getConfiguration("lamda").get<boolean>("pylamda.enable", true)) {
      this.collection.delete(doc.uri);
      return;
    }
    const key = doc.uri.toString();
    this.running.get(key)?.abort();
    const ctrl = new AbortController();
    this.running.set(key, ctrl);

    const { file, args } = command();
    const fsPath = doc.uri.fsPath;
    this.log.appendLine(`$ ${file} ${[...args, fsPath].join(" ")}`);
    execFile(
      file,
      [...args, fsPath],
      { signal: ctrl.signal, timeout: 60_000, maxBuffer: 64 * 1024 * 1024 },
      (err, stdout, stderr) => {
        if (this.running.get(key) === ctrl) {
          this.running.delete(key);
        }
        if (ctrl.signal.aborted) {
          return;
        }
        const code = (err as NodeJS.ErrnoException | null)?.code;
        if (code === "ENOENT") {
          this.missing(file);
          return;
        }
        // Exit status 1 (errors found) and 2 (not readable) still give JSON.
        try {
          const results = JSON.parse(stdout) as PylamdaResult[];
          const res = results[0];
          this.collection.set(doc.uri, res ? toDiagnostics(doc, res) : []);
        } catch {
          this.log.appendLine(`pylamda gave no JSON (${err?.message ?? "no error"}):\n${stderr || stdout}`);
          this.collection.delete(doc.uri);
        }
      },
    );
  }

  /** Remove the diagnostics of a document. */
  clear(doc: vscode.TextDocument): void {
    this.running.get(doc.uri.toString())?.abort();
    this.collection.delete(doc.uri);
  }

  private missing(file: string): void {
    this.log.appendLine(`pylamda not found: ${file}`);
    if (this.warnedMissing) {
      return;
    }
    this.warnedMissing = true;
    void vscode.window
      .showInformationMessage(
        `LAMDA: pylamda was not found ("${file}"). The outline works without it; set "lamda.pylamda.path" for the checks.`,
        "Open settings",
      )
      .then((choice) => {
        if (choice) {
          void vscode.commands.executeCommand("workbench.action.openSettings", "lamda.pylamda");
        }
      });
  }

  dispose(): void {
    for (const c of this.running.values()) {
      c.abort();
    }
    this.collection.dispose();
  }
}
