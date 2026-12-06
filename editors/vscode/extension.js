// APL for VS Code: starts the APL language server (editors/lsp/apl_lsp.py) so a .apl file gets
// the real compiler's errors in Arabic, completion, hover, outline and formatting.
// Without a checkout of APL the extension stays what it was: colours, snippets and icons only.
const fs = require("fs");
const path = require("path");
const os = require("os");

/** First directory that holds both apl.py and editors/lsp/apl_lsp.py, or null. */
function findHome(settings, folders, env, exists = fs.existsSync, home = os.homedir()) {
  const candidates = [];
  if (settings.home) candidates.push(settings.home);
  if (env.APL_HOME) candidates.push(env.APL_HOME);
  for (const f of folders) candidates.push(f);
  candidates.push(path.join(home, "APL"), path.join(home, ".apl", "APL"));
  for (const dir of candidates) {
    if (exists(path.join(dir, "apl.py")) && exists(path.join(dir, "editors", "lsp", "apl_lsp.py"))) return dir;
  }
  return null;
}

/** The command the client runs. Pure, so it can be tested without VS Code. */
function serverCommand(settings, folders, env, exists = fs.existsSync, home = os.homedir()) {
  const dir = findHome(settings, folders, env, exists, home);
  if (!dir) return null;
  return {
    command: settings.pythonPath || (process.platform === "win32" ? "python" : "python3"),
    args: [path.join(dir, "editors", "lsp", "apl_lsp.py")],
    options: { env: Object.assign({}, env, { APL_HOME: dir }), cwd: dir },
  };
}

let client = null;

async function activate(context) {
  const vscode = require("vscode");
  const { LanguageClient } = require("vscode-languageclient/node");
  const cfg = vscode.workspace.getConfiguration("apl");
  if (!cfg.get("server.enabled", true)) return;
  const folders = (vscode.workspace.workspaceFolders || []).map((f) => f.uri.fsPath);
  const run = serverCommand({ home: cfg.get("home", ""), pythonPath: cfg.get("pythonPath", "") }, folders, process.env);
  if (!run) {
    vscode.window.showInformationMessage(
      "APL: ما لقيتش نسخة APL على الجهاز، فالإضافة شغالة بالتلوين بس. حدد المسار في الإعداد apl.home لتفعيل الأخطاء والاقتراحات.");
    return;
  }
  const serverOptions = { command: run.command, args: run.args, options: run.options };
  client = new LanguageClient("apl", "APL", { run: serverOptions, debug: serverOptions },
    { documentSelector: [{ scheme: "file", language: "apl" }, { scheme: "untitled", language: "apl" }] });
  context.subscriptions.push(client);
  await client.start();
}

function deactivate() {
  return client ? client.stop() : undefined;
}

module.exports = { activate, deactivate, findHome, serverCommand };
