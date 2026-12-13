(() => {
  'use strict';

  const PAGE_SIZE = 20;
  // Years that have a historical-basemaps map (negative = BCE). Viewer: github.com/MrWengKB/historical-basemaps-Chinese
  const MAP_URL = 'https://mrwengkb.github.io/historical-basemaps-Chinese/';
  const MAP_YEARS = [-123000, -10000, -8000, -5000, -4000, -3000, -2000, -1500, -1000, -700, -500, -400, -323, -300, -200, -100, -1, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000, 1100, 1200, 1279, 1300, 1400, 1492, 1500, 1530, 1600, 1650, 1700, 1715, 1783, 1800, 1815, 1871, 1872, 1873, 1878, 1879, 1880, 1900, 1914, 1920, 1930, 1938, 1945, 1960, 1994, 2000, 2010, 2012];
  const STORE = 'worldchronicles.v1';

  const REGIONS = [
    { id: 'china', zh: '中国', en: 'China' },
    { id: 'japan', zh: '日本', en: 'Japan' },
    { id: 'europe', zh: '欧洲', en: 'Europe' },
    { id: 'west_asia', zh: '西亚', en: 'Western Asia' },
    { id: 'central_asia', zh: '中亚', en: 'Middle Asia' },
    { id: 'north_america', zh: '北美洲', en: 'North America' },
    { id: 'latin_america', zh: '拉丁美洲', en: 'Latin America' },
    { id: 'africa', zh: '非洲', en: 'Africa' },
    { id: 'southeast_asia', zh: '东南亚', en: 'South East Asia' },
    { id: 'south_asia', zh: '印度次大陆', en: 'Indian Subcontinent' },
    { id: 'oceania', zh: '澳大利亚与大洋洲', en: 'Australia and Oceania' },
  ];
  const REGION_BY_ID = Object.fromEntries(REGIONS.map(r => [r.id, r]));

  const T = {
    zh: {
      title: '世界编年史', from: '起始年份', to: '结束年份', year: '年份', more: '更多…',
      moreTitle: '选择地区', replaceHint: (name) => `用「${name}」替换哪一列？`,
      pickHint: '点选一个地区来显示。', first: '首页', prev: '上一页', next: '下一页', last: '末页',
      page: (p, n) => `第 ${p} / ${n} 页`, empty: '这个年份范围内没有事件。',
      stats: (rows, ev) => `共 ${rows} 行 · 全库 ${ev} 个事件`, loading: '正在加载…',
      wiki: '在维基百科阅读 ↗', wikiOther: '在英文维基百科阅读 ↗', wikiJa: '在日文维基百科阅读 ↗', approx: '约',
      foot: '点击事件查看简介，点击带下划线的年份查看当年地图。数据持续扩充中。', mapTitle: (y) => `${y}世界地图`, mapOpen: '在新窗口打开 ↗', req: '功能建议', searchPh: '搜索事件、人物、地名…', searchLoading: '正在加载搜索索引…', searchNone: '没有找到相关事件。', searchCount: (n, shown) => n > shown ? `找到 ${n} 条，显示前 ${shown} 条` : `找到 ${n} 条`, loadErr: '数据加载失败，请刷新重试。',
    },
    en: {
      title: 'WorldChronicles', from: 'From', to: 'To', year: 'Year', more: 'More…',
      moreTitle: 'Choose a region', replaceHint: (name) => `Replace which column with “${name}”?`,
      pickHint: 'Tap a region to show it.', first: 'First', prev: 'Prev', next: 'Next', last: 'Last',
      page: (p, n) => `Page ${p} of ${n}`, empty: 'No events in this range.',
      stats: (rows, ev) => `${rows} rows · ${ev} events in total`, loading: 'Loading…',
      wiki: 'Read on Wikipedia ↗', wikiOther: 'Read on Chinese Wikipedia ↗', wikiJa: 'Read on Japanese Wikipedia ↗', approx: 'c.',
      foot: 'Tap an event for a short summary, or an underlined year to see that year’s map. The dataset keeps growing.', mapTitle: (y) => `World map, ${y}`, mapOpen: 'Open in new tab ↗', req: 'Feature request', searchPh: 'Search events, people, places…', searchLoading: 'Loading search index…', searchNone: 'No matching events.', searchCount: (n, shown) => n > shown ? `${n} found, showing the first ${shown}` : `${n} found`, loadErr: 'Could not load data. Please refresh.',
    },
  };

  // ---------- state ----------
  // Column order: all regions, the first N are shown (N depends on screen width).
  const DEFAULT_ORDER = ['china', 'europe', 'west_asia', 'japan', 'south_asia', 'north_america',
    'africa', 'latin_america', 'southeast_asia', 'central_asia', 'oceania'];
  function makeOrder(pref) {
    const first = Array.isArray(pref) ? pref.filter((c, i) => REGION_BY_ID[c] && pref.indexOf(c) === i) : [];
    return first.concat(DEFAULT_ORDER.filter(c => !first.includes(c)));
  }
  function colCount() {
    const w = window.innerWidth;
    return w >= 1500 ? 7 : w >= 1250 ? 6 : w >= 1000 ? 5 : w >= 700 ? 4 : 3;
  }
  const saved = (() => { try { return JSON.parse(localStorage.getItem(STORE)) || {}; } catch { return {}; } })();
  const state = {
    lang: saved.lang === 'en' ? 'en' : 'zh',
    order: makeOrder(saved.order || saved.cols),
    start: saved.start ?? null,
    end: saved.end ?? null,
    page: 1,
  };
  let nCols = colCount();
  const visCols = () => state.order.slice(0, nCols);
  const save = () => localStorage.setItem(STORE, JSON.stringify({ lang: state.lang, order: state.order, start: state.start, end: state.end }));

  let rows = [];        // [{key, from, to, approx, cells:{region:[ev]}}]
  let totalEvents = 0;

  const $ = (id) => document.getElementById(id);
  const t = (k, ...a) => { const v = T[state.lang][k]; return typeof v === 'function' ? v(...a) : v; };

  // ---------- year helpers ----------
  // Years: negative = BCE (no year 0). Before 3000 BCE rows are 500-year bands,
  // 3000–1001 BCE are 100-year bands, from 1000 BCE on one row per year.
  function bandOf(y) {
    if (y < -3000) { const s = Math.floor(y / 500) * 500; return { from: s, to: s + 500, approx: true }; }
    if (y < -1000) { const s = Math.floor(y / 100) * 100; return { from: s, to: s + 100, approx: true }; }
    return { from: y, to: y, approx: false };
  }
  // Band boundaries are stored as "years before 0" style integers: e.g. from=-3500,to=-3000 means 3500–3000 BCE.
  function fmtYear(y, lang = state.lang) {
    if (y < 0) return lang === 'zh' ? `公元前${-y}年` : `${-y} BCE`;
    return lang === 'zh' ? `${y}年` : `${y}`;
  }
  // The map year for a row: exact match, or a map year inside an approximate band.
  function mapYearOf(r) {
    return MAP_YEARS.find(y => r.approx ? (y >= r.from && y < r.to) : y === r.from);
  }
  function rowLabelHTML(r) {
    const my = mapYearOf(r);
    const inner = rowLabelText(r);
    return my === undefined ? inner : `<button type="button" class="maplink" data-map="${my}">${inner}</button>`;
  }
  function rowLabelText(r) {
    if (!r.approx) return esc(fmtYear(r.from));
    const a = -r.from, b = -r.to;
    return state.lang === 'zh'
      ? `前${a}–<wbr>前${b}年<span class="approx">（约）</span>`
      : `${a}–<wbr>${b} BCE<span class="approx">approx.</span>`;
  }

  // ---------- CSV ----------
  function parseCSV(text) {
    const out = []; let row = [], f = '', q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) {
        if (c === '"') { if (text[i + 1] === '"') { f += '"'; i++; } else q = false; }
        else f += c;
      } else if (c === '"') q = true;
      else if (c === ',') { row.push(f); f = ''; }
      else if (c === '\n') { row.push(f); out.push(row); row = []; f = ''; }
      else if (c !== '\r') f += c;
    }
    if (f !== '' || row.length) { row.push(f); out.push(row); }
    return out;
  }

  // ---------- data loading ----------
  // data/index.json lists the 500-year files and every empty row key, so the full row list
  // (and pagination) is known up front; event files are fetched only for the page shown.
  const chunkOf = (y) => y >= 1900 ? Math.floor(y / 50) * 50 : y >= 1500 ? Math.floor(y / 100) * 100 : Math.floor(y / 500) * 500;
  const loaded = new Map(); // chunk start -> Promise
  let rowByKey = new Map();
  function buildSkeleton(ix) {
    const empty = new Set(ix.empty);
    rows = [];
    for (let y = ix.min; y <= ix.max; y = y < -3000 ? y + 500 : y < -1000 ? y + 100 : (y === -1 ? 1 : y + 1)) {
      if (!empty.has(y)) rows.push({ key: y, ...bandOf(y), cells: {} });
    }
    rowByKey = new Map(rows.map(r => [r.key, r]));
    totalEvents = ix.total;
    availChunks = new Set(Object.keys(ix.chunks).map(Number));
  }
  let availChunks = new Set();
  function addRecords(records) {
    const head = records.shift();
    const idx = Object.fromEntries(head.map((h, i) => [h.trim(), i]));
    const touched = new Set();
    for (const rec of records) {
      if (rec.length < head.length) continue;
      const region = rec[idx.region];
      const year = parseInt(rec[idx.year], 10);
      if (!REGION_BY_ID[region] || !Number.isFinite(year) || year === 0) continue;
      const r = rowByKey.get(bandOf(year).from);
      if (!r) continue;
      (r.cells[region] ||= []).push({
        year, region,
        name: { zh: rec[idx.name_zh], en: rec[idx.name_en] },
        desc: { zh: rec[idx.desc_zh], en: rec[idx.desc_en] },
        wiki: { zh: rec[idx.wiki_zh], en: rec[idx.wiki_en], ja: idx.wiki_ja == null ? '' : rec[idx.wiki_ja] },
      });
      touched.add(r);
    }
    for (const r of touched) for (const k in r.cells) r.cells[k].sort((a, b) => a.year - b.year);
  }
  function loadChunk(c) {
    if (!availChunks.has(c)) return Promise.resolve();
    if (!loaded.has(c)) {
      loaded.set(c, fetch(`data/events/${c}.csv`, { cache: 'no-cache' })
        .then(res => { if (!res.ok) throw new Error(res.status); return res.text(); })
        .then(txt => addRecords(parseCSV(txt)))
        .catch(err => { loaded.delete(c); throw err; }));
    }
    return loaded.get(c);
  }

  // ---------- range options ----------
  function rangeOptions() {
    const opts = new Set();
    const minY = rows.length ? rows[0].from : -10000;
    const maxY = rows.length ? rows[rows.length - 1].to : new Date().getFullYear();
    for (let y = Math.floor(minY / 500) * 500; y < -3000; y += 500) opts.add(y);
    for (let y = -3000; y < -1000; y += 100) opts.add(y);
    for (let y = -1000; y < 0; y += 100) opts.add(y);
    opts.add(1);
    for (let y = 100; y < 1500; y += 100) opts.add(y);
    for (let y = 1500; y < 1800; y += 50) opts.add(y);
    for (let y = 1800; y <= maxY; y += 10) opts.add(y);
    opts.add(minY); opts.add(maxY);
    return [...opts].filter(y => y !== 0 && y >= minY && y <= maxY).sort((a, b) => a - b);
  }

  function fillRangeSelects() {
    const opts = rangeOptions();
    const minY = opts[0], maxY = opts[opts.length - 1];
    if (state.start == null || !opts.includes(state.start)) state.start = minY;
    if (state.end == null || !opts.includes(state.end)) state.end = maxY;
    for (const [sel, val] of [[$('startSel'), state.start], [$('endSel'), state.end]]) {
      sel.innerHTML = opts.map(y => `<option value="${y}"${y === val ? ' selected' : ''}>${esc(fmtYear(y))}</option>`).join('');
    }
  }

  function visibleRows() {
    const s = Math.min(state.start, state.end), e = Math.max(state.start, state.end);
    return rows.filter(r => r.to >= s && r.from <= e);
  }

  // ---------- rendering ----------
  function esc(s) { return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }
  const rName = (id) => REGION_BY_ID[id][state.lang];

  function renderStatic() {
    document.documentElement.lang = state.lang === 'zh' ? 'zh-CN' : 'en';
    document.title = state.lang === 'zh' ? '世界编年史 · WorldChronicles' : 'WorldChronicles · 世界编年史';
    document.querySelectorAll('[data-i18n]').forEach(el => { el.textContent = t(el.dataset.i18n); });
    $('langBtn').textContent = state.lang === 'zh' ? 'EN' : '中文';
    $('searchBox').placeholder = t('searchPh');
  }

  function renderRegionBar() {
    const bar = $('regionBar');
    bar.innerHTML = visCols().map(id => `<button type="button" class="chip on" data-col="${id}">${esc(rName(id))}</button>`).join('') +
      `<button type="button" class="chip more" id="moreBtn">${esc(t('more'))}</button>`;
  }

  function renderTable() {
    $('headRow').innerHTML = `<th class="ycol">${esc(t('year'))}</th>` +
      visCols().map(id => `<th>${esc(rName(id))}</th>`).join('');
    const vis = visibleRows();
    const pages = Math.max(1, Math.ceil(vis.length / PAGE_SIZE));
    state.page = Math.min(Math.max(1, state.page), pages);
    const slice = vis.slice((state.page - 1) * PAGE_SIZE, state.page * PAGE_SIZE);
    const need = [...new Set(slice.flatMap(r => [chunkOf(r.from), chunkOf(r.to)]))];
    const pending = need.filter(c => availChunks.has(c) && !loaded.has(c));
    const settle = Promise.all(need.map(loadChunk));
    if (pending.length) {
      const myPage = state.page;
      settle.then(() => { if (state.page === myPage) renderTable(); })
        .catch(err => { console.error(err); $('empty').hidden = false; $('empty').textContent = t('loadErr'); });
    }
    $('body').innerHTML = slice.map(r => {
      const cells = visCols().map(id => {
        const evs = r.cells[id] || [];
        return `<td>${evs.map(ev => `<button type="button" class="ev" data-k="${r.key}" data-r="${id}" data-i="${evs.indexOf(ev)}">${esc(ev.name[state.lang] || ev.name.zh || ev.name.en)}</button>`).join('')}</td>`;
      }).join('');
      return `<tr><td class="ycol">${rowLabelHTML(r)}</td>${cells}</tr>`;
    }).join('');
    $('empty').hidden = vis.length > 0;
    $('empty').textContent = t('empty');
    renderPager(pages);
    $('stats').textContent = t('stats', vis.length, totalEvents);
  }

  function renderPager(pages) {
    const p = state.page;
    const opts = Array.from({ length: pages }, (_, i) => `<option value="${i + 1}"${i + 1 === p ? ' selected' : ''}>${esc(t('page', i + 1, pages))}</option>`).join('');
    $('pager').innerHTML =
      `<button type="button" data-p="1" ${p === 1 ? 'disabled' : ''} aria-label="${esc(t('first'))}">«</button>` +
      `<button type="button" data-p="${p - 1}" ${p === 1 ? 'disabled' : ''} aria-label="${esc(t('prev'))}">‹</button>` +
      `<select id="pageSel" aria-label="page">${opts}</select>` +
      `<button type="button" data-p="${p + 1}" ${p === pages ? 'disabled' : ''} aria-label="${esc(t('next'))}">›</button>` +
      `<button type="button" data-p="${pages}" ${p === pages ? 'disabled' : ''} aria-label="${esc(t('last'))}">»</button>`;
  }

  function renderAll() { renderStatic(); fillRangeSelects(); renderRegionBar(); renderTable(); }

  // ---------- popups ----------
  function openSheet(el) { el.hidden = false; el.querySelector('.x').focus(); }
  function closeSheets() {
    document.querySelectorAll('.sheet').forEach(s => { s.hidden = true; });
    $('mapFrame').removeAttribute('src');
  }

  function wikiUrl(lang, title) {
    const [page, frag] = title.split('#');
    return `https://${lang}.wikipedia.org/wiki/${encodeURIComponent(page.replace(/ /g, '_'))}` + (frag ? '#' + encodeURIComponent(frag.replace(/ /g, '_')) : '');
  }

  function showEvent(ev) {
    const L = state.lang, O = L === 'zh' ? 'en' : 'zh';
    $('popTitle').textContent = ev.name[L] || ev.name[O];
    const yr = (ev.year < -1000 ? t('approx') + (L === 'en' ? ' ' : '') : '') + fmtYear(ev.year);
    $('popMeta').textContent = `${yr} · ${rName(ev.region)}`;
    $('popDesc').textContent = ev.desc[L] || '';   // never show a summary in the other language
    const link = $('popLink');
    if (ev.wiki[L]) { link.href = wikiUrl(L, ev.wiki[L]); link.textContent = t('wiki'); link.hidden = false; }
    else if (ev.wiki[O]) { link.href = wikiUrl(O, ev.wiki[O]); link.textContent = t('wikiOther'); link.hidden = false; }
    else if (ev.wiki.ja) { link.href = wikiUrl('ja', ev.wiki.ja); link.textContent = t('wikiJa'); link.hidden = false; }   // Japan column only
    else { link.hidden = true; link.removeAttribute('href'); }
    openSheet($('popup'));
    if (window.gtag) gtag('event', 'view_event', { event_label: ev.name.en || ev.name.zh });
  }

  function showMap(y) {
    const url = `${MAP_URL}?year=${y}&lang=${state.lang}`;
    $('mapTitle').textContent = t('mapTitle', fmtYear(y));
    $('mapFrame').src = url + '&embed=1';
    $('mapOpen').href = url; $('mapOpen').textContent = t('mapOpen');
    openSheet($('mapPop'));
    if (window.gtag) gtag('event', 'view_map', { event_label: String(y) });
  }

  function showMore(pending) {
    const body = $('moreBody');
    $('moreTitle').textContent = t('moreTitle');
    if (!pending) {
      const others = REGIONS.filter(r => !visCols().includes(r.id));
      body.innerHTML = `<p class="more-hint">${esc(t('pickHint'))}</p><div class="more-list">` +
        others.map(r => `<button type="button" class="chip" data-pick="${r.id}">${esc(r[state.lang])}</button>`).join('') + '</div>';
    } else {
      body.innerHTML = `<p class="more-hint">${esc(t('replaceHint', rName(pending)))}</p><div class="more-list">` +
        visCols().map((id, i) => `<button type="button" class="chip on" data-replace="${i}" data-with="${pending}">${esc(rName(id))}</button>`).join('') + '</div>';
    }
    openSheet($('moreMenu'));
  }

  // ---------- search ----------
  // data/search-<lang>.json holds [year, region index, title, aliases?] for every event; it is fetched
  // the first time the search box is used, so the page itself never has to load all event files.
  const MAX_RESULTS = 100;
  const searchIdx = {}; // lang -> Promise<{regions, e}>
  const norm = (s) => String(s || '').toLowerCase().replace(/\s+/g, ' ').trim();
  function loadSearch(lang = state.lang) {
    if (!searchIdx[lang]) {
      searchIdx[lang] = fetch(`data/search-${lang}.json`, { cache: 'no-cache' })
        .then(res => { if (!res.ok) throw new Error(res.status); return res.json(); })
        .then(ix => { ix.e.forEach(e => { e.n = norm(e[2]) + (e[3] ? '|' + norm(e[3]) : ''); }); return ix; })
        .catch(err => { delete searchIdx[lang]; throw err; });
    }
    return searchIdx[lang];
  }
  let searchSeq = 0;
  async function runSearch() {
    const q = norm($('searchBox').value), box = $('searchResults'), my = ++searchSeq;
    if (!q) { box.hidden = true; box.innerHTML = ''; return; }
    box.hidden = false;
    if (!searchIdx[state.lang]) box.innerHTML = `<p class="sr-note">${esc(t('searchLoading'))}</p>`;
    let ix;
    try { ix = await loadSearch(); } catch (err) { console.error(err); box.innerHTML = `<p class="sr-note">${esc(t('loadErr'))}</p>`; return; }
    if (my !== searchSeq) return;
    const terms = q.split(' ');
    const hits = ix.e.filter(e => terms.every(w => e.n.includes(w)));
    if (!hits.length) { box.innerHTML = `<p class="sr-note">${esc(t('searchNone'))}</p>`; return; }
    const shown = hits.slice(0, MAX_RESULTS);
    box.innerHTML = `<p class="sr-note">${esc(t('searchCount', hits.length, shown.length))}</p><ul>` + shown.map(e => {
      const reg = ix.regions[e[1]];
      return `<li><button type="button" class="sr" data-y="${e[0]}" data-reg="${reg}" data-title="${esc(e[2])}">` +
        `<span class="sr-meta">${esc(fmtYear(e[0]))} · ${esc(rName(reg))}</span><span class="sr-title">${esc(e[2])}</span></button></li>`;
    }).join('') + '</ul>';
  }
  // Jump to the page holding an event, make its region visible, then open its popup.
  async function jumpTo(year, region, title) {
    const r = rowByKey.get(bandOf(year).from);
    if (!r) return;
    if (!visibleRows().includes(r)) { state.start = rows[0].from; state.end = rows[rows.length - 1].to; fillRangeSelects(); }
    if (!visCols().includes(region)) {
      const o = state.order, a = nCols - 1, b = o.indexOf(region);
      [o[a], o[b]] = [o[b], o[a]];
      renderRegionBar();
    }
    save();
    state.page = Math.floor(visibleRows().indexOf(r) / PAGE_SIZE) + 1;
    renderTable();
    try { await loadChunk(chunkOf(year)); } catch (err) { console.error(err); return; }
    renderTable();
    const evs = r.cells[region] || [];
    const i = Math.max(0, evs.findIndex(ev => ev.year === year && (ev.name[state.lang] || ev.name.zh || ev.name.en) === title));
    const btn = document.querySelector(`#body .ev[data-k="${r.key}"][data-r="${region}"][data-i="${i}"]`);
    if (btn) { btn.scrollIntoView({ block: 'center' }); btn.classList.add('hit'); setTimeout(() => btn.classList.remove('hit'), 2500); }
    if (evs[i]) showEvent(evs[i]);
  }

  // ---------- events ----------
  function bind() {
    $('langBtn').addEventListener('click', () => { state.lang = state.lang === 'zh' ? 'en' : 'zh'; save(); renderAll(); if ($('searchBox').value) runSearch(); });
    let searchTimer;
    $('searchBox').addEventListener('focus', () => { loadSearch().catch(() => {}); if ($('searchBox').value) $('searchResults').hidden = false; });
    // Safari (esp. with a Chinese IME) does not always fire 'input' for the committed text,
    // so listen to every event that can change the box and search only when the value really changed.
    let lastQ = '';
    const onType = () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => { const v = $('searchBox').value; if (v !== lastQ) { lastQ = v; runSearch(); } }, 150);
    };
    ['input', 'keyup', 'compositionend', 'search', 'change', 'paste', 'cut'].forEach(ev => $('searchBox').addEventListener(ev, onType));
    $('searchBox').addEventListener('keydown', e => { if (e.key === 'Escape') { $('searchBox').value = ''; lastQ = ''; runSearch(); } });
    $('searchResults').addEventListener('click', e => {
      const b = e.target.closest('.sr');
      if (!b) return;
      $('searchResults').hidden = true;
      jumpTo(+b.dataset.y, b.dataset.reg, b.dataset.title);
      if (window.gtag) gtag('event', 'search_jump', { event_label: $('searchBox').value });
    });
    document.addEventListener('click', e => { if (!(e.target.closest && e.target.closest('.search'))) $('searchResults').hidden = true; });
    $('startSel').addEventListener('change', e => { state.start = +e.target.value; state.page = 1; save(); renderTable(); });
    $('endSel').addEventListener('change', e => { state.end = +e.target.value; state.page = 1; save(); renderTable(); });
    $('regionBar').addEventListener('click', e => {
      if (e.target.closest('#moreBtn')) showMore();
      const c = e.target.closest('[data-col]');
      if (c) showMore(); // tapping a selected region also opens the picker
    });
    $('moreBody').addEventListener('click', e => {
      const pick = e.target.closest('[data-pick]');
      if (pick) { showMore(pick.dataset.pick); return; }
      const rep = e.target.closest('[data-replace]');
      if (rep) {
        const o = state.order, a = +rep.dataset.replace, b = o.indexOf(rep.dataset.with);
        [o[a], o[b]] = [o[b], o[a]];
        save(); closeSheets(); renderRegionBar(); renderTable();
      }
    });
    $('pager').addEventListener('click', e => {
      const b = e.target.closest('button[data-p]');
      if (b && !b.disabled) { state.page = +b.dataset.p; renderTable(); scrollTop(); }
    });
    $('pager').addEventListener('change', e => { if (e.target.id === 'pageSel') { state.page = +e.target.value; renderTable(); scrollTop(); } });
    $('body').addEventListener('click', e => {
      const m = e.target.closest('.maplink');
      if (m) { showMap(+m.dataset.map); return; }
      const b = e.target.closest('.ev');
      if (!b) return;
      const r = rowByKey.get(+b.dataset.k);
      const ev = r && r.cells[b.dataset.r][+b.dataset.i];
      if (ev) showEvent(ev);
    });
    document.querySelectorAll('.sheet').forEach(s => s.addEventListener('click', e => {
      if (e.target === s || e.target.closest('[data-close]')) closeSheets();
    }));
    window.addEventListener('resize', () => {
      const n = colCount();
      if (n !== nCols) { nCols = n; renderRegionBar(); if (rows.length) renderTable(); }
    });
    document.addEventListener('keydown', e => { if (e.key === 'Escape') closeSheets(); });
  }
  function scrollTop() { document.querySelector('.table-wrap').scrollIntoView({ block: 'start', behavior: 'smooth' }); }

  async function init() {
    renderStatic();
    renderRegionBar();
    $('empty').hidden = false; $('empty').textContent = t('loading');
    bind();
    try {
      const res = await fetch('data/index.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error(res.status);
      buildSkeleton(await res.json());
      renderAll();
    } catch (err) {
      console.error(err);
      $('empty').hidden = false; $('empty').textContent = t('loadErr');
    }
  }
  init();
})();
