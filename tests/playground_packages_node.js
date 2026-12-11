// Runs the playground's installPackage() in node.
// Usage: node tests/playground_packages_node.js <index.html> [--real <pyodide dir>]
// Without --real it uses a fake Pyodide that records what the page asks for.
// With --real it loads a real Pyodide, builds a tiny wheel, serves it over a
// local HTTP port and installs it through micropip for real (needs network once
// to fetch micropip itself), then imports it from an APL program.
const fs = require('fs');
const [file, flag, pyodideDir] = process.argv.slice(2);
const html = fs.readFileSync(file, 'utf8');
const script = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1])
  .find((s) => s.includes('async function installPackage'));
const start = script.indexOf('const PACKAGE_SPEC');
const end = script.indexOf('async function boot()');
const code = script.slice(start, end);
const api = new Function(code + '\nreturn {installPackage, PACKAGE_SPEC};')();

async function fake() {
  const calls = [];
  const pyodide = {
    loadPackage: async (name) => { calls.push('load:' + name); },
    pyimport: (name) => ({
      install: async (spec) => { calls.push('install:' + spec); },
      destroy: () => calls.push('destroy'),
    }),
  };
  const out = { calls: [], rejected: [] };
  await api.installPackage(pyodide, ' numpy ');
  out.calls = calls.slice();
  for (const bad of ['', 'http://evil.example/x.whl', '../x', 'emfs:/tmp/x.whl', 'a b', '-e x']) {
    let failed = false;
    try { await api.installPackage(pyodide, bad); } catch (e) { failed = /اسم الحزمة/.test(e.message); }
    out.rejected.push(failed);
  }
  out.noExtraCalls = calls.length === out.calls.length;
  let pinned = false;
  try { await api.installPackage(pyodide, 'six==1.16.0'); pinned = calls.includes('install:six==1.16.0'); } catch (e) { /* the package is expected to be rejected */ }
  out.pinned = pinned;
  console.log(JSON.stringify(out));
}

async function real() {
  const { loadPyodide } = await import(pyodideDir + '/pyodide.mjs');
  const http = require('http');
  const { execFileSync } = require('child_process');
  const os = require('os'), path = require('path');
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'apl-wheel-'));
  fs.mkdirSync(path.join(tmp, 'aplpkgdemo'));
  fs.writeFileSync(path.join(tmp, 'aplpkgdemo', '__init__.py'), 'def triple(x):\n    return x * 3\n');
  fs.writeFileSync(path.join(tmp, 'setup.py'),
    "from setuptools import setup\nsetup(name='aplpkgdemo', version='1.0', packages=['aplpkgdemo'])\n");
  execFileSync('python3', ['setup.py', '-q', 'bdist_wheel', '-d', 'dist'], { cwd: tmp });
  const wheel = fs.readdirSync(path.join(tmp, 'dist'))[0];
  const server = http.createServer((req, res) => {
    res.setHeader('Access-Control-Allow-Origin', '*');
    res.end(fs.readFileSync(path.join(tmp, 'dist', wheel)));
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const url = 'http://127.0.0.1:' + server.address().port + '/' + wheel;
  const pyodide = await loadPyodide();
  // The real installPackage, but the spec is the local wheel's URL, so the test
  // does not depend on PyPI: validation is bypassed on purpose for this call only.
  const real = new Function(code.replace(/PACKAGE_SPEC\.test\(spec\)/, 'true') +
                            '\nreturn installPackage;')();
  await real(pyodide, url);
  const result = pyodide.runPython('import aplpkgdemo\naplpkgdemo.triple(14)');
  server.close();
  console.log(JSON.stringify({ result }));
}

(flag === '--real' ? real() : fake()).catch((e) => { console.error('ERR', e); process.exit(1); });
