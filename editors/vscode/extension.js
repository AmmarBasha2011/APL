// APL for VS Code: starts the APL language server (editors/lsp/apl_lsp.py) so a .apl file gets
// the real compiler's errors in Arabic, completion, hover, outline and formatting.
// Two commands come with it: run the current file through the same CLI, and search the
// library words for the word under the cursor.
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

/** A path as one shell word: quoted only when it needs it. */
function shellWord(text) {
  const value = String(text);
  return /[\s"']/.test(value) ? '"' + value.replace(/"/g, '\\"') + '"' : value;
}

/** The CLI command line for `python apl.py <args>`, or null when APL is not on the machine. */
function cliCommand(settings, folders, env, args, exists = fs.existsSync, home = os.homedir()) {
  const dir = findHome(settings, folders, env, exists, home);
  if (!dir) return null;
  const python = settings.pythonPath || (process.platform === "win32" ? "python" : "python3");
  return {
    dir,
    line: [python, path.join(dir, "apl.py")].concat(args).map(shellWord).join(" "),
    env: Object.assign({}, env, { APL_HOME: dir }),
  };
}

/** Run one .apl file through the CLI, from that file's folder. Pure. */
function runCommand(settings, folders, env, filePath, exists = fs.existsSync, home = os.homedir()) {
  const run = cliCommand(settings, folders, env, [filePath], exists, home);
  if (!run) return null;
  return { cwd: path.dirname(filePath), line: run.line, env: run.env };
}

/** The word search for one word, through the same CLI. Pure. */
function searchCommand(settings, folders, env, word, exists = fs.existsSync, home = os.homedir()) {
  return cliCommand(settings, folders, env, ["بحث-كلمة", word], exists, home);
}

/** The debug adapter VS Code starts: `python apl.py dap`, or null when APL is missing. Pure. */
function dapCommand(settings, folders, env, exists = fs.existsSync, home = os.homedir()) {
  const dir = findHome(settings, folders, env, exists, home);
  if (!dir) return null;
  return {
    command: settings.pythonPath || (process.platform === "win32" ? "python" : "python3"),
    args: [path.join(dir, "apl.py"), "dap"],
    options: { env: Object.assign({}, env, { APL_HOME: dir }), cwd: dir },
  };
}

/** The published playground with a search already running. Pure. */
function playgroundUrl(word) {
  return "https://ammarbasha2011.github.io/APL/playground/#q=" + encodeURIComponent(word || "");
}

let client = null;
let channel = null;

function settingsOf(vscode) {
  const cfg = vscode.workspace.getConfiguration("apl");
  return { home: cfg.get("home", ""), pythonPath: cfg.get("pythonPath", "") };
}

function foldersOf(vscode) {
  return (vscode.workspace.workspaceFolders || []).map((f) => f.uri.fsPath);
}

function noHome(vscode) {
  vscode.window.showInformationMessage(
    "APL: ما لقيتش نسخة APL على الجهاز. حدد المسار في الإعداد apl.home.");
}

/** Run a CLI command line and stream it into the output channel. */
function runInChannel(vscode, run) {
  const { spawn } = require("child_process");
  return new Promise((resolve) => {
    const child = spawn(run.line, { shell: true, cwd: run.dir, env: run.env });
    const write = (data) => channel.append(String(data));
    child.stdout.on("data", write);
    child.stderr.on("data", write);
    child.on("error", (error) => {
      channel.appendLine("تعذر تشغيل APL: " + (error && error.message ? error.message : error));
      resolve();
    });
    child.on("close", (code) => {
      if (code) channel.appendLine("(خرج بكود " + code + ")");
      resolve();
    });
  });
}

async function activate(context) {
  const vscode = require("vscode");

  // الأوامر بتتسجل الأول، عشان تشتغل حتى لو سيرفر اللغة مقفول بالاعداد.
  context.subscriptions.push(vscode.commands.registerCommand("apl.runFile", async () => {
    const editor = vscode.window.activeTextEditor;
    if (!editor || editor.document.languageId !== "apl") {
      vscode.window.showInformationMessage("افتح ملف .apl الأول.");
      return;
    }
    if (editor.document.isDirty && !(await editor.document.save())) return;
    const run = runCommand(settingsOf(vscode), foldersOf(vscode), process.env, editor.document.fileName);
    if (!run) {
      noHome(vscode);
      return;
    }
    const terminal = vscode.window.createTerminal({ name: "APL", cwd: run.cwd, env: run.env });
    terminal.show();
    terminal.sendText(run.line, true);
  }));

  // المصحح: VS Code بيسأل عن محوّل التصحيح لما يشغّل إعداد نوعه apl،
  // وإحنا بنرد بأمر الـCLI اللي بيفتح خادم DAP على stdio.
  if (vscode.debug && vscode.debug.registerDebugAdapterDescriptorFactory) {
    context.subscriptions.push(vscode.debug.registerDebugAdapterDescriptorFactory("apl", {
      createDebugAdapterDescriptor: () => {
        const dap = dapCommand(settingsOf(vscode), foldersOf(vscode), process.env);
        if (!dap) {
          noHome(vscode);
          return undefined;
        }
        return new vscode.DebugAdapterExecutable(dap.command, dap.args, dap.options);
      },
    }));
  }

  context.subscriptions.push(vscode.commands.registerCommand("apl.wordSearch", async () => {
    const editor = vscode.window.activeTextEditor;
    let word = "";
    if (editor && editor.document.languageId === "apl") {
      const selection = editor.selection;
      if (!selection.isEmpty) {
        word = editor.document.getText(selection);
      } else {
        const range = editor.document.getWordRangeAtPosition(selection.active);
        if (range) word = editor.document.getText(range);
      }
    }
    if (!word.trim()) {
      word = (await vscode.window.showInputBox({
        prompt: "اكتب كلمة عربية للبحث في كلمات المكتبات",
        placeHolder: "اقرأ_ملف_csv",
      })) || "";
    }
    word = word.trim();
    if (!word) return;
    if (!channel) channel = vscode.window.createOutputChannel("APL: بحث الكلمات");
    channel.clear();
    channel.appendLine("> عمار بحث-كلمة " + word);
    channel.appendLine("");
    channel.show(true);
    const run = searchCommand(settingsOf(vscode), foldersOf(vscode), process.env, word);
    if (!run) noHome(vscode);
    else await runInChannel(vscode, run);
    const open = await vscode.window.showInformationMessage(
      "بحث «" + word + "»", "افتح البحث في المختبر");
    if (open) vscode.env.openExternal(vscode.Uri.parse(playgroundUrl(word)));
  }));

  const cfg = vscode.workspace.getConfiguration("apl");
  if (!cfg.get("server.enabled", true)) return;
  const { LanguageClient } = require("vscode-languageclient/node");
  const run = serverCommand(settingsOf(vscode), foldersOf(vscode), process.env);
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
  if (channel) channel.dispose();
  channel = null;
  return client ? client.stop() : undefined;
}

module.exports = {
  activate, deactivate, findHome, serverCommand,
  cliCommand, runCommand, searchCommand, dapCommand, playgroundUrl, shellWord,
};
