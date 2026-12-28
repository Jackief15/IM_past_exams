'use strict';

const DATA = window.EXAM_DATA;
const $ = (id) => document.getElementById(id);
const PAGE = 25;
const COMPACT_PAGE = 50;
const TYPES = ['選擇題', '簡答（申論）題', '程式題', '題組'];
const SUBJECTS = [['MIS', '管理資訊系統'], ['ITC', '計算機概論'], ['DS', '資料結構']];
const SUBJECT_NAME = Object.fromEntries(SUBJECTS);
const UNIT_NAME = Object.fromEntries(DATA.units.map(([code, name]) => [code, name]));
const byId = new Map(DATA.questions.map((q) => [q.id, q]));
// 政大 110–115 計概改以組別區分（_IM / _TECH）前的 74 個舊題目 ID，內容與資管組版完全一致。
const LEGACY_IM_EXAMS = new Set([
  'NCCU_110_ITC', 'NCCU_111_ITC', 'NCCU_112_ITC',
  'NCCU_113_ITC', 'NCCU_114_ITC', 'NCCU_115_ITC',
]);
function resolveQuestionId(id) {
  if (typeof id !== 'string') return '';
  if (byId.has(id)) return id;
  const parts = id.split('__');
  if (parts.length === 2 && LEGACY_IM_EXAMS.has(parts[0])) {
    const mapped = `${parts[0]}_IM__${parts[1]}`;
    if (byId.has(mapped)) return mapped;
  }
  return '';
}
const SCHOOL_NAME = {};
for (const q of DATA.questions) {
  const school = q.id.split('_')[0];
  SCHOOL_NAME[school] = q.s;
  q.e = `${school}-${q.y}`; // 某校某年，例如 NTU-114
}
const SCHOOL_ALIAS = {
  NTU: '臺大',
  NCKU: '成大',
  NCCU: '政大',
  NCU: '央大 中央',
  NSYSU: '中山',
};
const SCHOOLS = Object.keys(SCHOOL_NAME).sort((a, b) => SCHOOL_NAME[a].localeCompare(SCHOOL_NAME[b], 'zh-Hant'));
const YEARS = [...new Set(DATA.questions.map((q) => q.y))].sort((a, b) => b - a);
const EXAMS = new Set(DATA.questions.map((q) => q.e));
// 每種篩選的所有合法值；網址裡不在這份清單的值一律忽略。
const ALL = { k: SUBJECTS.map(([code]) => code), e: [...EXAMS], t: TYPES, u: DATA.units.map(([code]) => code) };

const subjectLabel = (q) => (q.g ? `${SUBJECT_NAME[q.k]}（${q.g}）` : SUBJECT_NAME[q.k]);
const label = (q) => `${q.s} ${q.y} 年 ${subjectLabel(q)} ${q.n}`;
const compactOrigin = (q) => `${q.s} ${q.y}${q.g ? ` ${q.g}` : ''} · ${q.n}`;
const unitText = (q) => q.u.map((c) => UNIT_NAME[c]).join('／');
const SITE_URL = 'https://jackief15.github.io/IM_past_exams/';
const REPORT_FORM = {
  url: 'https://docs.google.com/forms/d/e/1FAIpQLSf2beI4EeaL7_qUcoLqyS-k07Yti64sd5WxDXKQzzF3j534Nw/viewform',
  id: 'entry.1397457955',
  source: 'entry.1944797252',
  link: 'entry.1251740312',
};
const texPath = (q) => `tex/${q.s}/${q.id.split('__')[0]}.tex`;

// 公開連結與回報網址一律固定使用正式公開站網址，避免帶出內網主機名或本機預覽路徑。
function siteBaseUrl() {
  return SITE_URL;
}

function questionUrl(q) {
  return `${siteBaseUrl()}#id=${encodeURIComponent(q.id)}`;
}

function reportUrl(q) {
  const p = new URLSearchParams({
    usp: 'pp_url',
    [REPORT_FORM.id]: q.id,
    [REPORT_FORM.source]: `${label(q)}｜${texPath(q)}`,
    [REPORT_FORM.link]: questionUrl(q),
  });
  return `${REPORT_FORM.url}?${p}`;
}

// 純文字索引：題目、單元、出處（含簡稱與校碼）、原卷說明與共用情境都能用關鍵字找到。
const normalize = (s) => s
  .toLowerCase()
  .replace(/台/g, '臺')
  .replace(/([\u4e00-\u9fff])(\d)/g, '$1 $2')
  .replace(/(\d)([\u4e00-\u9fff])/g, '$1 $2')
  .replace(/\s+/g, ' ')
  .trim();
const strip = document.createElement('template');
const plain = (html) => {
  strip.innerHTML = html;
  return strip.content.textContent;
};
const snippetOf = (html) => plain(html.replace(/<(?:\/p|\/li|\/div|\/tr|\/td|br\b[^>]*)>/gi, ' '))
  .replace(/\\(?:text|textbf|textit|mathrm|mathcal|mathbf|pk|fk)\{([^{}]*)\}/g, '$1')
  .replace(/\\BigO\{([^{}]*)\}/g, 'O($1)')
  .replace(/\\BigTheta\{([^{}]*)\}/g, 'Θ($1)')
  .replace(/\\BigOmega\{([^{}]*)\}/g, 'Ω($1)')
  .replace(/\\([{}])/g, '$1')
  .replace(/\\times\b/g, '×').replace(/\\cdot\b/g, '·').replace(/\\pm\b/g, '±')
  .replace(/\\(?:leq|le)\b/g, '≤').replace(/\\(?:geq|ge)\b/g, '≥').replace(/\\(?:neq|ne)\b/g, '≠')
  .replace(/\\(?:rightarrow|to)\b/g, '→').replace(/\\infty\b/g, '∞').replace(/\\in\b/g, '∈')
  .replace(/\\(?:q?quad\b|[;:,])/g, ' ')
  .replace(/([_^])\{([^{}]+)\}/g, '$1$2')
  .replace(/\s+/g, ' ').trim();
const sharedText = DATA.shared.map(plain);
for (const q of DATA.questions) {
  const schoolCode = q.id.split('_')[0];
  const alias = SCHOOL_ALIAS[schoolCode] || '';
  const own = `${plain(q.h)} ${unitText(q)}`.replace(/\s+/g, ' ');
  q.snippet = snippetOf(q.h).slice(0, 120) || label(q);
  q.fits = own.length < 900; // 只看題目本身的長度，決定列印時能否整題不跨頁
  q.text = normalize([own, label(q), alias, schoolCode, `${schoolCode}${q.y}`, q.k, q.i ? plain(q.i) : '', q.c === undefined ? '' : sharedText[q.c]].join(' '));
}

/* ---------- 狀態：篩選寫進網址，試卷存在瀏覽器 ---------- */
const KEYS = ['k', 'e', 't', 'u'];
const DEFAULT_TITLE = '資管所考古題練習卷';
const PAPER_KEY = 'im-exam-paper';
const PAPER_BACKUP_KEY = 'im-exam-paper-backup';
const filters = { k: new Set(), e: new Set(), t: new Set(), u: new Set(), q: '', id: '', v: false, x: false };
const paper = { ids: [], title: DEFAULT_TITLE, source: true, units: false, space: false };
let syncedWithStorage = false;
let lastSavedRaw = null;
let storageWriteBlocked = false;
let matches = [];
let viewMode = 'full'; // 'full' | 'compact'
let shown = PAGE;
const pageStep = () => (viewMode === 'compact' ? COMPACT_PAGE : PAGE);

function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  for (const key of KEYS) {
    const value = p.get(key) || '';
    let picked = value === 'all' ? ALL[key] : value.split(',');
    if (key === 'e' && value !== 'all') {
      // 網址寫成 NTU-114-115，展開成 NTU-114、NTU-115
      picked = picked.flatMap((part) => {
        const [school, ...years] = part.split('-');
        return years.map((y) => `${school}-${y}`);
      });
    }
    filters[key] = new Set(picked.filter((v) => ALL[key].includes(v)));
  }
  filters.id = resolveQuestionId(p.get('id') || '');
  filters.q = p.get('q') || '';
  filters.v = p.has('v');
  filters.x = p.has('x');
}

function filterParams() {
  const p = new URLSearchParams();
  for (const key of KEYS) {
    if (!filters[key].size) continue;
    if (filters[key].size === ALL[key].length) p.set(key, 'all');
    else if (key === 'e') p.set(key, pickedYears().map(([school, years]) => [school, ...years].join('-')).join(','));
    else p.set(key, [...filters[key]].join(','));
  }
  if (filters.id) p.set('id', filters.id);
  if (filters.q.trim()) p.set('q', filters.q.trim());
  if (filters.v) p.set('v', '1');
  if (filters.x) p.set('x', '1');
  return p.toString();
}

function writeHash() {
  const hash = filterParams();
  try {
    history.replaceState(null, '', hash ? `#${hash}` : location.pathname + location.search);
  } catch { /* 瀏覽器會限制更新網址的頻率；網址沒更新不影響篩選結果 */ }
}

function resetPaperState() {
  Object.assign(paper, { ids: [], title: DEFAULT_TITLE, source: true, units: false, space: false });
  $('paper-count').textContent = 0;
}

function refreshPaperView() {
  $('paper-count').textContent = paper.ids.length;
  if (!$('paper').hidden) drawPaper();
  else drawList();
}

function loadPaper({ silent = false } = {}) {
  resetPaperState();
  syncedWithStorage = false;
  lastSavedRaw = null;
  storageWriteBlocked = false;
  let raw = null;
  try {
    raw = localStorage.getItem(PAPER_KEY);
  } catch {
    return false;
  }
  if (raw === null) return false;
  let saved;
  try {
    saved = JSON.parse(raw);
  } catch {
    syncedWithStorage = true;
    lastSavedRaw = raw;
    storageWriteBlocked = true;
    if (!silent) toast('本機試卷存檔無法解析，已保留原資料未自動覆寫');
    return false;
  }
  if (!saved || typeof saved !== 'object' || Array.isArray(saved)) {
    syncedWithStorage = true;
    lastSavedRaw = raw;
    storageWriteBlocked = true;
    if (!silent) toast('本機試卷存檔格式異常，已保留原資料未自動覆寫');
    return false;
  }
  syncedWithStorage = true;
  lastSavedRaw = raw;
  let migrated = false;
  // 逐欄檢查型別，壞掉的欄位維持預設值；舊題號自動轉對應新 ID，未知字串先備份成功才提示與覆寫。
  if (Array.isArray(saved.ids)) {
    const kept = [];
    const seen = new Set();
    const unknown = [];
    for (const item of saved.ids) {
      const resolved = resolveQuestionId(item);
      if (resolved) {
        if (resolved !== item) migrated = true;
        if (!seen.has(resolved)) { seen.add(resolved); kept.push(resolved); }
      } else if (typeof item === 'string' && item) {
        unknown.push(item);
      }
    }
    paper.ids = kept;
    if (unknown.length) {
      let backedUp = false;
      try {
        localStorage.setItem(PAPER_BACKUP_KEY, raw);
        backedUp = true;
      } catch {
        backedUp = false;
      }
      if (backedUp) {
        if (!silent) toast(`舊試卷有 ${unknown.length} 題已不在題庫中，原資料已另存備份`);
        migrated = true;
      } else {
        storageWriteBlocked = true;
        if (!silent) toast(`舊試卷有 ${unknown.length} 題已不在題庫中，備份失敗；已保留原存檔未自動覆寫`);
      }
    }
  }
  if (typeof saved.title === 'string') paper.title = saved.title;
  for (const key of ['source', 'units', 'space']) if (typeof saved[key] === 'boolean') paper[key] = saved[key];
  $('paper-count').textContent = paper.ids.length;
  return migrated && !storageWriteBlocked;
}

function syncFromStorageIfChanged() {
  if (!syncedWithStorage) return false;
  let current;
  try {
    current = localStorage.getItem(PAPER_KEY);
  } catch {
    return false;
  }
  if (current === lastSavedRaw) return false;
  if (current === null) {
    syncedWithStorage = false;
    lastSavedRaw = null;
    storageWriteBlocked = false;
    resetPaperState();
    refreshPaperView();
    toast('本機試卷資料已在其他分頁清除');
    return true;
  }
  loadPaper({ silent: true });
  refreshPaperView();
  toast('本機試卷已在其他分頁更新，已同步最新內容');
  return true;
}

function savePaper() {
  if (syncFromStorageIfChanged()) return false;
  if (storageWriteBlocked && lastSavedRaw !== null) {
    try {
      localStorage.setItem(PAPER_BACKUP_KEY, lastSavedRaw);
      storageWriteBlocked = false;
    } catch {
      $('paper-count').textContent = paper.ids.length;
      toast('原存檔備份仍失敗，已暫停覆寫本機存檔（本次修改僅保留於目前頁面）');
      return false;
    }
  }
  const nextRaw = JSON.stringify(paper);
  try {
    localStorage.setItem(PAPER_KEY, nextRaw);
    syncedWithStorage = true;
    lastSavedRaw = nextRaw;
  } catch { /* 無法儲存時，試卷只在本次瀏覽有效 */ }
  $('paper-count').textContent = paper.ids.length;
  return true;
}

function resetLocalPaper() {
  syncedWithStorage = false;
  lastSavedRaw = null;
  storageWriteBlocked = false;
  resetPaperState();
  let cleared = true;
  try {
    localStorage.removeItem(PAPER_KEY);
    localStorage.removeItem(PAPER_BACKUP_KEY);
  } catch {
    cleared = false;
  }
  drawPaper();
  toast(cleared ? '已清除本機試卷標題、設定與選題資料' : '無法清除瀏覽器儲存區，請手動清除網站資料');
}

/* ---------- 篩選 ---------- */
function test(q, skip) {
  const f = filters;
  if (f.id && q.id !== f.id) return false;
  if (skip !== 'k' && f.k.size && !f.k.has(q.k)) return false;
  if (skip !== 'e' && f.e.size && !f.e.has(q.e)) return false;
  if (skip !== 't' && f.t.size && !f.t.has(q.t)) return false;
  if (skip !== 'u' && f.u.size && !q.u.some((c) => f.u.has(c))) return false;
  if (f.v && !q.v) return false;
  if (f.x && q.x) return false;
  return words.every((w) => q.text.includes(w));
}
let words = [];

const facetValues = {
  k: SUBJECTS.map(([code, name]) => [code, `${code} ${name}`]),
  t: TYPES.map((v) => [v, v === '簡答（申論）題' ? '簡答申論' : v]),
};

function buildFilters() {
  $('db-stats').textContent = `${SCHOOLS.length} 校 · ${DATA.exams} 卷 · ${DATA.questions.length.toLocaleString()} 題`;
  for (const [key, values] of Object.entries(facetValues)) {
    for (const [value, text] of values) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'bubble';
      b.dataset.value = value;
      b.innerHTML = `${text} <small></small>`;
      b.addEventListener('click', () => toggle(key, value));
      $(`f-${key}`).append(b);
    }
  }
  buildExamGrid();
  $('all-e').addEventListener('click', () => toggleAll('e', ALL.e));
  $('all-u').addEventListener('click', () => toggleAll('u', visibleUnits($('f-u'))));
  for (const [code, name] of SUBJECTS) {
    const box = document.createElement('details');
    box.className = 'unit-col';
    box.open = true;
    box.dataset.subject = code;
    box.innerHTML = `<summary><span class="subj-tag subj-${code}">${code}</span><span class="u-col-title">${name}</span></summary><div class="unit-col-bar"><button type="button" class="link"></button></div><div class="unit-col-list"></div>`;
    box.querySelector('button').addEventListener('click', () => toggleAll('u', visibleUnits(box)));
    const listWrap = box.querySelector('.unit-col-list');
    for (const [unit, title, subject] of DATA.units) {
      if (subject !== code) continue;
      const row = document.createElement('label');
      row.className = 'unit';
      row.dataset.unit = unit;
      row.innerHTML = `<input type="checkbox"><span class="u-code">${unit}</span><span class="u-name">${title}</span><small></small>`;
      row.firstChild.addEventListener('change', () => toggle('u', unit));
      listWrap.append(row);
    }
    $('f-u').append(box);
  }
}

const yearsOf = (school) => YEARS.filter((y) => EXAMS.has(`${school}-${y}`));
const schoolsIn = (year) => SCHOOLS.filter((s) => EXAMS.has(`${s}-${year}`));
const visibleUnits = (root) => [...root.querySelectorAll('.unit:not([hidden])')].map((row) => row.dataset.unit);
const pickedYears = () => SCHOOLS.map((s) => [s, yearsOf(s).filter((y) => filters.e.has(`${s}-${y}`))]).filter(([, years]) => years.length);

function buildExamGrid() {
  const button = (cls, html, name, values) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = `bare ${cls}`;
    b.innerHTML = html;
    b.dataset.name = name;
    b.values = values;
    b.addEventListener('click', () => toggleAll('e', values));
    return b;
  };
  const head = $('f-e').createTHead().insertRow();
  head.insertCell();
  for (const y of YEARS) {
    const th = document.createElement('th');
    th.scope = 'col';
    th.append(button('year', y, `${y} 年所有學校`, schoolsIn(y).map((s) => `${s}-${y}`)));
    head.append(th);
  }
  const body = $('f-e').createTBody();
  for (const s of SCHOOLS) {
    const row = body.insertRow();
    const th = document.createElement('th');
    th.scope = 'row';
    th.append(button('school', `<span>${SCHOOL_NAME[s]}</span><small></small>`, `${SCHOOL_NAME[s]}所有年度`, yearsOf(s).map((y) => `${s}-${y}`)));
    row.append(th);
    for (const y of YEARS) {
      const cell = row.insertCell();
      if (EXAMS.has(`${s}-${y}`)) cell.append(button('cell', '0', `${SCHOOL_NAME[s]} ${y} 年`, [`${s}-${y}`]));
      else cell.innerHTML = '<span class="cell-empty">—</span>';
    }
  }
}

// 已全部選取時改為全部取消；單一選項也適用。
function toggleAll(key, values) {
  filters.id = '';
  const all = values.every((v) => filters[key].has(v));
  for (const v of values) if (all) filters[key].delete(v); else filters[key].add(v);
  update();
}

const allLabel = (key, values) => (values.length && values.every((v) => filters[key].has(v)) ? '取消全選' : '全選');

function drawExamGrid() {
  const counts = {};
  for (const q of DATA.questions) if (test(q, 'e')) counts[q.e] = (counts[q.e] || 0) + 1;
  for (const b of $('f-e').querySelectorAll('button')) {
    const n = b.values.reduce((sum, e) => sum + (counts[e] || 0), 0);
    b.setAttribute('aria-pressed', b.values.every((e) => filters.e.has(e)));
    b.setAttribute('aria-label', `${b.dataset.name}，${n} 題`);
    b.title = `${b.dataset.name}：${n} 題`;
    b.classList.toggle('none', !n);
    if (b.classList.contains('school')) b.querySelector('small').textContent = n;
    else if (b.classList.contains('cell')) b.textContent = n;
  }
  $('all-e').textContent = allLabel('e', ALL.e);
  $('badge-e').textContent = filters.e.size && filters.e.size < EXAMS.size ? `${filters.e.size}` : '';
  $('toggle-exams').classList.toggle('has-active', Boolean(filters.e.size && filters.e.size < EXAMS.size));
  $('picked-e').textContent = !filters.e.size ? '目前包含全部學校與年度'
    : filters.e.size === EXAMS.size ? '已全選所有學校與年度'
      : `已選：${pickedYears().map(([s, years]) => `${SCHOOL_NAME[s]} ${years.length === yearsOf(s).length ? '全部年度' : years.join('、')}`).join('；')}`;
}

function drawActiveChips() {
  const root = $('active-chips');
  root.replaceChildren();
  const addChip = (text, onRemove) => {
    const span = document.createElement('span');
    span.className = 'active-chip';
    span.textContent = text;
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.setAttribute('aria-label', `移除 ${text}`);
    btn.textContent = '×';
    btn.addEventListener('click', onRemove);
    span.append(btn);
    root.append(span);
  };
  if (filters.id) {
    const q = byId.get(filters.id);
    if (q) addChip(`指定單題：${label(q)}`, () => { filters.id = ''; update(); });
  }
  if (filters.e.size && filters.e.size < EXAMS.size) {
    for (const [s, years] of pickedYears()) {
      const full = years.length === yearsOf(s).length;
      const text = `${SCHOOL_NAME[s]} ${full ? '全年度' : years.join('·')}`;
      addChip(text, () => {
        for (const y of years) filters.e.delete(`${s}-${y}`);
        update();
      });
    }
  }
  if (filters.u.size && filters.u.size < ALL.u.length) {
    for (const code of filters.u) {
      addChip(`${code} ${UNIT_NAME[code]}`, () => { filters.u.delete(code); update(); });
    }
  }
  root.hidden = !root.children.length;
}

function toggle(key, value) {
  filters.id = '';
  if (!filters[key].delete(value)) filters[key].add(value);
  update();
}

function update() {
  words = normalize(filters.q).split(' ').filter(Boolean);
  matches = DATA.questions.filter((q) => test(q));
  shown = pageStep();
  writeHash();
  drawFilters();
  drawList();
}

function drawFilters() {
  for (const key of ['k', 't']) {
    const counts = {};
    for (const q of DATA.questions) if (test(q, key)) counts[q[key]] = (counts[q[key]] || 0) + 1;
    for (const b of $(`f-${key}`).children) {
      const n = counts[b.dataset.value] || 0;
      b.setAttribute('aria-pressed', filters[key].has(b.dataset.value));
      b.classList.toggle('none', !n);
      b.querySelector('small').textContent = n;
    }
  }
  drawExamGrid();
  const counts = {};
  for (const q of DATA.questions) if (test(q, 'u')) for (const c of q.u) counts[c] = (counts[c] || 0) + 1;
  const find = $('unit-search').value.trim().toLowerCase();
  for (const box of $('f-u').children) {
    let visible = 0;
    let picked = 0;
    for (const row of box.querySelectorAll('.unit')) {
      const code = row.dataset.unit;
      const on = filters.u.has(code);
      row.firstChild.checked = on;
      row.lastChild.textContent = counts[code] || 0;
      row.classList.toggle('none', !counts[code] && !on);
      row.hidden = Boolean(find) && !UNIT_NAME[code].toLowerCase().includes(find) && !code.toLowerCase().includes(find);
      visible += !row.hidden;
      picked += on;
    }
    box.hidden = !visible;
    if (find && visible) box.open = true;
    box.querySelector('.u-col-title').textContent = SUBJECT_NAME[box.dataset.subject] + (picked ? ` (${picked})` : '');
    box.querySelector('button').textContent = `${allLabel('u', visibleUnits(box))}${find ? '搜尋結果' : ''}`;
  }
  const units = visibleUnits($('f-u'));
  $('all-u').hidden = !units.length;
  $('all-u').textContent = allLabel('u', units) + (find ? '搜尋結果' : '全部單元');
  $('badge-u').textContent = filters.u.size && filters.u.size < ALL.u.length ? `${filters.u.size}` : '';
  $('toggle-units').classList.toggle('has-active', Boolean(filters.u.size && filters.u.size < ALL.u.length));
  if ($('keyword').value !== filters.q) $('keyword').value = filters.q;
  $('only-verified').checked = filters.v;
  $('hide-unclear').checked = filters.x;
  drawActiveChips();
}

/* ---------- 題目 ---------- */
const MACROS = {
  '\\pk': '\\underline{\\textbf{#1}}',
  '\\fk': '\\textit{#1}',
  '\\BigO': '\\mathcal{O}(#1)',
  '\\BigOmega': '\\Omega(#1)',
  '\\BigTheta': '\\Theta(#1)',
  '\\floor': '\\left\\lfloor #1\\right\\rfloor',
  '\\ceil': '\\left\\lceil #1\\right\\rceil',
  '\\abs': '\\left|#1\\right|',
  '\\norm': '\\left\\lVert#1\\right\\rVert',
  '\\vect': '\\boldsymbol{\\mathbf{#1}}',
  '\\N': '\\mathbb{N}',
  '\\Z': '\\mathbb{Z}',
  '\\Q': '\\mathbb{Q}',
  '\\R': '\\mathbb{R}',
  '\\C': '\\mathbb{C}',
  '\\mP': '\\mathbb{P}',
  '\\E': '\\mathbb{E}',
  '\\argmax': '\\operatorname*{arg\\,max}',
  '\\argmin': '\\operatorname*{arg\\,min}',
  '\\Var': '\\operatorname{Var}',
  '\\cov': '\\operatorname{Cov}',
  '\\rank': '\\operatorname{rank}',
  '\\tr': '\\operatorname{tr}',
};

function renderMath(root) {
  for (const el of root.querySelectorAll('.math:not([data-done])')) {
    katex.render(el.textContent, el, { displayMode: el.classList.contains('display'), throwOnError: false, strict: 'ignore', macros: { ...MACROS } });
    el.dataset.done = '1';
  }
}

const bodyHtml = (q) => `${q.c === undefined ? '' : `<details class="scenario"><summary>共用情境（點擊展開）</summary>${DATA.shared[q.c]}</details>`}${q.i ? `<p class="instr"><small>原卷說明</small>${q.i}</p>` : ''}${q.h}`;

function wireAddButton(btn, q) {
  const paint = () => {
    const on = paper.ids.includes(q.id);
    btn.textContent = on ? '✓ 已在試卷' : '+ 加入試卷';
    btn.classList.toggle('in', on);
  };
  btn.addEventListener('click', () => {
    if (syncFromStorageIfChanged()) return;
    const at = paper.ids.indexOf(q.id);
    if (at < 0) paper.ids.push(q.id); else paper.ids.splice(at, 1);
    savePaper();
    paint();
  });
  paint();
}

const reportLinkHtml = (q) => `<a class="q-report" href="${reportUrl(q)}" target="_blank" rel="noopener noreferrer" title="回報本題錯字、排版、附圖或分類問題">回報問題</a>`;
const copyMdBtnHtml = '<button type="button" class="q-copy" title="複製本題 Markdown（適合貼入 Notion、Heptabase、HackMD）">複製 MD</button>';

function wireCopyButton(btn, q) {
  btn.addEventListener('click', () => copyText(questionToMd(q), '已複製本題 Markdown'));
}

function questionCard(q) {
  const el = document.createElement('article');
  el.className = 'q';
  if (viewMode === 'compact' && !filters.id) {
    el.innerHTML = `<div class="q-compact-row">
      <span class="q-compact-origin" title="${label(q)}">${compactOrigin(q)}</span>
      <span class="subj-tag subj-${q.k}">${q.k}</span>
      <span class="type-tag">${q.t === '簡答（申論）題' ? '簡答申論' : q.t}</span>
      <button type="button" class="q-compact-preview compact-toggle" aria-expanded="false">
        <span class="q-snippet"></span>
        <span class="q-units-inline">${unitText(q)}</span>
      </button>
      <button type="button" class="q-add"></button>
    </div>
    <div class="q-compact-expand" hidden></div>`;
    el.querySelector('.q-snippet').textContent = q.snippet;
    wireAddButton(el.querySelector('.q-add'), q);
    const toggleBtn = el.querySelector('.q-compact-preview');
    const detail = el.querySelector('.q-compact-expand');
    toggleBtn.addEventListener('click', () => {
      const open = detail.hidden;
      if (open && !detail.dataset.filled) {
        detail.innerHTML = `<div class="q-compact-meta"><span>${label(q)} ｜ ${q.t} ｜ ${unitText(q)} ｜ ${q.v ? '✓ 已核對原卷' : '未核對原卷'}</span><span class="q-compact-actions">${copyMdBtnHtml}${reportLinkHtml(q)}</span></div><div class="body">${bodyHtml(q)}</div>`;
        wireCopyButton(detail.querySelector('.q-copy'), q);
        renderMath(detail);
        detail.dataset.filled = '1';
      }
      detail.hidden = !open;
      toggleBtn.setAttribute('aria-expanded', open);
    });
    return el;
  }

  el.innerHTML = `<header>
      <div class="q-head-info">
        <div class="q-title-line">
          <span class="subj-tag subj-${q.k}">${q.k}</span>
          <h3>${q.s} ${q.y} 年${q.g ? `（${q.g}）` : ''} · ${q.n}</h3>
          <span class="type-tag">${q.t === '簡答（申論）題' ? '簡答申論' : q.t}</span>
          <span class="${q.v ? 'verified-dot' : 'unverified-dot'}">${q.v ? '✓ 已核對' : '未核對'}</span>
        </div>
        <p class="meta">${unitText(q)}</p>
      </div>
      <div class="q-actions">
        ${copyMdBtnHtml}
        ${reportLinkHtml(q)}
        <button type="button" class="q-add"></button>
      </div>
    </header>
    <div class="body">${bodyHtml(q)}</div>`;
  wireCopyButton(el.querySelector('.q-copy'), q);
  wireAddButton(el.querySelector('.q-add'), q);
  renderMath(el);
  return el;
}

function drawList(append) {
  const list = $('list');
  list.classList.toggle('compact', viewMode === 'compact');
  if (!append) list.replaceChildren();
  $('summary').textContent = matches.length === DATA.questions.length
    ? `全部 ${matches.length.toLocaleString()} 題` : `符合 ${matches.length.toLocaleString()} / ${DATA.questions.length.toLocaleString()} 題`;
  $('clear').hidden = matches.length === DATA.questions.length && !filterParams();
  $('draw').hidden = !matches.length;
  list.append(...matches.slice(list.children.length, shown).map(questionCard));
  $('more').hidden = shown >= matches.length;
  if (!matches.length) {
    list.innerHTML = '<div class="none-found"><p>沒有符合目前條件的題目</p><p>可嘗試放寬單元、年度或關鍵字條件</p></div>';
  }
  $('show-results').textContent = `查看 ${matches.length.toLocaleString()} 題結果`;
}

function shuffle(items) {
  for (let i = items.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [items[i], items[j]] = [items[j], items[i]];
  }
  return items;
}

function drawRandom(event) {
  event.preventDefault();
  if (syncFromStorageIfChanged()) return;
  const want = Math.max(1, Math.min(200, Number($('draw-n').value) || 1));
  const have = new Set(paper.ids);
  const pool = matches.filter((q) => !have.has(q.id));
  const picked = shuffle(pool).slice(0, want);
  paper.ids.push(...picked.map((q) => q.id));
  savePaper();
  drawList();
  toast(!picked.length ? '符合的題目都已在試卷中'
    : picked.length < want ? `僅剩 ${picked.length} 題可抽，已全部加入試卷` : `已隨機加入 ${picked.length} 題`);
}

/* ---------- 我的試卷 ---------- */
function drawPaper() {
  $('title').value = paper.title;
  $('p-source').checked = paper.source;
  $('p-units').checked = paper.units;
  $('p-space').checked = paper.space;
  const none = !paper.ids.length;
  for (const id of ['print', 'md-copy', 'md-dl', 'tex', 'empty', 'sort', 'sort-year-desc', 'sort-year-asc', 'shuffle']) $(id).disabled = none;
  const sheet = $('sheet');
  sheet.replaceChildren();
  if (none) {
    sheet.innerHTML = '<div class="none-found"><p>試卷目前為空</p><p>至「題庫瀏覽」單題加入，或設定篩選條件後隨機抽題。</p></div>';
    return;
  }
  const h = document.createElement('h2');
  h.textContent = paper.title;
  const count = document.createElement('p');
  count.className = 'count';
  count.textContent = `共 ${paper.ids.length} 題`;
  sheet.append(h, count);
  const firstUse = {};
  paper.ids.forEach((id, i) => {
    const q = byId.get(id);
    const el = document.createElement('section');
    // 短題整題不跨頁；長題允許跨頁，避免留下大片空白。
    el.className = q.fits ? 'pq fit' : 'pq';
    const meta = [paper.source && label(q), paper.units && unitText(q)].filter(Boolean).join('｜');
    let scenario = '';
    if (q.c !== undefined) {
      if (firstUse[q.c] === undefined) {
        firstUse[q.c] = i + 1;
        scenario = `<div class="scenario">${DATA.shared[q.c]}</div>`;
        el.classList.remove('fit');
      } else scenario = `<p class="instr">情境同第 ${firstUse[q.c]} 題。</p>`;
    }
    el.innerHTML = `<div class="no">${i + 1}.</div><div class="body">${meta ? `<p class="meta">${meta}</p>` : ''}${scenario}${q.i ? `<p class="instr"><small>原卷說明</small>${q.i}</p>` : ''}${q.h}
      <div class="space${paper.space && q.t !== '選擇題' ? ' on' : ''}"></div></div>
      <div class="tools"><button type="button" class="link" data-act="up"${i ? '' : ' disabled'}>上移</button><button type="button" class="link" data-act="down"${i < paper.ids.length - 1 ? '' : ' disabled'}>下移</button><button type="button" class="link danger" data-act="remove">移除</button></div>`;
    el.querySelector('.tools').addEventListener('click', (e) => move(e.target.dataset.act, i));
    for (const img of el.querySelectorAll('img')) img.loading = 'eager'; // 列印時圖要先載入
    sheet.append(el);
  });
  renderMath(sheet);
}

function move(act, i) {
  if (syncFromStorageIfChanged()) return;
  const ids = paper.ids;
  if (act === 'remove') ids.splice(i, 1);
  else if (act === 'up' && i) [ids[i - 1], ids[i]] = [ids[i], ids[i - 1]];
  else if (act === 'down' && i < ids.length - 1) [ids[i + 1], ids[i]] = [ids[i], ids[i + 1]];
  else return;
  savePaper();
  drawPaper();
}

/* ---------- Markdown 匯出與複製（適用 Notion / Heptabase / HackMD） ---------- */
const HTML_ENTITIES = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };
const decodeHtml = (s) => s.replace(/&(#x?[0-9a-f]+|[a-z]+);/gi, (m, k) => {
  if (k[0] === '#') {
    const code = k[1].toLowerCase() === 'x' ? parseInt(k.slice(2), 16) : parseInt(k.slice(1), 10);
    return Number.isNaN(code) ? m : String.fromCodePoint(code);
  }
  return HTML_ENTITIES[k.toLowerCase()] ?? m;
});

function parseHtmlTree(html) {
  const VOID = new Set(['br', 'img', 'hr', 'input']);
  const root = { tag: '#root', attrs: {}, children: [] };
  const stack = [root];
  const rx = /<(\/?)([a-z0-9]+)([^>]*)>|([^<]+)/gi;
  let m;
  while ((m = rx.exec(html)) !== null) {
    const top = stack[stack.length - 1];
    if (m[4] !== undefined) {
      top.children.push({ text: decodeHtml(m[4]) });
      continue;
    }
    const closing = Boolean(m[1]);
    const tag = m[2].toLowerCase();
    if (closing) {
      for (let i = stack.length - 1; i > 0; i--) {
        if (stack[i].tag === tag) { stack.length = i; break; }
      }
      continue;
    }
    const attrs = {};
    for (const a of m[3].matchAll(/([a-z0-9-]+)(?:=(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/gi)) {
      attrs[a[1].toLowerCase()] = decodeHtml(a[2] ?? a[3] ?? a[4] ?? '');
    }
    const node = { tag, attrs, children: [] };
    top.children.push(node);
    if (!VOID.has(tag) && !m[3].trim().endsWith('/')) stack.push(node);
  }
  return root;
}

// 展開自訂 KaTeX 巨集，讓 Notion / Heptabase / HackMD 的標準 KaTeX 直接正確渲染。
function expandLatexMacros(tex) {
  let out = tex;
  for (let pass = 0; pass < 3; pass++) {
    let changed = false;
    for (const [name, tpl] of Object.entries(MACROS)) {
      if (!out.includes(name)) continue;
      if (tpl.includes('#1')) {
        let idx = 0;
        let res = '';
        while (idx < out.length) {
          const hit = out.indexOf(name, idx);
          if (hit < 0) { res += out.slice(idx); break; }
          const after = hit + name.length;
          if (/[a-zA-Z]/.test(out[after] || '')) { res += out.slice(idx, after); idx = after; continue; }
          let j = after;
          while (j < out.length && /\s/.test(out[j])) j++;
          if (out[j] !== '{') { res += out.slice(idx, after); idx = after; continue; }
          let depth = 0;
          let end = j;
          while (end < out.length) {
            if (out[end] === '\\') { end += 2; continue; }
            if (out[end] === '{') depth++;
            else if (out[end] === '}' && --depth === 0) break;
            end++;
          }
          if (depth !== 0) { res += out.slice(idx, after); idx = after; continue; }
          res += out.slice(idx, hit) + tpl.replace(/#1/g, () => out.slice(j + 1, end));
          idx = end + 1;
          changed = true;
        }
        out = res;
      } else {
        const re = new RegExp(`${name.replace('\\', '\\\\')}(?![a-zA-Z])`, 'g');
        const next = out.replace(re, () => { changed = true; return tpl; });
        out = next;
      }
    }
    if (!changed) break;
  }
  return out;
}

const CODE_MATH_SYMS = [
  [/\\leftarrow\b/g, '←'], [/\\rightarrow\b/g, '→'], [/\\leftrightarrow\b/g, '↔'],
  [/\\(?:leq|le)\b/g, '≤'], [/\\(?:geq|ge)\b/g, '≥'], [/\\(?:neq|ne)\b/g, '≠'],
  [/\\times\b/g, '×'], [/\\cdot\b/g, '·'], [/\\pm\b/g, '±'], [/\\infty\b/g, '∞'],
  [/\\lfloor\b/g, '⌊'], [/\\rfloor\b/g, '⌋'], [/\\lceil\b/g, '⌈'], [/\\rceil\b/g, '⌉'],
  [/\\(?:ldots|dots|cdots)\b/g, '...'], [/\\([{}])/g, '$1'],
  [/\\(?:text|textbf|mathrm)\{([^{}]*)\}/g, '$1'],
];

function codeMathText(tex) {
  return CODE_MATH_SYMS.reduce((s, [re, rep]) => s.replace(re, rep), expandLatexMacros(tex)).trim();
}

function inlineCodeMd(text) {
  const runs = text.match(/`+/g);
  const fence = '`'.repeat((runs ? Math.max(...runs.map((r) => r.length)) : 0) + 1);
  const pad = text.startsWith('`') || text.endsWith('`') || (text.startsWith(' ') && text.endsWith(' ') && text.trim()) ? ' ' : '';
  return `${fence}${pad}${text}${pad}${fence}`;
}

function hasDescendant(node, tags) {
  if (!node.children) return false;
  return node.children.some((c) => tags.has(c.tag) || hasDescendant(c, tags));
}

function quoteLines(text) {
  return text.trim().split('\n').map((line) => (line ? `> ${line}` : '>')).join('\n');
}

function renderCodeNode(node) {
  const numbered = (node.attrs.class || '').split(/\s+/).includes('numbered');
  const extract = (n) => {
    if (n.text !== undefined) return n.text;
    if (n.tag === 'span' && (n.attrs.class || '').includes('math')) return codeMathText(n.children.map(extract).join(''));
    return n.children.map(extract).join('');
  };
  let text;
  if (numbered) {
    const lines = node.children.filter((c) => c.tag === 'span' && (c.attrs.class || '').includes('ln'));
    const width = String(lines.length).length;
    text = lines.map((ln, i) => `${String(i + 1).padStart(width, ' ')}  ${ln.children.map(extract).join('')}`).join('\n');
  } else {
    text = node.children.map(extract).join('');
  }
  text = text.replace(/^\n+|\n+$/g, '');
  const runs = text.match(/`{3,}/g);
  const fence = '`'.repeat((runs ? Math.max(...runs.map((r) => r.length)) : 2) + 1);
  return `${fence}\n${text}\n${fence}`;
}

function renderTableNode(node) {
  // 內含巢狀表格／程式碼／清單的版面配置表格直接拆解為區塊，避免破壞 GFM 表格結構。
  if (hasDescendant(node, new Set(['table', 'pre', 'ol', 'ul']))) {
    const blocks = [];
    for (const tr of node.children.filter((c) => c.tag === 'tr')) {
      for (const td of tr.children.filter((c) => c.tag === 'td' || c.tag === 'th')) {
        const part = renderBlocks(td.children).trim();
        if (part) blocks.push(part);
      }
    }
    return blocks.join('\n\n');
  }
  const rows = [];
  for (const tr of node.children.filter((c) => c.tag === 'tr')) {
    const cells = [];
    for (const td of tr.children.filter((c) => c.tag === 'td' || c.tag === 'th')) {
      const span = Math.max(1, parseInt(td.attrs.colspan, 10) || 1);
      const cell = renderCell(td.children).replace(/\|/g, '\\|').trim();
      cells.push(cell);
      for (let k = 1; k < span; k++) cells.push('');
    }
    if (cells.length) rows.push(cells);
  }
  if (!rows.length) return '';
  const width = Math.max(...rows.map((r) => r.length));
  const pad = (r) => [...r, ...Array(width - r.length).fill('')];
  const line = (r) => `| ${pad(r).join(' | ')} |`;
  const head = line(rows[0]);
  const sep = `| ${Array(width).fill('---').join(' | ')} |`;
  return [head, sep, ...rows.slice(1).map(line)].join('\n');
}

function renderCell(children) {
  const parts = [];
  let buf = '';
  const flush = () => {
    const clean = buf.replace(/[ \t]*\n[ \t]*/g, ' ').replace(/\s{2,}/g, ' ').trim();
    if (clean) parts.push(clean);
    buf = '';
  };
  for (const c of children) {
    if (c.tag === 'p' || c.tag === 'div') {
      flush();
      const inner = renderCell(c.children);
      if (inner) parts.push(inner);
    } else if (c.tag === 'br') {
      flush();
    } else {
      buf += renderInline(c, true);
    }
  }
  flush();
  return parts.join('<br>');
}

function renderInline(node, inCell = false) {
  if (node.text !== undefined) return node.text;
  const cls = (node.attrs.class || '').split(/\s+/);
  const inner = () => node.children.map((c) => renderInline(c, inCell)).join('');
  switch (node.tag) {
    case 'br': return inCell ? '<br>' : '  \n';
    case 'b': case 'strong': { const t = inner().trim(); return t ? `**${t}**` : ''; }
    case 'i': case 'em': { const t = inner().trim(); return t ? `*${t}*` : ''; }
    case 'u': { const t = inner().trim(); return t ? `<u>${t}</u>` : ''; }
    case 'sup': { const t = inner().trim(); return t ? `<sup>${t}</sup>` : ''; }
    case 'sub': { const t = inner().trim(); return t ? `<sub>${t}</sub>` : ''; }
    case 'code': return inlineCodeMd(inner());
    case 'img': {
      const src = node.attrs.src || '';
      const full = /^https?:\/\//.test(src) ? src : `${siteBaseUrl()}${src.replace(/^\//, '')}`;
      return `![${node.attrs.alt || '題目附圖'}](${full})`;
    }
    case 'span': {
      if (cls.includes('math')) {
        const tex = expandLatexMacros(inner().trim());
        if (cls.includes('display') && !inCell) return `\n\n$$\n${tex}\n$$\n\n`;
        return `$${tex.replace(/\s*\n\s*/g, ' ')}$`;
      }
      if (cls.includes('blank')) return '________';
      if (cls.includes('url')) { const t = inner().trim(); return t ? `<${t}>` : ''; }
      if (cls.includes('pbar')) return inner().trim();
      if (cls.includes('phantom')) return '';
      return inner();
    }
    case 'p': case 'div': return inner();
    default: return inner();
  }
}

function renderListNode(node) {
  const items = [];
  for (const li of node.children.filter((c) => c.tag === 'li')) {
    const labNode = li.children.find((c) => c.tag === 'span' && (c.attrs.class || '').includes('lab'));
    const bodyNode = li.children.find((c) => c.tag === 'div');
    const lab = labNode ? renderInline(labNode).trim() : '';
    const content = renderBlocks(bodyNode ? bodyNode.children : li.children.filter((c) => c !== labNode)).trim();
    const lines = content.split('\n');
    const prefix = lab && lab !== '•' ? `- ${lab} ` : '- ';
    const first = `${prefix}${lines[0] || ''}`.trimEnd();
    const rest = lines.slice(1).map((l) => (l ? `  ${l}` : '')).join('\n');
    items.push(rest ? `${first}\n${rest}` : first);
  }
  return items.join('\n');
}

function renderBlocks(children) {
  const BLOCKS = new Set(['p', 'div', 'ol', 'ul', 'pre', 'table', 'blockquote', 'h4']);
  const out = [];
  let run = '';
  const flush = () => {
    const clean = run.replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
    if (clean) out.push(clean);
    run = '';
  };
  for (const node of children) {
    if (!BLOCKS.has(node.tag)) {
      run += renderInline(node);
      continue;
    }
    flush();
    const cls = (node.attrs.class || '').split(/\s+/);
    if (node.tag === 'p') {
      const text = node.children.map((c) => renderInline(c)).join('').replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
      if (text) out.push(text);
    } else if (node.tag === 'h4') {
      const text = node.children.map((c) => renderInline(c)).join('').trim();
      if (text) out.push(`#### ${text}`);
    } else if (node.tag === 'ol' || node.tag === 'ul') {
      const list = renderListNode(node);
      if (list) out.push(list);
    } else if (node.tag === 'pre') {
      out.push(renderCodeNode(node));
    } else if (node.tag === 'table') {
      const tbl = renderTableNode(node);
      if (tbl) out.push(tbl);
    } else if (node.tag === 'blockquote' || cls.includes('box')) {
      const inner = renderBlocks(node.children);
      if (inner) out.push(quoteLines(inner));
    } else if (cls.includes('unclear')) {
      const inner = renderBlocks(node.children);
      if (inner) out.push(quoteLines(`⚠️ ${inner}`));
    } else {
      const inner = renderBlocks(node.children);
      if (inner) out.push(inner);
    }
  }
  flush();
  return out.join('\n\n').replace(/\n{3,}/g, '\n\n').trim();
}

function htmlToMd(html) {
  return html ? renderBlocks(parseHtmlTree(html).children) : '';
}

function questionToMd(q) {
  const parts = [
    `### ${label(q)}`,
    `> 題型：${q.t}｜單元：${unitText(q)}｜[題庫連結](${questionUrl(q)})`,
  ];
  if (q.c !== undefined) parts.push(quoteLines(`**共用情境**\n\n${htmlToMd(DATA.shared[q.c])}`));
  if (q.i) parts.push(`> **原卷說明**：${htmlToMd(q.i).replace(/\n+/g, ' ')}`);
  parts.push(htmlToMd(q.h));
  return `${parts.join('\n\n')}\n`;
}

function buildMd({ ids, title, source, units, space }) {
  const firstUse = {};
  const out = [`# ${title}`, `共 ${ids.length} 題`];
  ids.forEach((id, i) => {
    const q = byId.get(id);
    const block = [];
    if (q.c !== undefined) {
      if (firstUse[q.c] === undefined) {
        firstUse[q.c] = i + 1;
        block.push(quoteLines(`**共用情境**\n\n${htmlToMd(DATA.shared[q.c])}`));
      } else {
        block.push(`> 情境同第 ${firstUse[q.c]} 題。`);
      }
    }
    block.push(source ? `## 第 ${i + 1} 題 — ${label(q)}` : `## 第 ${i + 1} 題`);
    const meta = [];
    if (units) meta.push(`單元：${unitText(q)}`);
    if (source) meta.push(`[題庫連結](${questionUrl(q)})`);
    if (meta.length) block.push(`> ${meta.join('｜')}`);
    if (q.i) block.push(`> **原卷說明**：${htmlToMd(q.i).replace(/\n+/g, ' ')}`);
    block.push(htmlToMd(q.h));
    if (space && q.t !== '選擇題') block.push('> **作答筆記：**\n>');
    out.push(block.join('\n\n'));
  });
  return `${out.join('\n\n---\n\n')}\n`;
}

async function copyText(text, successMsg) {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.append(ta);
      ta.select();
      const ok = document.execCommand('copy');
      ta.remove();
      if (!ok) throw new Error('copy failed');
    }
    toast(successMsg);
  } catch {
    toast('無法存取剪貼簿，請改用下載 .md');
  }
}

function downloadMd() {
  if (syncFromStorageIfChanged() || !paper.ids.length) return;
  const text = buildMd(paper);
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/markdown;charset=utf-8' }));
  a.download = `${paper.title.replace(/[\\/:*?"<>|\s]+/g, '_') || '練習卷'}.md`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  toast('已下載 Markdown (.md)');
}

/* ---------- LaTeX 下載 ---------- */
let texLoading;
function texVersionMatches(tex) {
  if (!tex || typeof tex !== 'object' || !tex.bodies || typeof tex.bodies !== 'object') return false;
  if (DATA.version && tex.version !== DATA.version) return false;
  return true;
}

function loadTex() {
  if (window.EXAM_TEX && !texVersionMatches(window.EXAM_TEX)) {
    window.EXAM_TEX = undefined;
    texLoading = undefined;
  }
  texLoading ||= new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = DATA.version ? `data/tex.js?v=${encodeURIComponent(DATA.version)}` : 'data/tex.js';
    const fail = (err) => {
      s.remove();
      texLoading = undefined; // 下次點擊可以重試
      reject(err || new Error('tex.js 載入失敗'));
    };
    s.onload = () => {
      if (texVersionMatches(window.EXAM_TEX)) {
        resolve(window.EXAM_TEX);
      } else {
        window.EXAM_TEX = undefined;
        fail(new Error('version-mismatch'));
      }
    };
    s.onerror = () => fail(new Error('tex.js 載入失敗'));
    document.head.append(s);
  });
  return texLoading;
}

const TEX_CHARS = { '\\': '\\textbackslash{}', '~': '\\textasciitilde{}', '^': '\\textasciicircum{}' };
const texEscape = (s) => s.replace(/[\\~^&%$#_{}]/g, (c) => TEX_CHARS[c] || `\\${c}`);

// 內容與「輸出項目」的勾選一致，順序比照網頁上的試卷。
function buildTex(tex, { ids, title, source, units, space }) {
  if (!texVersionMatches(tex)) throw new Error('version-mismatch');
  const firstUse = {};
  const out = [tex.head, '\\begin{document}', '\\pagestyle{plain}',
    `\\begin{center}{\\Large\\bfseries ${texEscape(title)}}\\\\[4pt]共 ${ids.length} 題\\end{center}`];
  ids.forEach((id, i) => {
    const q = byId.get(id);
    const entry = tex.bodies[id];
    if (!q || !entry) throw new Error('version-mismatch');
    const [body, instructions] = entry;
    const names = units ? q.u.map((c) => UNIT_NAME[c]).join(', ') : '';
    let note = '';
    if (q.c !== undefined) {
      if (!tex.shared || tex.shared[q.c] === undefined) throw new Error('version-mismatch');
      if (firstUse[q.c] === undefined) {
        firstUse[q.c] = i + 1;
        out.push('\\par\\medskip', tex.shared[q.c], '\\par\\medskip');
      } else note = `{\\small 情境同第 ${firstUse[q.c]} 題。\\par}\\smallskip`;
    }
    out.push(`\n% 第 ${i + 1} 題${source ? `：${id}` : ''}`);
    if (source) {
      const subj = q.g ? `${q.k}（${q.g}）` : q.k;
      out.push(`\\begin{examtag}{${q.y}}{${q.s}}{${subj}}{${q.t}}{${texEscape(q.n)}}{${names}}`, '\\end{examtag}');
    }
    out.push('\\begin{exercise}');
    if (names && !source) out.push(`{\\footnotesize\\sffamily 單元：${names}\\par}\\smallskip`);
    if (note) out.push(note);
    if (instructions) out.push(`{\\small\\bfseries ${instructions}\\par}\\smallskip`);
    out.push(body, '\\end{exercise}');
    if (space && q.t !== '選擇題') out.push('\\vspace{55mm}');
  });
  out.push('\\end{document}', '');
  return out.join('\n');
}

let preparing = false;
async function downloadTex() {
  if (preparing) return; // 資料還在載入時連點，只下載一次
  if (syncFromStorageIfChanged() || !paper.ids.length) return;
  preparing = true;
  try {
    const text = buildTex(await loadTex(), paper);
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([text], { type: 'application/x-tex' }));
    a.download = `${paper.title.replace(/[\\/:*?"<>|\s]+/g, '_') || '練習卷'}.tex`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    toast('已下載 .tex，請以 XeLaTeX 編譯');
  } catch (err) {
    toast(err && err.message === 'version-mismatch'
      ? '題庫與 LaTeX 資料版本不一致，請重新整理頁面後再試'
      : 'LaTeX 資料載入失敗，請重新整理後再試');
  } finally {
    preparing = false;
  }
}

/* ---------- 介面 ---------- */
let toastTimer;
function toast(message) {
  $('toast').textContent = message;
  $('toast').classList.add('on');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $('toast').classList.remove('on'), 2600);
}

function show(page) {
  $('browse').hidden = page !== 'browse';
  $('paper').hidden = page !== 'paper';
  for (const name of ['browse', 'paper']) {
    if (name === page) $(`tab-${name}`).setAttribute('aria-current', 'page');
    else $(`tab-${name}`).removeAttribute('aria-current');
  }
  syncFromStorageIfChanged();
  if (page === 'paper') drawPaper(); else drawList();
  scrollTo(0, 0);
}

function openFilters(open) {
  $('filters').classList.toggle('open', open);
  $('open-filters').setAttribute('aria-expanded', open);
  $('open-filters').textContent = open ? '收起篩選條件' : '篩選條件';
}

function toggleDrawer(which) {
  const panels = { exams: ['toggle-exams', 'panel-exams'], units: ['toggle-units', 'panel-units'] };
  for (const [key, [btnId, panelId]] of Object.entries(panels)) {
    const open = key === which ? $(panelId).hidden : false;
    $(panelId).hidden = !open;
    $(btnId).setAttribute('aria-expanded', open);
  }
}

function setViewMode(mode) {
  if (viewMode === mode) return;
  viewMode = mode;
  shown = pageStep();
  $('view-full').setAttribute('aria-pressed', mode === 'full');
  $('view-compact').setAttribute('aria-pressed', mode === 'compact');
  drawList();
}

let typing;
$('keyword').addEventListener('input', (e) => {
  clearTimeout(typing);
  typing = setTimeout(() => { filters.id = ''; filters.q = e.target.value; update(); }, 180);
});
$('unit-search').addEventListener('input', drawFilters);
$('only-verified').addEventListener('change', (e) => { filters.id = ''; filters.v = e.target.checked; update(); });
$('hide-unclear').addEventListener('change', (e) => { filters.id = ''; filters.x = e.target.checked; update(); });
$('filters').addEventListener('submit', (e) => e.preventDefault());
$('toggle-exams').addEventListener('click', () => toggleDrawer('exams'));
$('toggle-units').addEventListener('click', () => toggleDrawer('units'));
$('view-full').addEventListener('click', () => setViewMode('full'));
$('view-compact').addEventListener('click', () => setViewMode('compact'));
$('clear').addEventListener('click', () => {
  for (const key of KEYS) filters[key].clear();
  Object.assign(filters, { q: '', id: '', v: false, x: false });
  $('unit-search').value = '';
  update();
});
$('more').addEventListener('click', () => { shown += pageStep(); drawList(true); });
$('draw').addEventListener('submit', drawRandom);
$('open-filters').addEventListener('click', () => openFilters(!$('filters').classList.contains('open')));
$('show-results').addEventListener('click', () => { openFilters(false); scrollTo(0, 0); });
$('tab-browse').addEventListener('click', () => show('browse'));
$('tab-paper').addEventListener('click', () => show('paper'));
$('title').addEventListener('input', (e) => {
  if (syncFromStorageIfChanged()) return;
  paper.title = e.target.value;
  savePaper();
  const h = $('sheet').querySelector('h2');
  if (h) h.textContent = paper.title;
});
for (const [id, key] of [['p-source', 'source'], ['p-units', 'units'], ['p-space', 'space']]) {
  $(id).addEventListener('change', (e) => {
    if (syncFromStorageIfChanged()) return;
    paper[key] = e.target.checked;
    savePaper();
    drawPaper();
  });
}
const DATA_INDEX = new Map(DATA.questions.map((q, i) => [q.id, i]));
function sortPaper(mode) {
  if (syncFromStorageIfChanged()) return;
  paper.ids.sort((a, b) => {
    const qa = byId.get(a);
    const qb = byId.get(b);
    if (mode === 'year-desc') return (qb.y - qa.y) || (DATA_INDEX.get(a) - DATA_INDEX.get(b));
    if (mode === 'year-asc') return (qa.y - qb.y) || (DATA_INDEX.get(a) - DATA_INDEX.get(b));
    return (TYPES.indexOf(qa.t) - TYPES.indexOf(qb.t)) || (DATA_INDEX.get(a) - DATA_INDEX.get(b));
  });
  savePaper();
  drawPaper();
}
$('sort').addEventListener('click', () => sortPaper('type'));
$('sort-year-desc').addEventListener('click', () => sortPaper('year-desc'));
$('sort-year-asc').addEventListener('click', () => sortPaper('year-asc'));
$('shuffle').addEventListener('click', () => {
  if (syncFromStorageIfChanged()) return;
  shuffle(paper.ids);
  savePaper();
  drawPaper();
});
$('empty').addEventListener('click', () => {
  if (syncFromStorageIfChanged()) return;
  if (!confirm(`要移除試卷裡的 ${paper.ids.length} 題嗎？（標題與輸出設定將保留）`)) return;
  paper.ids = [];
  savePaper();
  drawPaper();
});
$('reset-local').addEventListener('click', () => {
  if (!confirm('要清除本機儲存的試卷題目、自訂標題與所有設定嗎？')) return;
  resetLocalPaper();
});
$('print').addEventListener('click', () => {
  if (syncFromStorageIfChanged() || !paper.ids.length) return;
  const old = document.title;
  document.title = paper.title || old; // 存成 PDF 時的預設檔名
  print();
  document.title = old;
});
$('md-copy').addEventListener('click', () => {
  if (syncFromStorageIfChanged() || !paper.ids.length) return;
  copyText(buildMd(paper), `已複製整份試卷 Markdown（共 ${paper.ids.length} 題）`);
});
$('md-dl').addEventListener('click', downloadMd);
$('tex').addEventListener('click', downloadTex);
addEventListener('hashchange', () => { readHash(); update(); });
addEventListener('focus', () => { syncFromStorageIfChanged(); });
addEventListener('storage', (e) => {
  if (e.key !== null && e.key !== PAPER_KEY) return;
  if (e.newValue === null) {
    syncedWithStorage = false;
    lastSavedRaw = null;
    storageWriteBlocked = false;
    resetPaperState();
    refreshPaperView();
    toast('本機試卷資料已在其他分頁清除');
  } else if (e.newValue !== lastSavedRaw) {
    loadPaper({ silent: true });
    refreshPaperView();
  }
});

buildFilters();
if (loadPaper()) savePaper();
readHash();
update();
