// Checks of the visits collector (Code.gs), run with: node scripts/visits/collector.qa.mjs
// Google's services are replaced by small stand-ins, so the script's own rules are what is tested:
// which notes it accepts, what it writes, the daily cap, the week a row belongs to.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = dirname(fileURLToPath(import.meta.url));
const code = readFileSync(join(here, 'Code.gs'), 'utf8');

function collector({ locked = false } = {}) {
  const rows = [], props = {};
  const sheet = { appendRow: r => rows.push(r), getLastRow: () => rows.length + 1 };
  const world = {
    console: { error() {} },
    ContentService: { createTextOutput: text => ({ text }) },
    LockService: { getScriptLock: () => ({ tryLock: () => !locked, releaseLock() {} }) },
    PropertiesService: { getScriptProperties: () => ({
      getProperty: k => (k in props ? props[k] : null),
      setProperties: o => Object.assign(props, o),
    }) },
    SpreadsheetApp: { getActiveSpreadsheet: () => ({ getSheetByName: name => (name === 'Visits' ? sheet : null) }) },
  };
  vm.createContext(world);
  vm.runInContext(code, world);
  const post = body => world.doPost({ postData: { contents: typeof body === 'string' ? body : JSON.stringify(body) } });
  return { world, rows, props, post };
}

const view = { t: 'view', p: '/en/robey/', e: '1', r: 'l.instagram.com', s: '', a: '', l: 'ko-KR', d: 'phone', z: 'Asia/Seoul', to: '' };
let checks = 0;
const ok = (name, fn) => { fn(); checks++; console.log('ok  ' + name); };

ok('a page seen becomes one row, in the order of the columns', () => {
  const c = collector();
  assert.equal(c.post(view).text, 'ok');
  assert.equal(c.rows.length, 1);
  const [when, week, kind, page, visit, source, from, language, device, zone, to] = c.rows[0];
  assert.ok(typeof when.getTime === 'function' && typeof week.getTime === 'function');   // two dates
  assert.ok(week.getTime() <= when.getTime() && when.getTime() - week.getTime() < 7 * 86400000);
  assert.deepEqual([kind, page, visit, source, from, language, device, zone, to],
    ['view', '/en/robey/', 1, 'instagram', 'l.instagram.com', 'ko-KR', 'phone', 'Asia/Seoul', '']);
  assert.equal(c.rows[0].length, c.world.COLUMNS.length);
});

ok('every kind of note the website sends is accepted', () => {
  const c = collector();
  const notes = [
    { t: 'door', p: '/', e: '1', r: '', d: 'desktop', l: 'fr', z: 'Europe/Paris' },
    { t: 'door', p: '/calendar/', e: '1', a: 'instagram', d: 'phone' },
    { t: 'view', p: '/ko/', d: 'phone' },
    { t: 'view', p: '/n/namsan/', e: '1', d: 'phone', l: 'zh-Hans-CN', z: 'America/Argentina/Buenos_Aires' },
    { t: 'view', p: '/404', d: 'desktop', to: '/n/namsam/' },
    { t: 'out', p: '/en/robey/', d: 'phone', to: 'smartstore.naver.com/studiomonjo/products/12345' },
    { t: 'out', p: '/fr/', d: 'desktop', to: 'www.instagram.com/studio.monjo/' },
    { t: 'cal', p: '/en/dates/', d: 'phone', to: '/calendar/gwanghwamun-market-2026-season-2-en.ics' },
    { t: 'form', p: '/ko/company-editions/', d: 'desktop' },
    { t: 'view', p: '/en/', e: '1', s: 'newsletter_2026-12', d: 'tablet', z: 'UTC' },
  ];
  notes.forEach(n => c.post(n));
  assert.equal(c.rows.length, notes.length);
});

ok('a note with anything unexpected in it is dropped whole', () => {
  const c = collector();
  const bad = [
    '', 'not json', '[]', 'null', '42', '"text"',
    { ...view, p: '=IMPORTXML("https://example.com","//a")' },
    { ...view, p: '/en/robey/../../x' },
    { ...view, p: 'https://evil.example/' },
    { ...view, p: '/de/' },
    { ...view, r: '=1+1' },
    { ...view, r: '-cmd' },
    { ...view, r: 'a b.com' },
    { ...view, s: '+SUM(A1:A9)' },
    { ...view, s: '@import' },
    { ...view, a: 'tiktok' },
    { ...view, l: '=x' },
    { ...view, d: 'watch' },
    { ...view, z: '=HYPERLINK("x")' },
    { ...view, to: '=cmd|x' },
    { ...view, to: '/somewhere' },                       // only the page not found may say where
    { ...view, t: 'delete' },
    { ...view, e: 'yes' },
    { ...view, e: 1 },                                   // a number where text is expected
    { ...view, r: ['a.com'] },
    { ...view, extra: 'x' },                             // a value no note has
    { t: 'out', p: '/en/', d: 'phone' },                 // a link followed, to nowhere
    { t: 'out', p: '/en/', d: 'phone', to: 'javascript:alert(1)' },
    { t: 'cal', p: '/en/dates/', d: 'phone', to: '/calendar/../x.ics' },
    { p: '/en/', d: 'phone' },                           // no kind
    { t: 'view', d: 'phone' },                           // no page... the empty page is not the home page
    { ...view, l: 'x'.repeat(700) },                     // too long
  ];
  bad.forEach(b => assert.equal(c.post(b).text, 'ok'));  // the answer never says what happened
  assert.equal(c.rows.length, 0);
});

ok('no accepted value can begin a formula', () => {
  const c = collector();
  for (const key of Object.keys(c.world.RULES)) {
    for (const lead of ['=', '+', '-', '@', '\t', '\n', ' ', "'"]) {
      for (const tail of ['', 'a', '1', '/en/', 'view', 'phone']) {
        assert.equal(c.world.RULES[key].test(lead + tail), false, `${key} accepts a value beginning with ${JSON.stringify(lead)}`);
      }
    }
  }
});

ok('a visit is named after where it came from', () => {
  const { world } = collector();
  const name = o => world.source({ s: '', a: '', r: '', ...o });
  assert.equal(name({}), 'direct');
  assert.equal(name({ r: 'l.instagram.com' }), 'instagram');
  assert.equal(name({ r: 'm.search.naver.com' }), 'naver');
  assert.equal(name({ r: 'naver.me' }), 'naver');
  assert.equal(name({ r: 'www.google.co.kr' }), 'google');
  assert.equal(name({ r: 'google.com' }), 'google');
  assert.equal(name({ r: 'search.daum.net' }), 'daum');
  assert.equal(name({ r: 't.co' }), 'x');
  assert.equal(name({ r: 'www.example.org' }), 'example.org');
  assert.equal(name({ r: 'notgoogle.com' }), 'notgoogle.com');
  assert.equal(name({ a: 'kakaotalk' }), 'kakaotalk');
  assert.equal(name({ a: 'kakaotalk', s: 'card' }), 'card');          // what the link says comes first
  const c = collector();
  c.post({ t: 'view', p: '/en/story/', r: '', d: 'phone' });           // a page inside a visit names no source
  assert.equal(c.rows[0][4], 0);
  assert.equal(c.rows[0][5], '');
});

ok('weeks run Monday to Sunday, Seoul time', () => {
  const { world } = collector();
  const week = iso => world.monday(new Date(iso)).toISOString();
  assert.equal(week('2026-12-14T03:00:00Z'), '2026-12-13T15:00:00.000Z');   // Monday noon in Seoul: this Monday, 00:00 Seoul
  assert.equal(week('2026-12-13T14:59:00Z'), '2026-12-06T15:00:00.000Z');   // Sunday 23:59 in Seoul: the Monday before
  assert.equal(week('2026-12-13T15:00:00Z'), '2026-12-13T15:00:00.000Z');   // Monday 00:00 in Seoul
  assert.equal(week('2026-12-31T16:00:00Z'), '2026-12-27T15:00:00.000Z');   // Friday 1 January 2027 in Seoul: Monday 28 December
  assert.equal(world.day(new Date('2026-12-14T15:30:00Z')), '2026-12-15');
});

ok('past the daily cap nothing more is written, and the count starts again the next day', () => {
  const c = collector();
  c.world.DAILY_CAP = 3;
  for (let i = 0; i < 10; i++) c.post(view);
  assert.equal(c.rows.length, 3);
  c.props.day = '2000-01-01';                                           // yesterday's count
  c.post(view);
  assert.equal(c.rows.length, 4);
  assert.equal(c.props.count, '1');
});

ok('a note that cannot take its turn is dropped, not written twice', () => {
  const c = collector({ locked: true });
  c.post(view);
  assert.equal(c.rows.length, 0);
});

ok('it only receives: asking it for anything returns "ok"', () => {
  const c = collector();
  assert.equal(c.world.doGet({ parameter: { sheet: 'Visits' } }).text, 'ok');
  assert.equal(c.world.doPost(undefined).text, 'ok');
  assert.equal(c.world.doPost({}).text, 'ok');
});

// A stand-in spreadsheet that remembers what setup() does to each tab.
function workbook() {
  const tabs = {};
  const tab = name => {
    const log = { cleared: 0, removed: 0, formulas: {}, headings: [] };
    const range = (...at) => {
      const r = {};
      for (const m of ['setNumberFormat', 'setFontWeight', 'setWrap', 'setNote']) r[m] = () => r;
      r.setValues = v => { log.headings = v[0]; return r; };
      r.setFormula = f => { log.formulas[at[0]] = f; return r; };
      r.setFormulas = f => { f[0].forEach((one, i) => { log.formulas[i] = one; }); return r; };
      return r;
    };
    return { log, getRange: range, clear: () => { log.cleared++; }, setFrozenRows() {}, setFrozenColumns() {}, getLastRow: () => 5 };
  };
  const ss = {
    setSpreadsheetTimeZone() {}, setSpreadsheetLocale() {},
    getSheetByName: name => tabs[name] || null,
    insertSheet: name => (tabs[name] = tab(name)),
    deleteSheet: sheet => { sheet.log.removed++; },
    getSheets: () => Object.values(tabs),
  };
  return { ss, tabs };
}

ok('making the tabs again keeps the visits, and each week is compared with the calendar week before', () => {
  const { world } = collector();
  const { ss, tabs } = workbook();
  world.SpreadsheetApp = { getActiveSpreadsheet: () => ss };
  world.setup();
  world.setup();
  assert.equal(tabs.Visits.log.cleared, 0);
  assert.equal(tabs.Visits.log.removed, 0);
  assert.deepEqual(Object.keys(tabs.Visits.log.formulas), []);
  const { headings, formulas } = tabs.Weeks.log;
  const compared = formulas[headings.indexOf('Against the week before')];
  assert.match(compared, /COUNTIFS\(Visits!B:B,A2:A400-7,Visits!E:E,1\)/);   // seven days earlier
  assert.doesNotMatch(compared, /B3:B401/);                                  // never the next line down
  assert.equal(compared, '=ARRAYFORMULA(IF(A2:A400="",,IFERROR(B2:B400/COUNTIFS(Visits!B:B,A2:A400-7,Visits!E:E,1)-1,)))');
});

console.log(`\n${checks} checks passed.`);
