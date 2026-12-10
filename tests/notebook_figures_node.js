// يقرا صفحة HTML مصدّرة من دفتر، وبيطلّع الأشكال اللي فيها كـ JSON.
// الاستخدام: node tests/notebook_figures_node.js <page.html>
//
// الفكرة إن الاختبار بيتأكد من اللي الصفحة بتحمله فعلاً: كل <figure> جوه
// <body>، والـ<img> اللي جواها شايل SVG مضمّن بيتفك ويترسم، مش نص مكتوب في
// الصفحة بالغلط. اللي بيتأكد من الشكل نفسه (عدد الخطوط والدواير والكلام) هنا،
// والقرار النهائي في tests/test_notebook.py.
const fs = require('fs');

const file = process.argv[2];
if (!file) {
  console.log(JSON.stringify({ error: 'مفيش ملف' }));
  process.exit(2);
}
const html = fs.readFileSync(file, 'utf8');

function attr(tag, name) {
  const m = tag.match(new RegExp(name + '="([^"]*)"'));
  return m ? m[1] : '';
}

function decodeEntities(text) {
  return text.replace(/&quot;/g, '"').replace(/&#x27;|&#39;/g, "'")
             .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
}

const body = html.match(/<body\b[^>]*>([\s\S]*)<\/body>/);
const bodyTag = html.match(/<body\b[^>]*>/);
const bodyDir = bodyTag ? attr(bodyTag[0], 'dir') : '';
const htmlTag = html.match(/<html\b[^>]*>/);
const htmlDir = htmlTag ? attr(htmlTag[0], 'dir') : '';

const figures = [];
const figureRe = /<figure\b[^>]*>([\s\S]*?)<\/figure>/g;
let match;
while ((match = figureRe.exec(body ? body[1] : html)) !== null) {
  const inner = match[1];
  const imgTag = inner.match(/<img\b[^>]*>/);
  const capTag = inner.match(/<figcaption>([\s\S]*?)<\/figcaption>/);
  const entry = {
    inBody: Boolean(body),
    alt: imgTag ? decodeEntities(attr(imgTag[0], 'alt')) : '',
    caption: capTag ? decodeEntities(capTag[1]) : '',
    srcPrefix: '',
    svg: null,
    svgError: '',
    bytes: 0,
  };
  const src = imgTag ? decodeEntities(attr(imgTag[0], 'src')) : '';
  const svgPrefix = 'data:image/svg+xml;base64,';
  if (src.startsWith(svgPrefix)) {
    entry.srcPrefix = 'svg';
    const raw = Buffer.from(src.slice(svgPrefix.length), 'base64');
    entry.bytes = raw.length;
    entry.svg = raw.toString('utf8');
  } else if (src.startsWith('data:image/')) {
    entry.srcPrefix = src.slice(0, src.indexOf(';'));
    const raw = Buffer.from(src.slice(src.indexOf(',') + 1), 'base64');
    entry.bytes = raw.length;
  } else {
    entry.svgError = 'مفيش صورة مضمّنة في الـfigure';
  }
  figures.push(entry);
}

function count(svg, tag) {
  const found = svg.match(new RegExp('<' + tag + '\\b', 'g'));
  return found ? found.length : 0;
}

for (const figure of figures) {
  if (!figure.svg) continue;
  figure.shapes = {
    line: count(figure.svg, 'line'),
    circle: count(figure.svg, 'circle'),
    rect: count(figure.svg, 'rect'),
    text: count(figure.svg, 'text'),
  };
  figure.viewBox = attr(figure.svg.match(/<svg\b[^>]*>/)[0], 'viewBox');
  figure.labels = [...figure.svg.matchAll(/<text\b[^>]*>([\s\S]*?)<\/text>/g)]
    .map((item) => decodeEntities(item[1]));
  figure.fills = [...figure.svg.matchAll(/fill="([^"]*)"/g)].map((item) => item[1]);
}

console.log(JSON.stringify({ htmlDir, bodyDir, figures }, null, 2));
