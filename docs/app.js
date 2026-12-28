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

const label = (q) => `${q.s} ${q.y} 年 ${SUBJECT_NAME[q.k]} ${q.n}`;
const compactOrigin = (q) => `${q.s} ${q.y} · ${q.n}`;
const unitText = (q) => q.u.map((c) => UNIT_NAME[c]).join('／');
const SITE_URL = 'https://jackief15.github.io/IM_past_exams/';
const REPORT_FORM = {
  url: 'https://docs.google.com/forms/d/e/1FAIpQLSf2beI4EeaL7_qUcoLqyS-k07Yti64sd5WxDXKQzzF3j534Nw/viewform',
  id: 'entry.1397457955',
  source: 'entry.1944797252',
  link: 'entry.1251740312',
};
const texPath = (q) => `tex/${q.s}/${q.id.split('__')[0]}.tex`;

function questionUrl(q) {
  const base = /^https?:$/.test(location.protocol) && !/^(localhost|127\.0\.0\.1)$/.test(location.hostname)
    ? `${location.origin}${location.pathname}`
    : SITE_URL;
  return `${base}#id=${encodeURIComponent(q.id)}`;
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
const filters = { k: new Set(), e: new Set(), t: new Set(), u: new Set(), q: '', id: '', v: false, x: false };
const paper = { ids: [], title: '資管所考古題練習卷', source: true, units: false, space: false };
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
  const id = p.get('id') || '';
  filters.id = byId.has(id) ? id : '';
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

function loadPaper() {
  let saved;
  try {
    saved = JSON.parse(localStorage.getItem('im-exam-paper'));
  } catch { /* 無法使用 localStorage 或內容損壞時，從空白試卷開始 */ }
  if (!saved || typeof saved !== 'object') return;
  // 逐欄檢查型別，壞掉的欄位維持預設值
  if (Array.isArray(saved.ids)) paper.ids = [...new Set(saved.ids)].filter((id) => byId.has(id));
  if (typeof saved.title === 'string') paper.title = saved.title;
  for (const key of ['source', 'units', 'space']) if (typeof saved[key] === 'boolean') paper[key] = saved[key];
}

function savePaper() {
  try { localStorage.setItem('im-exam-paper', JSON.stringify(paper)); } catch { /* 無法儲存時，試卷只在本次瀏覽有效 */ }
  $('paper-count').textContent = paper.ids.length;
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
    const at = paper.ids.indexOf(q.id);
    if (at < 0) paper.ids.push(q.id); else paper.ids.splice(at, 1);
    savePaper();
    paint();
  });
  paint();
}

const reportLinkHtml = (q) => `<a class="q-report" href="${reportUrl(q)}" target="_blank" rel="noopener noreferrer" title="回報本題錯字、排版、附圖或分類問題">回報問題</a>`;

function questionCard(q) {
  const el = document.createElement('article');
  el.className = 'q';
  if (viewMode === 'compact' && !filters.id) {
    el.innerHTML = `<div class="q-compact-row">
      <span class="q-compact-origin">${compactOrigin(q)}</span>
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
        detail.innerHTML = `<div class="q-compact-meta"><span>${label(q)} ｜ ${q.t} ｜ ${unitText(q)} ｜ ${q.v ? '✓ 已核對原卷' : '未核對原卷'}</span>${reportLinkHtml(q)}</div><div class="body">${bodyHtml(q)}</div>`;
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
          <h3>${q.s} ${q.y} 年 · ${q.n}</h3>
          <span class="type-tag">${q.t === '簡答（申論）題' ? '簡答申論' : q.t}</span>
          <span class="${q.v ? 'verified-dot' : 'unverified-dot'}">${q.v ? '✓ 已核對' : '未核對'}</span>
        </div>
        <p class="meta">${unitText(q)}</p>
      </div>
      <div class="q-actions">
        ${reportLinkHtml(q)}
        <button type="button" class="q-add"></button>
      </div>
    </header>
    <div class="body">${bodyHtml(q)}</div>`;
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
  for (const id of ['print', 'tex', 'empty', 'sort', 'shuffle']) $(id).disabled = none;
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
  const ids = paper.ids;
  if (act === 'remove') ids.splice(i, 1);
  else if (act === 'up' && i) [ids[i - 1], ids[i]] = [ids[i], ids[i - 1]];
  else if (act === 'down' && i < ids.length - 1) [ids[i + 1], ids[i]] = [ids[i], ids[i + 1]];
  else return;
  savePaper();
  drawPaper();
}

/* ---------- LaTeX 下載 ---------- */
let texLoading;
function loadTex() {
  texLoading ||= new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = 'data/tex.js';
    const fail = () => {
      s.remove();
      texLoading = undefined; // 下次點擊可以重試
      reject(new Error('tex.js 載入失敗'));
    };
    s.onload = () => (window.EXAM_TEX ? resolve(window.EXAM_TEX) : fail());
    s.onerror = fail;
    document.head.append(s);
  });
  return texLoading;
}

const TEX_CHARS = { '\\': '\\textbackslash{}', '~': '\\textasciitilde{}', '^': '\\textasciicircum{}' };
const texEscape = (s) => s.replace(/[\\~^&%$#_{}]/g, (c) => TEX_CHARS[c] || `\\${c}`);

// 內容與「輸出項目」的勾選一致，順序比照網頁上的試卷。
function buildTex(tex, { ids, title, source, units, space }) {
  const firstUse = {};
  const out = [tex.head, '\\begin{document}', '\\pagestyle{plain}',
    `\\begin{center}{\\Large\\bfseries ${texEscape(title)}}\\\\[4pt]共 ${ids.length} 題\\end{center}`];
  ids.forEach((id, i) => {
    const q = byId.get(id);
    const [body, instructions] = tex.bodies[id];
    const names = units ? q.u.map((c) => UNIT_NAME[c]).join(', ') : '';
    let note = '';
    if (q.c !== undefined) {
      if (firstUse[q.c] === undefined) {
        firstUse[q.c] = i + 1;
        out.push('\\par\\medskip', tex.shared[q.c], '\\par\\medskip');
      } else note = `{\\small 情境同第 ${firstUse[q.c]} 題。\\par}\\smallskip`;
    }
    out.push(`\n% 第 ${i + 1} 題${source ? `：${id}` : ''}`);
    if (source) {
      out.push(`\\begin{examtag}{${q.y}}{${q.s}}{${q.k}}{${q.t}}{${texEscape(q.n)}}{${names}}`, '\\end{examtag}');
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
  preparing = true;
  try {
    const text = buildTex(await loadTex(), paper);
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([text], { type: 'application/x-tex' }));
    a.download = `${paper.title.replace(/[\\/:*?"<>|\s]+/g, '_') || '練習卷'}.tex`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    toast('已下載 .tex，請以 XeLaTeX 編譯');
  } catch {
    toast('LaTeX 資料載入失敗，請重新整理後再試');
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
  paper.title = e.target.value;
  savePaper();
  const h = $('sheet').querySelector('h2');
  if (h) h.textContent = paper.title;
});
for (const [id, key] of [['p-source', 'source'], ['p-units', 'units'], ['p-space', 'space']]) {
  $(id).addEventListener('change', (e) => { paper[key] = e.target.checked; savePaper(); drawPaper(); });
}
$('sort').addEventListener('click', () => {
  const order = new Map(DATA.questions.map((q, i) => [q.id, TYPES.indexOf(q.t) * 1e5 + i]));
  paper.ids.sort((a, b) => order.get(a) - order.get(b));
  savePaper();
  drawPaper();
});
$('shuffle').addEventListener('click', () => { shuffle(paper.ids); savePaper(); drawPaper(); });
$('empty').addEventListener('click', () => {
  if (!confirm(`要移除試卷裡的 ${paper.ids.length} 題嗎？`)) return;
  paper.ids = [];
  savePaper();
  drawPaper();
});
$('print').addEventListener('click', () => {
  const old = document.title;
  document.title = paper.title || old; // 存成 PDF 時的預設檔名
  print();
  document.title = old;
});
$('tex').addEventListener('click', downloadTex);
addEventListener('hashchange', () => { readHash(); update(); });

buildFilters();
loadPaper();
savePaper();
readHash();
update();
