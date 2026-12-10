// بيشغّل جزء الدروس من صفحة المختبر في node على DOM وهمي ومخزن وهمي.
// الاستخدام: node tests/playground_lessons_node.js <index.html> <lessons.json>
//
// اللي بيتأكد منه: الدروس بتتحمّل من lessons.json، واللي بيتعرض هو نص الدرس
// وكوده، وزرار «شغّل» بيحط الكود في المحرر ويشغّل، و«خلصت» بيحفظ التقدم،
// والتقدم ده بيفضل موجود بعد ما الصفحة تتفتح تاني.
const fs = require('fs');

const [pagePath, lessonsPath] = process.argv.slice(2);
const html = fs.readFileSync(pagePath, 'utf8');
const lessonsJson = fs.readFileSync(lessonsPath, 'utf8');
const lessons = JSON.parse(lessonsJson).lessons;

const start = html.indexOf('// --- دروس المختبر');
const end = html.indexOf('// --- آخر دروس المختبر ---');
if (start < 0 || end < 0) {
  console.log(JSON.stringify({ error: 'مفيش علامات الدروس في الصفحة' }));
  process.exit(1);
}
const code = html.slice(start, end);

function element() {
  return {
    textContent: '', innerHTML: '', hidden: false, value: '',
    handlers: {},
    addEventListener(type, fn) { this.handlers[type] = fn; },
    click() { if (this.handlers.click) this.handlers.click({ target: this }); },
  };
}

// مخزن واحد بيتشارك بين "تحميلين" للصفحة، عشان يتأكد إن التقدم بيفضل.
function storageFrom(store) {
  return {
    getItem: (key) => (Object.prototype.hasOwnProperty.call(store, key) ? store[key] : null),
    setItem: (key, value) => { store[key] = String(value); },
    removeItem: (key) => { delete store[key]; },
  };
}

function load(store, fetchImpl) {
  const elements = {};
  for (const id of ['lessonlist', 'lessonprogress', 'lessonbody', 'lessontitle', 'lessontext',
                    'lessoncode', 'lessonexercise', 'lessonrun', 'lessondone']) {
    elements[id] = element();
  }
  const document = { getElementById: (id) => elements[id] || element() };
  const sourceBox = element();
  const runs = [];
  const api = new Function('document', 'localStorage', 'fetch', 'sourceBox', 'run',
    code + '\nreturn {loadLessons, openLesson, markLessonDone, runLesson, ' +
    'lessons: () => lessonData, current: () => lessonCurrent};')(
    document, storageFrom(store), fetchImpl, sourceBox, () => runs.push(sourceBox.value));
  return { api, elements, sourceBox, runs };
}

function fetchOk(url) {
  return Promise.resolve({
    ok: true,
    json: async () => JSON.parse(lessonsJson),
    text: async () => lessonsJson,
    url,
  });
}

function fetchFails() {
  return Promise.reject(new Error('مفيش نت'));
}

async function main() {
  const out = {};
  const store = {};

  const first = load(store, fetchOk);
  await first.api.loadLessons();
  out.loaded = first.api.lessons().length;
  out.progressAtStart = first.elements.lessonprogress.textContent;
  out.listItems = (first.elements.lessonlist.innerHTML.match(/<button /g) || []).length;
  out.autoOpened = !first.elements.lessonbody.hidden;
  out.firstTitle = first.elements.lessontitle.textContent;
  out.firstCodeMatches = first.elements.lessoncode.textContent === lessons[0].code;

  first.api.openLesson(2);
  out.thirdTitle = first.elements.lessontitle.textContent;
  out.thirdTextMatches = first.elements.lessontext.textContent === lessons[2].text;
  out.thirdCodeMatches = first.elements.lessoncode.textContent === lessons[2].code;
  out.exerciseShown = first.elements.lessonexercise.textContent.includes(lessons[2].exercise);

  first.api.runLesson();
  out.ranCode = first.runs.length === 1 && first.sourceBox.value === lessons[2].code;

  first.api.markLessonDone();
  out.savedAfterDone = store['apl.playground.lessons'] || '';
  out.progressAfterDone = first.elements.lessonprogress.textContent;
  out.advancedTo = first.api.current();
  out.doneMarked = first.elements.lessonlist.innerHTML.includes('class="done"');

  // الصفحة بتتفتح تاني: نفس المخزن، DOM جديد
  const second = load(store, fetchOk);
  await second.api.loadLessons();
  out.progressAfterReload = second.elements.lessonprogress.textContent;
  out.reloadOpened = second.api.current();
  out.reloadKeepsDone = second.elements.lessonlist.innerHTML.includes('class="done"');

  const offline = load({}, fetchFails);
  await offline.api.loadLessons();
  out.offlineMessage = offline.elements.lessonprogress.textContent;

  console.log(JSON.stringify(out));
}

main().catch((error) => {
  console.error('ERR', error);
  process.exit(1);
});
