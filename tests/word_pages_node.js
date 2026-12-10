// Runs the word index page's script in node and prints what each query finds.
// Usage: node tests/word_pages_node.js <word pages folder> <query> [<query> ...]
const fs = require('fs'), path = require('path');
const dir = process.argv[2], queries = process.argv.slice(3);
const html = fs.readFileSync(path.join(dir, 'index.html'), 'utf8');
const script = html.match(/<script>([\s\S]*)<\/script>/)[1];
const input = { value: '', addEventListener() {} };
const out = { innerHTML: '' };
global.document = { getElementById: (id) => (id === 'q' ? input : out) };
const fn = new Function(script + '\nreturn {render, norm, WORDS};');
const api = fn();
for (const q of queries) {
  out.innerHTML = '';
  api.render(q);
  const hits = [...out.innerHTML.matchAll(/<a href="([^"]+)">([^<]+)<\/a>/g)]
    .map(m => ({ url: m[1], word: m[2] }))
    .slice(0, 5);
  const total = (out.innerHTML.match(/class="item"/g) || []).length;
  console.log(JSON.stringify({ q, total, top: hits }));
}
