// Runs the search page's script in node against a built page folder and prints top libraries.
// Usage: node tests/search_page_node.js <page folder> <query> [<query> ...]
const fs = require('fs'), path = require('path');
const dir = process.argv[2], queries = process.argv.slice(3);
const html = fs.readFileSync(path.join(dir, 'index.html'), 'utf8');
const script = html.match(/<script>([\s\S]*)<\/script>/)[1];
const el = { value: '', innerHTML: '', addEventListener() {} };
global.location = { search: '' };
global.URLSearchParams = URLSearchParams;
global.document = { getElementById: () => el };
global.fetch = async (u) => {
  const f = path.join(dir, u);
  if (!fs.existsSync(f)) return { ok: false };
  const read = () => fs.readFileSync(f, 'utf8');
  return { ok: true, json: async () => JSON.parse(read()), text: async () => read() };
};
global.setTimeout = setTimeout;
const fn = new Function(script + '\nreturn {run, search, tokens, variants, norm, setMeta:(m)=>{META=m}, out};');
(async () => {
  const api = fn();
  for (const q of queries) {
    el.value = q; el.innerHTML = '';
    await api.run();
    const names = [...el.innerHTML.matchAll(/<b>([^<]+)<\/b>/g)].map(m => m[1]).slice(0, 5);
    console.log(JSON.stringify({ q, top: names }));
  }
})().catch(e => { console.error('ERR', e); process.exit(1); });
