/**
 * How the extension runs pylamda (settings `lamda.pylamda.path` and `lamda.pylamda.args`).
 */

import * as vscode from "vscode";

/**
 * The pylamda executable and the arguments for a subcommand.
 *
 * @param sub The subcommand and its arguments, e.g. `["check", "--format", "json"]`.
 * @returns The file to run and all its arguments. A Python interpreter as
 *   `lamda.pylamda.path` is run as `python -m pylamda`.
 */
export function pylamdaCommand(sub: string[]): { file: string; args: string[] } {
  const cfg = vscode.workspace.getConfiguration("lamda");
  const path = cfg.get<string>("pylamda.path", "pylamda").trim() || "pylamda";
  const isPython = /(^|[\\/])python[\d.]*(\.exe)?$/i.test(path);
  return { file: path, args: [...(isPython ? ["-m", "pylamda"] : []), ...sub] };
}
