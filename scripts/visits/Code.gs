/**
 * @OnlyCurrentDoc
 *
 * Studio Monjo · the visits collector.
 *
 * The website sends one short note per page a visitor opens (which page, where they came from, their language,
 * phone or computer). This script checks the note and writes it as one row of the tab "Visits" of the
 * spreadsheet it lives in. The tab "Weeks" adds the rows up, one line per week.
 *
 * What keeps it safe:
 *   1. The line "@OnlyCurrentDoc" above: Google gives this script the one spreadsheet it lives in, nothing else.
 *   2. Every value of a note is checked against a strict pattern before it is written. A note with anything else in it
 *      is dropped whole. No value can begin with =, +, - or @, so none can become a formula, and the columns are
 *      plain text besides.
 *   3. At most DAILY_CAP rows a day. Past that, nothing more is written until the next day (Seoul time).
 *   4. It only receives. It answers "ok" to everything and never returns anything from the spreadsheet.
 *
 * Nothing about a person is kept: no name, no address of their device, no cookie.
 *
 * The source lives in the website's repository (scripts/visits/Code.gs), with its tests (collector.qa.mjs).
 * To install: paste this file in the spreadsheet's Apps Script editor, run setup() once, then deploy as a web app
 * (run as: me, access: anyone).
 */

var TAB = 'Visits';
var ZONE = 'Asia/Seoul';
var SEOUL = 9 * 3600000;          // Seoul is nine hours ahead of UTC all year
var DAILY_CAP = 5000;
var MAX_ROWS = 400000;
var LONGEST = 600;                // characters in a note
var COLUMNS = ['When', 'Week of', 'Kind', 'Page', 'Visit', 'Source', 'From', 'Language', 'Device', 'Time zone', 'To'];

// What a note may hold. Each value is text; an absent value counts as empty.
var RULES = {
  t: /^(?:view|door|out|form|cal)$/,                                                  // kind: a page seen, a forwarding page, a link followed out, an enquiry sent, a date added
  p: /^\/(?:(?:en|ko|fr)\/(?:[a-z0-9-]{1,40}\/)?|n\/(?:[a-z0-9-]{1,40}\/)?|calendar\/|404)?$/,   // a page of the site
  e: /^1?$/,                                                                          // "1" when this page begins a visit
  r: /^(?:[a-z0-9](?:[a-z0-9.-]{0,62}[a-z0-9])?)?$/,                                  // the site the visitor came from, its name only
  s: /^(?:[a-z0-9][a-z0-9_.-]{0,31})?$/,                                              // a source the link itself names (?utm_source=)
  a: /^(?:instagram|kakaotalk|naver|facebook|line|linkedin|threads)?$/,               // the app the page was opened in
  l: /^(?:[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,2})?$/,                                // the browser's language
  d: /^(?:phone|tablet|desktop)$/,
  z: /^(?:UTC|[A-Za-z_]{1,20}(?:\/[A-Za-z0-9_+-]{1,30}){1,2})?$/,                     // the device's time zone, a hint of the country
  to: /^(?:[a-z0-9][a-z0-9.-]{0,62})?(?:\/[A-Za-z0-9\/_.~%-]{0,80})?$/                // where a link led, or the address that was not found
};

var NAMES = [
  [/(^|\.)instagram\.com$/, 'instagram'], [/(^|\.)naver\.(com|me)$/, 'naver'], [/(^|\.)kakao\.com$/, 'kakaotalk'],
  [/(^|\.)daum\.net$/, 'daum'], [/(^|\.)google\.[a-z.]{2,6}$/, 'google'], [/(^|\.)bing\.com$/, 'bing'],
  [/(^|\.)duckduckgo\.com$/, 'duckduckgo'], [/(^|\.)linkedin\.com$|^lnkd\.in$/, 'linkedin'],
  [/(^|\.)facebook\.com$|^fb\.me$/, 'facebook'], [/^t\.co$|(^|\.)twitter\.com$|(^|\.)x\.com$/, 'x'],
  [/(^|\.)threads\.(net|com)$/, 'threads'], [/(^|\.)youtube\.com$|^youtu\.be$/, 'youtube']
];


function doPost(e) {
  try {
    keep(e && e.postData ? e.postData.contents : '');
  } catch (err) {
    console.error(err);
  }
  return ContentService.createTextOutput('ok');
}

function doGet() {
  return ContentService.createTextOutput('ok');
}


/** The note as the website sent it, or null if anything in it is not what a note may hold. */
function read(text) {
  if (typeof text !== 'string' || !text || text.length > LONGEST) return null;
  var data;
  try {
    data = JSON.parse(text);
  } catch (err) {
    return null;
  }
  if (!data || typeof data !== 'object' || Array.isArray(data)) return null;
  for (var key in data) {
    if (!Object.prototype.hasOwnProperty.call(RULES, key)) return null;
  }
  var note = {};
  for (var name in RULES) {
    var value = Object.prototype.hasOwnProperty.call(data, name) ? data[name] : '';
    if (typeof value !== 'string' || !RULES[name].test(value)) return null;
    note[name] = value;
  }
  if (note.t === 'out' && !note.to) return null;
  if (note.t === 'cal' && !/^\/calendar\/[a-z0-9-]{1,80}\.ics$/.test(note.to)) return null;
  if ((note.t === 'view' || note.t === 'door' || note.t === 'form') && note.to && note.p !== '/404') return null;
  return note;
}

/** One word for where a visit came from. */
function source(note) {
  if (note.s) return note.s;
  if (note.a) return note.a;
  if (!note.r) return 'direct';
  for (var i = 0; i < NAMES.length; i++) {
    if (NAMES[i][0].test(note.r)) return NAMES[i][1];
  }
  return note.r.replace(/^www\./, '');
}

/** The day in Seoul, as 2026-12-14. */
function day(now) {
  return new Date(now.getTime() + SEOUL).toISOString().slice(0, 10);
}

/** The Monday that begins the week in Seoul, at midnight there. */
function monday(now) {
  var there = new Date(now.getTime() + SEOUL);
  var back = (there.getUTCDay() + 6) % 7;
  return new Date(Date.UTC(there.getUTCFullYear(), there.getUTCMonth(), there.getUTCDate() - back) - SEOUL);
}

function row(note, now) {
  var visit = note.e === '1' ? 1 : 0;
  return [now, monday(now), note.t, note.p, visit, visit ? source(note) : '', note.r, note.l, note.d, note.z, note.to];
}

function keep(text) {
  var note = read(text);
  if (!note) return false;
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return false;
  try {
    var now = new Date(), store = PropertiesService.getScriptProperties(), today = day(now);
    var seen = store.getProperty('day') === today ? Number(store.getProperty('count')) || 0 : 0;
    if (seen >= DAILY_CAP) return false;
    var sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(TAB);
    if (!sheet || sheet.getLastRow() >= MAX_ROWS) return false;
    sheet.appendRow(row(note, now));
    store.setProperties({day: today, count: String(seen + 1)});
    return true;
  } finally {
    lock.releaseLock();
  }
}


/** Run once from the editor: makes the tabs, their headings and the weekly table. Safe to run again; it keeps the rows. */
function setup() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  ss.setSpreadsheetTimeZone(ZONE);
  ss.setSpreadsheetLocale('en_GB');

  var visits = ss.getSheetByName(TAB) || ss.insertSheet(TAB, 0);
  visits.getRange('A:A').setNumberFormat('yyyy-mm-dd hh:mm');
  visits.getRange('B:B').setNumberFormat('yyyy-mm-dd');
  visits.getRange('C:D').setNumberFormat('@');
  visits.getRange('E:E').setNumberFormat('0');
  visits.getRange('F:K').setNumberFormat('@');
  visits.getRange(1, 1, 1, COLUMNS.length).setValues([COLUMNS]).setFontWeight('bold');
  visits.setFrozenRows(1);

  var w = "Visits!B:B,A2:A400";                    // "in that week"
  var count = function (rest) { return 'COUNTIFS(' + w + (rest ? ',' + rest : '') + ')'; };
  var each = function (inner) { return '=ARRAYFORMULA(IF(A2:A400="",,' + inner + '))'; };
  var before = 'COUNTIFS(Visits!B:B,A2:A400-7,Visits!E:E,1)';   // visits seven days earlier, not the next line down: a week with no rows has no line
  var from = function (name) { return each(count('Visits!E:E,1,Visits!F:F,"' + name + '"')); };
  var weeks = [
    ['Week of', '=IFERROR(SORT(UNIQUE(FILTER(Visits!B2:B,Visits!B2:B<>"")),1,FALSE),)', 'yyyy-mm-dd'],
    ['Visits', each(count('Visits!E:E,1')), '0'],
    ['Against the week before', each('IFERROR(B2:B400/' + before + '-1,)'), '+0%;-0%;0%'],
    ['Pages seen', each(count('Visits!C:C,"view"')), '0'],
    ['From Instagram', from('instagram'), '0'],
    ['From Naver', from('naver'), '0'],
    ['From KakaoTalk', from('kakaotalk'), '0'],
    ['From Google', from('google'), '0'],
    ['Direct', from('direct'), '0'],
    ['From elsewhere', each('B2:B400-E2:E400-F2:F400-G2:G400-H2:H400-I2:I400'), '0'],
    ['Card scans', each(count('Visits!E:E,1,Visits!D:D,"/n/*"')), '0'],
    ['To the Naver shop', each(count('Visits!C:C,"out",Visits!K:K,"smartstore.naver.com*"')), '0'],
    ['To Instagram', each(count('Visits!C:C,"out",Visits!K:K,"*instagram.com*"') + '+' + count('Visits!C:C,"out",Visits!K:K,"ig.me*"')), '0'],
    ['Company enquiries', each(count('Visits!C:C,"form"')), '0'],
    ['Dates added to a calendar', each(count('Visits!C:C,"cal"') + '+' + count('Visits!C:C,"out",Visits!K:K,"calendar.google.com*"')), '0'],
    ['English pages', each(count('Visits!C:C,"view",Visits!D:D,"/en/*"')), '0'],
    ['Korean pages', each(count('Visits!C:C,"view",Visits!D:D,"/ko/*"')), '0'],
    ['French pages', each(count('Visits!C:C,"view",Visits!D:D,"/fr/*"')), '0'],
    ['On a phone', each('IFERROR(' + count('Visits!E:E,1,Visits!I:I,"phone"') + '/B2:B400,)'), '0%']
  ];
  var sheet = ss.getSheetByName('Weeks') || ss.insertSheet('Weeks', 0);
  sheet.clear();
  sheet.getRange(1, 1, 1, weeks.length).setValues([weeks.map(function (c) { return c[0]; })]).setFontWeight('bold').setWrap(true);
  sheet.getRange(2, 1, 1, weeks.length).setFormulas([weeks.map(function (c) { return c[1]; })]);
  weeks.forEach(function (c, i) { sheet.getRange(2, i + 1, 399, 1).setNumberFormat(c[2]); });
  sheet.setFrozenRows(1);
  sheet.setFrozenColumns(1);
  sheet.getRange('A1').setNote('Each week runs Monday to Sunday, Seoul time. The first line is the week still running, so it is lower than a full week until Sunday.');
  sheet.getRange('B1').setNote('A visit is counted when someone arrives on the site from elsewhere. It counts arrivals, not people: the same person coming twice is two visits.');
  sheet.getRange('C1').setNote('Compared with the calendar week just before. Empty when that week had no visits.');
  sheet.getRange('K1').setNote('Arrivals on a notebook page (/n/…). Only the card leads to those pages.');

  var since = '"&TEXT(TODAY()-55,"yyyy-mm-dd")&"';   // the last eight weeks
  var tables = [
    ['Pages', "select D, count(A) where C = 'view' and B >= date '" + since + "' group by D pivot B label D 'Page seen'"],
    ['Sources', "select F, sum(E) where E = 1 and B >= date '" + since + "' group by F pivot B label F 'Visits from'"],
    ['Links followed', "select K, count(A) where C = 'out' and B >= date '" + since + "' group by K pivot B label K 'Link followed to'"]
  ];
  tables.forEach(function (t, i) {
    var tab = ss.getSheetByName(t[0]) || ss.insertSheet(t[0], i + 1);
    tab.clear();
    tab.getRange('A1').setFormula('=IFERROR(QUERY(Visits!A:K,"' + t[1] + '",1),"Nothing counted yet in the last eight weeks")');
    tab.setFrozenRows(1);
    tab.setFrozenColumns(1);
  });
  var first = ss.getSheetByName('Sheet1');
  if (first && first.getLastRow() === 0 && ss.getSheets().length > 1) ss.deleteSheet(first);
}
