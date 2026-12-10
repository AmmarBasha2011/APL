// Checks the VS Code extension's server lookup, then talks LSP to the exact command it would start.
const path = require("path"), { spawn } = require("child_process");
const ext = require(path.join(process.argv[2], "extension.js"));
const repo = process.argv[3];
const out = [];
const ok = (n, c, d) => out.push({ n, ok: !!c, d: c ? "" : String(d) });
const has = (set) => (p) => set.has(p);
const good = new Set(["/h/apl.py", "/h/editors/lsp/apl_lsp.py"].map((p) => path.normalize(p)));
ok("setting wins", ext.findHome({ home: "/h" }, [], {}, has(good), "/nohome") === "/h");
ok("APL_HOME env is used", ext.findHome({}, [], { APL_HOME: "/h" }, has(good), "/nohome") === "/h");
ok("a workspace folder with APL is used", ext.findHome({}, ["/x", "/h"], {}, has(good), "/nohome") === "/h");
ok("nothing found gives null (syntax-only mode)", ext.serverCommand({}, ["/x"], {}, has(new Set()), "/nohome") === null);
const cmd = ext.serverCommand({}, [repo], {});
ok("real repo: command points at apl_lsp.py", cmd && cmd.args[0].endsWith(path.join("editors", "lsp", "apl_lsp.py")), JSON.stringify(cmd));
// الأوامر: نفس الـCLI اللي المستخدم بيعرفه، ومسار المشروع، ولينك المختبر.
const run = ext.runCommand({}, [repo], {}, path.join(repo, "programs", "أهلاً.apl"));
ok("run command uses apl.py and the file", run && run.line.includes("apl.py") && run.line.includes("أهلاً.apl"), JSON.stringify(run));
ok("run command starts in the file's folder", run && run.cwd === path.join(repo, "programs"), JSON.stringify(run));
const spaced = ext.runCommand({}, [repo], {}, path.join(repo, "my programs", "أهلاً.apl"));
ok("a path with a space is quoted", spaced && spaced.line.includes('"'), JSON.stringify(spaced));
ok("run command carries APL_HOME", run && run.env.APL_HOME === path.normalize(repo), JSON.stringify(run));
const search = ext.searchCommand({}, [repo], {}, "اقرأ_ملف_csv");
ok("search command asks the CLI for بحث-كلمة", search && search.line.includes("بحث-كلمة") && search.line.includes("اقرأ_ملف_csv"), JSON.stringify(search));
ok("both commands give null when APL is missing", ext.runCommand({}, [], {}, "/x/a.apl", has(new Set()), "/nohome") === null && ext.searchCommand({}, [], {}, "كلمة", has(new Set()), "/nohome") === null);
ok("the playground link carries the word", ext.playgroundUrl("اقرأ ملف") === "https://ammarbasha2011.github.io/APL/playground/#q=" + encodeURIComponent("اقرأ ملف"), ext.playgroundUrl("اقرأ ملف"));
// المصحح: الأمر اللي VS Code هيشغّله، وبيتكلم DAP فعلًا.
const dap = ext.dapCommand({}, [repo], {});
ok("dap command runs apl.py dap", dap && dap.args[0].endsWith("apl.py") && dap.args[1] === "dap", JSON.stringify(dap));
ok("dap command carries APL_HOME", dap && dap.options.env.APL_HOME === path.normalize(repo), JSON.stringify(dap));
ok("dap command gives null when APL is missing", ext.dapCommand({}, [], {}, has(new Set()), "/nohome") === null);

function frame(o) { const b = Buffer.from(JSON.stringify(o)); return Buffer.concat([Buffer.from(`Content-Length: ${b.length}\r\n\r\n`), b]); }
const p = spawn(cmd.command, cmd.args, cmd.options);
let buf = Buffer.alloc(0); const msgs = [];
p.stdout.on("data", (d) => { buf = Buffer.concat([buf, d]);
  for (;;) { const i = buf.indexOf("\r\n\r\n"); if (i < 0) break; const n = +/Content-Length: (\d+)/.exec(buf.slice(0, i).toString())[1];
    if (buf.length < i + 4 + n) break; msgs.push(JSON.parse(buf.slice(i + 4, i + 4 + n).toString())); buf = buf.slice(i + 4 + n); } });
const send = (o) => p.stdin.write(frame(o));
send({ jsonrpc: "2.0", id: 1, method: "initialize", params: { rootUri: null, capabilities: {} } });
send({ jsonrpc: "2.0", method: "textDocument/didOpen", params: { textDocument: { uri: "file:///t.apl", languageId: "apl", version: 1, text: "لو صح\n" } } });
setTimeout(() => {
  const init = msgs.find((m) => m.id === 1), diag = msgs.find((m) => m.method === "textDocument/publishDiagnostics");
  ok("server answers initialize with completion and hover", init && init.result.capabilities.completionProvider && init.result.capabilities.hoverProvider, JSON.stringify(init));
  ok("a broken file gets the compiler's Arabic error", diag && diag.params.diagnostics.length > 0 && /[\u0600-\u06FF]/.test(diag.params.diagnostics[0].message), JSON.stringify(diag));
  p.kill();

  // نفس الأمر اللي VS Code بيشغّله للمصحح، وبنسأله initialize على نفس البروتوكول.
  const dp = spawn(dap.command, dap.args, dap.options);
  let dbuf = Buffer.alloc(0);
  const dmsgs = [];
  dp.stdout.on("data", (d) => {
    dbuf = Buffer.concat([dbuf, d]);
    for (;;) {
      const i = dbuf.indexOf("\r\n\r\n");
      if (i < 0) break;
      const n = +/Content-Length: (\d+)/.exec(dbuf.slice(0, i).toString())[1];
      if (dbuf.length < i + 4 + n) break;
      dmsgs.push(JSON.parse(dbuf.slice(i + 4, i + 4 + n).toString()));
      dbuf = dbuf.slice(i + 4 + n);
    }
  });
  dp.stdin.write(frame({ seq: 1, type: "request", command: "initialize", arguments: { adapterID: "apl" } }));
  setTimeout(() => {
    const hello = dmsgs.find((m) => m.type === "response" && m.command === "initialize");
    ok("the debug adapter answers initialize", hello && hello.success && hello.body.supportsConfigurationDoneRequest, JSON.stringify(hello));
    dp.kill();
    for (const r of out) console.log(JSON.stringify(r));
    process.exit(out.every((r) => r.ok) ? 0 : 1);
  }, 3000);
}, 4000);
