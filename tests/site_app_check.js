'use strict';
// 在 node 裡用最小的假 DOM 執行 docs/app.js，由 tests/test_build_site.py 呼叫。
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const docs = path.join(__dirname, '..', 'docs');
const read = (name) => fs.readFileSync(path.join(docs, name), 'utf8');
const sources = [read('data/questions.js'), read('app.js')].map((code) => new vm.Script(code));
const texSource = new vm.Script(read('data/tex.js'));

// 任何屬性、呼叫與迭代都合法的假元素；畫面本身不在這裡測。
function fake() {
  const own = {};
  const listeners = new Map();
  own.addEventListener = (type, fn) => {
    if (!listeners.has(type)) listeners.set(type, []);
    listeners.get(type).push(fn);
  };
  own.dispatch = (type, evt = {}) => {
    for (const fn of listeners.get(type) || []) fn(evt);
  };
  return new Proxy(function stub() {}, {
    get(_, key) {
      if (key === Symbol.iterator) return () => [][Symbol.iterator]();
      if (key === Symbol.toPrimitive) return () => '';
      return key in own ? own[key] : (own[key] = fake());
    },
    set(_, key, value) { own[key] = value; return true; },
    has: () => true,
    apply: () => fake(),
  });
}

function open({ hash = '', saved, store: sharedStore, setItem, replaceState } = {}) {
  const store = sharedStore || new Map(saved === undefined ? [] : [['im-exam-paper', saved]]);
  const scripts = [];
  const els = new Map();
  const winListeners = new Map();
  const location = { hash, pathname: '/', search: '' };
  const context = vm.createContext({
    URLSearchParams, setTimeout: () => 0, clearTimeout() {}, scrollTo() {},
    addEventListener(type, fn) {
      if (!winListeners.has(type)) winListeners.set(type, []);
      winListeners.get(type).push(fn);
    },
    Blob: class { constructor(parts) { this.text = parts.join(''); } },
    URL: { createObjectURL: (blob) => { context.files.push(blob.text); return ''; }, revokeObjectURL() {} },
    files: [], scripts, store, location, katex: { render() {} },
    history: { replaceState: replaceState || ((a, b, url) => { location.hash = url.startsWith('#') ? url : ''; }) },
    localStorage: {
      getItem: (k) => store.get(k) ?? null,
      setItem: (k, v) => (setItem ? setItem(k, v, store) : store.set(k, v)),
      removeItem: (k) => store.delete(k),
    },
    document: {
      getElementById: (id) => {
        if (!els.has(id)) els.set(id, fake());
        return els.get(id);
      },
      createElement(tag) {
        if (tag === 'template') {
          return { content: {}, set innerHTML(html) { this.content.textContent = html.replace(/<[^>]*>/g, ''); } };
        }
        if (tag !== 'script') return fake();
        const s = { remove() { scripts.splice(scripts.indexOf(s), 1); } };
        return s;
      },
      head: { append: (s) => scripts.push(s) },
    },
  });
  context.window = context;
  for (const source of sources) source.runInContext(context);
  context.run = (code) => vm.runInContext(code, context);
  context.el = (id) => els.get(id);
  context.emit = (type, evt = {}) => {
    for (const fn of winListeners.get(type) || []) fn(evt);
  };
  context.search = (words) => {
    context.words_ = words;
    return context.run('filters.q = words_; update(); matches.length');
  };
  return context;
}

const page = open();
const total = page.run('DATA.questions.length');
const count = (test) => page.run(`DATA.questions.filter((q) => ${test}).length`);
assert.equal(page.run('matches.length'), total);

// 關鍵字：出處（含簡稱與不加空白年度）、原卷說明、共用情境
assert.equal(page.search('成功大學'), count("q.s === '成功大學'"));
assert.ok(page.search('臺灣大學 114') >= count("q.s === '臺灣大學' && q.y === 114"));
assert.equal(page.search('台灣大學'), page.search('臺灣大學'));
assert.ok(page.search('臺大114') >= count("q.s === '臺灣大學' && q.y === 114"));
assert.equal(page.search('台大114'), page.search('臺大114'));
assert.ok(page.search('成大115') >= count("q.s === '成功大學' && q.y === 115"));
assert.ok(page.search('政大 113') >= count("q.s === '政治大學' && q.y === 113"));
assert.ok(page.search('政大 資管組') >= count("q.s === '政治大學' && q.g === '資管組'"));
assert.ok(page.search('北大114') >= count("q.s === '臺北大學' && q.y === 114"));
assert.equal(page.search('台北大學'), page.search('臺北大學'));
assert.ok(page.search('NTU114') >= count("q.s === '臺灣大學' && q.y === 114"));
assert.ok(page.search('複選題') >= count("(q.i || '').includes('複選題')"));
for (const [i, story] of page.run('sharedText').entries()) {
  const phrase = story.replace(/\s+/g, ' ').trim().slice(0, 24).trim();
  assert.ok(page.search(phrase) >= count(`q.c === ${i}`), `搜不到共用情境：${phrase}`);
}
assert.equal(page.search('絕對不會出現的字串'), 0);

// 網址：無效值忽略，有效值保留並能還原（含 #id 單題直連）
const at = (hash) => { const c = open({ hash }); return [c.run('matches.length'), c.location.hash]; };
for (const bad of ['#k=ds', '#t=abc', '#u=DS-99', '#e=NTU-999', '#id=NOPE_999__01', '#k=&u=']) assert.deepEqual(at(bad), [total, ''], bad);
assert.deepEqual(at('#u=DS-99,DS-20'), at('#u=DS-20'));
assert.deepEqual(at('#k=DS'), [count("q.k === 'DS'"), '#k=DS']);
assert.equal(at('#e=NTU-115-114,NCCU-114-113')[0],
  count("['NTU-115','NTU-114','NCCU-114','NCCU-113'].includes(q.e)"));
assert.deepEqual(at('#e=all&u=all&k=all'), [total, '#k=all&e=all&u=all']);

// 單題直連、政大 74 題舊 ID 相容與 Google Form 回報預填網址（固定使用公開 SITE_URL）
const sampleId = page.run('DATA.questions[0].id');
assert.deepEqual(at(`#id=${sampleId}`), [1, `#id=${sampleId}`]);
assert.deepEqual(at('#id=NCCU_114_ITC__05'), [1, '#id=NCCU_114_ITC_IM__05']);
const direct = open({ hash: `#id=${sampleId}` });
assert.equal(direct.run("toggle('k', 'DS'); filters.id"), '');
const intranet = open();
intranet.location.protocol = 'https:';
intranet.location.hostname = 'internal.corp.example';
intranet.location.origin = 'https://internal.corp.example';
intranet.location.pathname = '/secret-preview/';
const repUrl = new URL(intranet.run(`reportUrl(byId.get('${sampleId}'))`));
assert.equal(repUrl.origin + repUrl.pathname,
  'https://docs.google.com/forms/d/e/1FAIpQLSf2beI4EeaL7_qUcoLqyS-k07Yti64sd5WxDXKQzzF3j534Nw/viewform');
assert.equal(repUrl.searchParams.get('usp'), 'pp_url');
assert.equal(repUrl.searchParams.get('entry.1397457955'), sampleId);
assert.ok(repUrl.searchParams.get('entry.1944797252').includes(`tex/${page.run(`byId.get('${sampleId}').s`)}/${sampleId.split('__')[0]}.tex`));
assert.equal(repUrl.searchParams.get('entry.1251740312'), `https://jackief15.github.io/IM_past_exams/#id=${sampleId}`);

// 舊政大試卷存檔自動遷移 + 未知題號備份 + 清除本機試卷資料
const legacySaved = open({ saved: JSON.stringify({ ids: ['NCCU_114_ITC__05', 'NCCU_115_ITC__01', 'UNKNOWN_999__01'], title: '王小明 114001' }) });
assert.deepEqual([...legacySaved.run('paper.ids')], ['NCCU_114_ITC_IM__05', 'NCCU_115_ITC_IM__01']);
assert.ok(legacySaved.store.has('im-exam-paper-backup'));
assert.ok(legacySaved.el('toast').textContent.includes('原資料已另存備份'));
legacySaved.run('resetLocalPaper()');
assert.equal(legacySaved.run('paper.title'), '資管所考古題練習卷');
assert.equal(legacySaved.store.has('im-exam-paper'), false);
assert.equal(legacySaved.store.has('im-exam-paper-backup'), false);

// 多分頁清除保護：分頁 A 清除後，分頁 B（含休眠分頁無 storage 事件與即時分頁）皆不得把舊資料寫回
{
  const shared = new Map([['im-exam-paper', JSON.stringify({ ids: ['NCCU_114_ITC_IM__05', 'NCCU_115_ITC_IM__01'], title: '王小明 114001' })]]);
  const tabA = open({ store: shared });
  const tabSleepingSort = open({ store: shared });
  const tabSleepingTitle = open({ store: shared });
  const tabLive = open({ store: shared });
  tabA.run('resetLocalPaper()');
  assert.equal(shared.has('im-exam-paper'), false);

  // 未收到 storage 事件的分頁按排序或改標題，應清掉記憶體且不寫回舊資料
  tabSleepingSort.run("sortPaper('year-desc')");
  assert.deepEqual([...tabSleepingSort.run('paper.ids')], []);
  assert.equal(tabSleepingSort.run('paper.title'), '資管所考古題練習卷');
  assert.equal(shared.has('im-exam-paper'), false);

  tabSleepingTitle.el('title').dispatch('input', { target: { value: '王小明新標題' } });
  assert.deepEqual([...tabSleepingTitle.run('paper.ids')], []);
  assert.equal(tabSleepingTitle.run('paper.title'), '資管所考古題練習卷');
  assert.equal(shared.has('im-exam-paper'), false);

  // 收到 storage 刪除事件的分頁立即清空記憶體
  tabLive.emit('storage', { key: 'im-exam-paper', newValue: null });
  assert.deepEqual([...tabLive.run('paper.ids')], []);
  assert.equal(tabLive.run('paper.title'), '資管所考古題練習卷');
  assert.equal(shared.has('im-exam-paper'), false);
}

// 備份失敗與損壞存檔保護：不得誤報備份成功，也不得覆寫原存檔
{
  const rawCorrupt = '{oops';
  const corrupt = open({ saved: rawCorrupt });
  assert.equal(corrupt.store.get('im-exam-paper'), rawCorrupt);
  assert.ok(corrupt.el('toast').textContent.includes('未自動覆寫'));

  const rawUnknown = JSON.stringify({ ids: ['NCCU_114_ITC_IM__05', 'UNKNOWN_999__01'], title: '舊試卷' });
  let failBackup = true;
  const quotaTab = open({
    saved: rawUnknown,
    setItem(k, v, st) {
      if (failBackup && k === 'im-exam-paper-backup') throw new Error('QuotaExceededError');
      st.set(k, v);
    },
  });
  assert.equal(quotaTab.store.get('im-exam-paper'), rawUnknown);
  assert.equal(quotaTab.store.has('im-exam-paper-backup'), false);
  assert.ok(!quotaTab.el('toast').textContent.includes('原資料已另存備份'));
  assert.ok(quotaTab.el('toast').textContent.includes('備份失敗'));
  // 儲存空間仍滿時操作排序，仍不得覆寫唯一原存檔
  quotaTab.run("sortPaper('year-desc')");
  assert.equal(quotaTab.store.get('im-exam-paper'), rawUnknown);
  // 空間釋放後重試，先成功備份再安全更新主存檔
  failBackup = false;
  quotaTab.run('savePaper()');
  assert.equal(quotaTab.store.get('im-exam-paper-backup'), rawUnknown);
  assert.notEqual(quotaTab.store.get('im-exam-paper'), rawUnknown);
}

// 瀏覽器拒絕更新網址時，篩選照常運作
const strict = open({ replaceState() { throw new Error('SecurityError'); } });
assert.equal(strict.run("toggle('k', 'DS'); matches.length"), count("q.k === 'DS'"));

// 試卷存檔：壞掉的欄位用預設值，好的欄位保留
const [first, second] = page.run('DATA.questions.slice(0, 2).map((q) => q.id)');
const paperOf = (saved) => JSON.parse(open({ saved }).run('JSON.stringify(paper)'));
const blank = paperOf(undefined);
for (const bad of ['{oops', 'null', '5', '[]', '{"ids":"abc"}', '{"ids":5}', '{"ids":{"a":1}}', '{"title":5,"units":"yes"}']) {
  assert.deepEqual(paperOf(bad), blank, bad);
}
assert.deepEqual(paperOf(JSON.stringify({ ids: [first, 'NOPE', null, second, first], title: '卷', units: true, space: 1 })),
  { ...blank, ids: [first, second], title: '卷', units: true });

// LaTeX 下載：依勾選輸出、情境只印一次
const story = page.run('DATA.questions.filter((q) => q.c === 0).slice(0, 3).map((q) => q.id)');
const essay = page.run("DATA.questions.find((q) => q.t === '簡答（申論）題' && q.c === undefined).id");
const ids = [story[0], essay, story[1], story[2]];
texSource.runInContext(page);
const tex = (options) => {
  page.paper_ = { ids, title: 'a_b', source: false, units: false, space: false, ...options };
  const text = page.run('buildTex(EXAM_TEX, paper_)');
  return text.slice(text.lastIndexOf('\\begin{document}'));
};
const names = page.run(`byId.get('${essay}').u.map((c) => UNIT_NAME[c]).join(', ')`);
const plainTex = tex();
assert.ok(!plainTex.includes('examtag') && !plainTex.includes(names) && !ids.some((id) => plainTex.includes(id)));
assert.ok(!plainTex.includes('\\vspace{55mm}') && plainTex.includes('a\\_b'));
assert.equal(plainTex.split(page.EXAM_TEX.shared[0]).length, 2);
assert.equal(plainTex.split('情境同第 1 題').length, 3);
assert.equal(plainTex.split('\\begin{exercise}').length, ids.length + 1);
assert.ok(tex({ source: true }).includes('{}\n\\end{examtag}') && !tex({ source: true }).includes(names));
assert.ok(tex({ units: true }).includes(`單元：${names}`) && !tex({ units: true }).includes('examtag'));
assert.equal(tex({ source: true, units: true }).includes(`{${names}}\n\\end{examtag}`), true);
assert.equal(tex({ space: true }).split('\\vspace{55mm}').length, 2);

// Markdown 轉換與試卷匯出：全題庫可轉換、巨集展開、反引號/巢狀表格/附圖網址與試卷勾選
assert.equal(page.run('DATA.questions.every((q) => questionToMd(q).trim().length > 0)'), true);
const pkMd = page.run("questionToMd(byId.get('NCU_113_ITC__07'))");
assert.ok(!pkMd.includes('\\pk{') && pkMd.includes('\\underline{\\textbf{A}}'));
const btMd = page.run("questionToMd(byId.get('NCU_114_ITC__35'))");
assert.ok(btMd.includes('`` echo Today is = `date` ``'));
const nestMd = page.run("questionToMd(byId.get('NSYSU_110_ITC__37'))");
assert.ok(nestMd.includes('| <u>**id**</u> | **val** |') && nestMd.includes('| --- | --- |'));
const figQ = page.run("DATA.questions.find((q) => q.h.includes('figures/')).id");
assert.ok(page.run(`questionToMd(byId.get('${figQ}'))`).includes('https://jackief15.github.io/IM_past_exams/figures/'));
const md = (options) => {
  page.paper_ = { ids, title: '練習卷', source: false, units: false, space: false, ...options };
  return page.run('buildMd(paper_)');
};
const plainMd = md();
assert.ok(plainMd.includes('# 練習卷') && !plainMd.includes(names) && !plainMd.includes('作答筆記'));
assert.equal(plainMd.split('情境同第 1 題').length, 3);
const mdNames = page.run(`unitText(byId.get('${essay}'))`);
assert.ok(md({ source: true, units: true, space: true }).includes(`單元：${mdNames}`));
assert.equal(md({ space: true }).split('作答筆記').length, 2);

// 試卷排序：依年度由大到小／由小到大，同年度維持原卷題序
const yearSample = page.run("[110, 115, 112, 115].map((y, idx) => DATA.questions.filter((q) => q.y === y)[idx].id)");
page.sample_ = yearSample;
const descYears = [...page.run("paper.ids = [...sample_]; sortPaper('year-desc'); paper.ids.map((id) => byId.get(id).y)")];
assert.deepEqual(descYears, [115, 115, 112, 110]);
const ascYears = [...page.run("paper.ids = [...sample_]; sortPaper('year-asc'); paper.ids.map((id) => byId.get(id).y)")];
assert.deepEqual(ascYears, [110, 112, 115, 115]);

// 分組試卷（如政大資管組）：標題、精簡列、Markdown 與 LaTeX 下載皆標註組別
const groupedId = page.run("DATA.questions.find((q) => q.g === '資管組')?.id");
assert.ok(groupedId, '應存在標註資管組的題目');
assert.ok(page.run(`label(byId.get('${groupedId}'))`).includes('計算機概論（資管組）'));
assert.ok(page.run(`compactOrigin(byId.get('${groupedId}'))`).includes('資管組'));
assert.ok(page.run(`questionCard(byId.get('${groupedId}')).innerHTML`).includes('（資管組） · '));
assert.ok(page.run(`questionToMd(byId.get('${groupedId}'))`).includes('計算機概論（資管組）'));
page.paper_ = { ids: [groupedId], title: '組別測試', source: true, units: false, space: false };
assert.ok(page.run('buildTex(EXAM_TEX, paper_)').includes('{ITC（資管組）}'));

// 確認取消「顯示題目出處」時不含內部來源註解，且移除重複題號前綴
const tikzId = 'NCU_107_DS__01';
const numberedId = 'NCU_105_ITC__04';
page.paper_ = { ids: [tikzId, numberedId], title: 'clean', source: false, units: false, space: false };
const cleanTex = page.run('buildTex(EXAM_TEX, paper_)');
assert.ok(!cleanTex.includes('Source:') && !cleanTex.includes('NCU_107_DS'));
assert.ok(!cleanTex.includes('\\begin{exercise}\n4.'));

// 確認 questions.js 與 tex.js 共用版本號且載入時帶上 ?v=
assert.ok(page.run('Boolean(DATA.version && EXAM_TEX.version && DATA.version === EXAM_TEX.version)'));

// 多單元交集（AND）篩選與命題分析分頁互動跳轉
{
  const orCount = count("q.u.includes('MIS-04') || q.u.includes('MIS-11')");
  const andCount = count("q.u.includes('MIS-04') && q.u.includes('MIS-11')");
  assert.ok(andCount > 0 && orCount > andCount);
  assert.deepEqual(at('#u=MIS-04,MIS-11'), [orCount, '#u=MIS-04%2CMIS-11']);
  assert.deepEqual(at('#u=MIS-04,MIS-11&ua=1'), [andCount, '#u=MIS-04%2CMIS-11&ua=1']);
  assert.deepEqual(at('#u=MIS-04&ua=1'), [count("q.u.includes('MIS-04')"), '#u=MIS-04']);

  // 英文代表題號一律包含羅馬大題與原題號（如 NCKU_115_ITC I-15）
  assert.equal(page.run("DATA.questions.every((q) => /^[A-Z]+_\\d{3}_[A-Z]+(?:_[A-Z]+)? [IVX]+-/.test(englishRef(q)))"), true);

  const anPage = open();
  anPage.run("show('analysis')");
  assert.equal(anPage.el('analysis').hidden, false);
  assert.equal(anPage.el('browse').hidden, true);
  assert.ok(anPage.el('analysis').innerHTML.includes('高頻跨單元整合'));
  const summary = JSON.parse(anPage.run('JSON.stringify(computeAnalytics())'));
  assert.equal(summary.totalExams, page.run('DATA.exams'));
  assert.equal(summary.totalQuestions, total);
  assert.equal(summary.cooccurrence.ALL.length, 15);
  assert.equal(summary.themes.length, 9);
  for (const theme of summary.themes) {
    for (const ref of theme.recentRefs) {
      assert.match(ref.ref, /^[A-Z]+_\d{3}_[A-Z]+(?:_[A-Z]+)? [IVX]+-/);
    }
  }

  // 點「單元組合」中的單一單元 → 篩選該單一單元
  const pair = summary.cooccurrence.ALL[0];
  anPage.run(`jumpToFilter({ u: ['${pair.u1}'] })`);
  assert.equal(anPage.el('browse').hidden, false);
  assert.equal(anPage.run('filters.ua'), false);
  assert.equal(anPage.run('matches.length'), count(`q.u.includes('${pair.u1}')`));

  // 點「單元組合」共現題數 → 篩選同時包含兩單元（AND），題數與分析表一致
  anPage.run(`jumpToFilter({ u: ['${pair.u1}', '${pair.u2}'], ua: true })`);
  assert.equal(anPage.run('filters.ua'), true);
  assert.ok(anPage.location.hash.includes('ua=1'));
  assert.equal(anPage.run('matches.length'), pair.qCount);

  // 點「近期代表題號」→ 精準跳轉單題
  const sampleRef = summary.themes[0].recentRefs[0];
  anPage.run(`jumpToFilter({ id: '${sampleRef.id}' })`);
  assert.equal(anPage.run('matches.length'), 1);
  assert.equal(anPage.location.hash, `#id=${sampleRef.id}`);

  // 點政大科技組 ITC → 精準對應分析表總題數
  const techRow = summary.overview.find((r) => r.subject === 'ITC' && r.group === '科技組');
  anPage.run(`jumpToFilter({ k: ['ITC'], e: yearsOf('${techRow.schoolCode}').map((y) => '${techRow.schoolCode}-' + y), q: '科技組' })`);
  assert.equal(anPage.run('matches.length'), techRow.qCount);

  // 題庫瀏覽列表排序：年度新→舊、舊→新與還原預設順序，且跨篩選保留
  anPage.run("setBrowseSort('year-desc')");
  assert.equal(anPage.run('matches[0].y >= matches[matches.length - 1].y && matches[0].y === 115 && matches[matches.length - 1].y === 105'), true);
  anPage.run("setBrowseSort('year-asc')");
  assert.equal(anPage.run('matches[0].y <= matches[matches.length - 1].y && matches[0].y === 105 && matches[matches.length - 1].y === 115'), true);
  // 切換篩選時應維持目前年度排序
  anPage.run("jumpToFilter({ k: ['MIS'] })");
  assert.equal(anPage.run('matches[0].y === 105 && matches[matches.length - 1].y === 115'), true);
  anPage.run("setBrowseSort('default')");
  assert.equal(anPage.run('matches.every((q, i) => i === 0 || DATA_INDEX.get(matches[i - 1].id) < DATA_INDEX.get(q.id))'), true);
}

// 載入中連點只載入、下載一次；失敗後可以重試
let finished = false; // 若有 Promise 永遠不結束，node 會直接退出，不能當成通過
process.on('exit', (code) => { if (!code && !finished) { console.error('LaTeX 下載測試沒有跑完'); process.exitCode = 1; } });
(async () => {
  const c = open({ saved: JSON.stringify({ ids: [first] }) });
  const failed = [c.run('downloadTex()'), c.run('downloadTex()')];
  assert.equal(c.scripts.length, 1);
  assert.ok(c.scripts[0].src.startsWith('data/tex.js?v='));
  c.scripts[0].onerror();
  await Promise.all(failed);
  assert.deepEqual([c.scripts.length, c.files.length], [0, 0]);
  const clicks = [c.run('downloadTex()'), c.run('downloadTex()'), c.run('downloadTex()')];
  assert.equal(c.scripts.length, 1);
  texSource.runInContext(c);
  c.scripts[0].onload();
  await Promise.all(clicks);
  assert.equal(c.files.length, 1);
  await c.run('downloadTex()');
  assert.deepEqual([c.scripts.length, c.files.length], [1, 2]);

  // 版本不一致時禁止下載舊版 TeX，待載入相符版本後可正常恢復
  const v = open({ saved: JSON.stringify({ ids: [first] }) });
  const staleDownload = v.run('downloadTex()');
  assert.equal(v.scripts.length, 1);
  v.EXAM_TEX = { version: 'old0000000', head: '', shared: [], bodies: { [first]: ['OLD_STALE', ''] } };
  v.scripts[0].onload();
  await staleDownload;
  assert.deepEqual([v.scripts.length, v.files.length], [0, 0]);
  assert.equal(v.EXAM_TEX, undefined);
  assert.ok(v.el('toast').textContent.includes('版本不一致'));
  assert.throws(() => v.run(`buildTex({ version: 'old0000000', head: '', shared: [], bodies: {} }, paper)`), /version-mismatch/);

  const goodDownload = v.run('downloadTex()');
  assert.equal(v.scripts.length, 1);
  texSource.runInContext(v);
  v.scripts[0].onload();
  await goodDownload;
  assert.equal(v.files.length, 1);
  finished = true;
})().catch((error) => { console.error(error); process.exit(1); });
