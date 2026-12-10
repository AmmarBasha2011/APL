// Runs a generated page's own script in node against a small DOM built from its markup.
// Usage: node tests/pages_dom_node.js examples <page.html> [<query>]
//        node tests/pages_dom_node.js store <page.html> [<query>] [<sort>]
const fs = require('fs');
const [mode, file, query = '', sortMode = ''] = process.argv.slice(2);
const html = fs.readFileSync(file, 'utf8');
const script = [...html.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)].map((m) => m[1]).pop();

function decode(text) {
  return text.replace(/&quot;/g, '"').replace(/&#x27;|&#39;/g, "'")
             .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
}

function attributes(tag) {
  const found = {};
  for (const m of tag.matchAll(/data-([a-z-]+)="([^"]*)"/g)) found[m[1]] = decode(m[2]);
  return found;
}

function cardElements() {
  const cards = [];
  for (const m of html.matchAll(/<(?:article|div)\b[^>]*class="card[^"]*"[^>]*>/g)) {
    cards.push({ dataset: attributes(m[0]), style: {}, hidden: false, className: 'card',
                 children: [], textContent: '', appendChild() {} });
  }
  return cards;
}

const cards = cardElements();
const input = (value) => ({ value, handlers: {},
  addEventListener(type, fn) { this.handlers[type] = fn; } });
const q = input('');
const sort = input('name');
const count = { textContent: '' };
const grid = { children: cards,
  appendChild(card) {
    this.children = this.children.filter((item) => item !== card).concat([card]);
  } };
const byId = { q, sort, count, grid };

global.document = {
  getElementById: (id) => byId[id] || { textContent: '', value: '', children: [] },
  querySelectorAll: (selector) => (selector === '.card' ? cards : []),
};
global.setTimeout = setTimeout;
global.navigator = { clipboard: { writeText: async () => {} } };

new Function(script)();

const visible = () => cards.filter((card) => card.style.display !== 'none' && !card.hidden)
  .map((card) => card.dataset.search || card.dataset.name);

q.value = query;
if (q.handlers.input) q.handlers.input();
if (sortMode) {
  sort.value = sortMode;
  if (sort.handlers.change) sort.handlers.change();
}
const order = mode === 'store' ? grid.children.map((card) => card.dataset.name) : [];
console.log(JSON.stringify({ total: cards.length, visible: visible(), count: count.textContent,
                             order, scripts: 1 }));
