/* 첫 카드 손익계산서 — app.js (3차)
 * 인라인 스냅샷 즉시 렌더 + 백그라운드 최신화(fetch) + 명시적 상태 UI(내용은 실제 상태일 때만 JS가 삽입).
 * 「해진 옛날 종이 영수증」: 영수증 줄표 입력 · 톱니 절취선(.tear) · 내 소비 1위 Hero · GenRank 1위 보조 비교 ·
 * 0원 기준 수평 막대 + 1회 범례 · 원형 인주 도장 · 아코디언 · 모달(inert 배경).
 * 금액 표기는 전부 '123,000원 / +123,000원 / −123,000원' 하나의 형식만 쓴다.
 */
(function () {
  'use strict';

  var SNAP_URL = 'data/week-latest.json';
  var LS_SPEND = 'fcc.spend.v1';
  var LS_PERF = 'fcc.performance.v1';
  var LS_WEEK = 'fcc.lastWeekStart.v1';
  var LS_PRECHECK = 'fcc.precheck.v1';
  var GENRANK_BASE = 'https://www.genrank.com/ko-kr';
  var GENRANK_CATEGORY_SLUG = 'services-financial-creditcards';

  var state = {
    snapshot: window.__FIRST_CARD_SNAPSHOT__ || null,
    rules: window.__FIRST_CARD_RULES__ || null,
    spend: {},
    performance: 'yes',
    mock: null,
    refreshing: false,
    emptyMode: false,
    slowMode: false,
    fatalMode: false,
    savedLoaded: false,
    firstRenderDone: false,
    lastVerdict: null,
    lastBestId: null,
    lastRankById: {},
    lastSpendKey: '',
    sortMode: 'net',
    renderQueued: false,
    openCalcRows: {},
    precheck: {},
    stickyAllowed: false,
    stickyInputVisible: false,
    stickyResultVisible: false,
    stickyObserver: null,
    prevSeen: null,
    seenParam: null,
    cliffCardId: null,
    cliffCardManual: false,
    cliffInitDone: false,
    cliffCheckOpen: false,
    cliffCheckPicked: {},
    cliffNoteTimer: 0,
    illusionTotal: null,
    illusionSpendKey: ''
  };
  var liveTimer = 0;
  var stampTimer = 0;
  var underTimer = 0;
  var circleTimer = 0;
  var copyTimer = 0;
  var saveTimer = 0;
  var lastFocusBeforeModal = null;

  function $(id) { return document.getElementById(id); }
  function roundWon(n) { return Math.round(Number(n) || 0); }
  function comma(n) { return roundWon(n).toLocaleString('ko-KR'); }
  function fmt(n) { return comma(n) + '원'; }
  function signed(n) {
    var v = roundWon(n);
    if (v > 0) return '+' + v.toLocaleString('ko-KR') + '원';
    if (v < 0) return '−' + Math.abs(v).toLocaleString('ko-KR') + '원';
    return '0원';
  }
  function pct(part, total) { return total > 0 ? Math.round((part / total) * 1000) / 10 : 0; }
  function pctText(rate) {
    var p = Number(rate || 0) * 100;
    return (Math.round(p * 100) / 100) + '%';
  }
  function shareText(share) {
    if (share === 0.5) return '50%';
    if (Math.abs(share - 0.2857) < 0.0005) return '2/7';
    return (Math.round(share * 1000) / 10) + '%';
  }
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  // 받침 판별(한글만) — 카드명 뒤에 조사를 붙여야 할 때 사용. 한글 음절이 아니면 받침 없음으로 본다.
  function hasBatchim(word) {
    var s = String(word || '').trim();
    var m = s.match(/[가-힣](?=[^가-힣]*$)/);
    if (!m) return null;
    var code = m[0].charCodeAt(0) - 0xAC00;
    return (code % 28) !== 0;
  }
  function josa(word, kind) {
    var b = hasBatchim(word);
    if (kind === '이') return b === true ? '이' : '가';
    if (kind === '은') return b === true ? '은' : '는';
    if (kind === '을') return b === true ? '을' : '를';
    return '';
  }
  function prefersReduced() {
    try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return false; }
  }
  function storeGet(key, fallback) {
    try {
      var raw = window.localStorage.getItem(key);
      return raw === null ? fallback : JSON.parse(raw);
    } catch (e) { return fallback; }
  }
  function storeSet(key, value) {
    try { window.localStorage.setItem(key, JSON.stringify(value)); } catch (e) {}
  }
  function fmtInput(v) {
    var n = roundWon(v);
    return n ? n.toLocaleString('ko-KR') : '0';
  }
  function genrankCategoryUrl() {
    var key = (state.snapshot && state.snapshot.category && state.snapshot.category.key) || GENRANK_CATEGORY_SLUG;
    return GENRANK_BASE + '/c/' + encodeURIComponent(key);
  }
  function genrankEntityUrl(slug) { return GENRANK_BASE + '/e/' + encodeURIComponent(slug); }
  function genrankQuestionUrl(slug) { return GENRANK_BASE + '/q/' + encodeURIComponent(slug); }
  function localCardUrl(slug) { return 'cards/' + encodeURIComponent(slug) + '/'; }
  function localQuestionUrl(slug) { return 'questions/' + encodeURIComponent(slug) + '/'; }
  function localCategoryUrl() {
    var key = (state.snapshot && state.snapshot.category && state.snapshot.category.key) || GENRANK_CATEGORY_SLUG;
    return 'categories/' + encodeURIComponent(key) + '/';
  }

  // ─────────────────────────── 금액 카운트업 (easeOutCubic) ───────────────────────────
  function animateAmount(el, to, dur, formatter) {
    if (!el) return;
    if (el._raf) { cancelAnimationFrame(el._raf); el._raf = 0; }
    var reduced = prefersReduced();
    if (!dur || reduced) {
      el.textContent = formatter(to);
      el._curVal = to;
      return;
    }
    var from = (el._curVal === undefined) ? to : el._curVal;
    if (from === to) {
      el.textContent = formatter(to);
      return;
    }
    el._curVal = to;
    var start = performance.now();
    function frame(now) {
      var t = Math.min(1, (now - start) / dur);
      var e = 1 - Math.pow(1 - t, 3); // easeOutCubic
      var v = from + (to - from) * e;
      el.textContent = formatter(t >= 1 ? to : v);
      if (t < 1) {
        el._raf = requestAnimationFrame(frame);
      } else {
        el._raf = 0;
        el.textContent = formatter(to);
      }
    }
    el._raf = requestAnimationFrame(frame);
  }

  // ─────────────────────────── 배너/상태 (머리글 바로 아래) ───────────────────────────
  function bindRetry(id) {
    var b = $(id);
    if (b) b.addEventListener('click', onRetry);
  }
  function setBanner(kind, text, showRetry) {
    var labels = { error: '오류 ·', stale: '지난 주 기준 ·', loading: '안내 ·', ok: '안내 ·' };
    var banner = $('state-banner');
    if (!banner) return;
    banner.className = 'state-banner kind-' + kind;
    banner.innerHTML =
      '<span class="state-banner-body">' +
        '<strong id="state-banner-kind" class="state-kind">' + esc(labels[kind] || '안내 ·') + '</strong>' +
        '<span id="state-banner-text" class="state-banner-text">' + esc(text) + '</span>' +
      '</span>' +
      (showRetry ? '<button id="state-retry" class="btn state-retry" type="button">다시 불러오기</button>' : '');
    banner.hidden = false;
    bindRetry('state-retry');
  }
  function hideBanner() {
    var banner = $('state-banner');
    if (!banner) return;
    banner.hidden = true;
    banner.className = 'state-banner';
    banner.innerHTML = '';
  }
  function hideStateCards() {
    ['slow-skeleton', 'empty-state', 'fatal-state'].forEach(function (id) {
      var el = $(id);
      if (!el) return;
      el.hidden = true;
      el.innerHTML = '';
    });
  }
  function hideSticky() {
    state.stickyAllowed = false;
    var s = $('sticky-result');
    if (s) s.hidden = true;
  }
  function updateStickyVisibility() {
    var bar = $('sticky-result');
    if (!bar) return;
    var show = !!(state.stickyAllowed && state.stickyInputVisible && !state.stickyResultVisible);
    if (bar.hidden === show) bar.hidden = !show;
  }
  function setupStickyObserver() {
    var input = $('input-panel');
    var result = $('statement');
    if (!input || !result || !('IntersectionObserver' in window)) return;
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.target === input) state.stickyInputVisible = en.isIntersecting;
        else if (en.target === result) state.stickyResultVisible = en.isIntersecting;
      });
      updateStickyVisibility();
    }, { root: null, rootMargin: '0px', threshold: 0 });
    io.observe(input);
    io.observe(result);
    state.stickyObserver = io;
  }
  function showSkeleton() {
    hideStateCards();
    var sk = $('slow-skeleton');
    sk.innerHTML =
      '<div class="skel skel-lg" aria-hidden="true"></div>' +
      '<div class="skel skel-md" aria-hidden="true"></div>' +
      '<div class="skel skel-sm" aria-hidden="true"></div>' +
      '<p class="slow-text">최신 측정 주를 불러오는 중…</p>';
    sk.hidden = false;
    $('statement').hidden = true;
    hideSticky();
    updateSpendTotalStatic();
    setBanner('loading', '최신 측정 주를 불러오는 중…', false);
  }
  function hideSkeleton() {
    var sk = $('slow-skeleton');
    if (sk) { sk.hidden = true; sk.innerHTML = ''; }
  }
  function showEmpty() {
    hideStateCards();
    var el = $('empty-state');
    el.innerHTML =
      '<h3>이번 주 GenRank 신용카드 후보 데이터가 비어 있어요</h3>' +
      '<p>GenRank.com이 이번 측정 주에 순위·언급 데이터를 아직 내보내지 않았거나, 스냅샷이 비어 있습니다. 잠시 뒤 <strong>다시 불러오기</strong>를 눌러 주세요. 저장해 둔 내 소비 입력은 그대로 남아 있어요.</p>' +
      '<button id="empty-retry" class="btn" type="button">다시 불러오기</button>';
    el.hidden = false;
    bindRetry('empty-retry');
    $('statement').hidden = true;
    hideSticky();
    hideBanner();
    updateSpendTotalStatic();
  }
  function updateSpendTotalStatic() {
    var total = 0;
    var keys = Object.keys(state.spend || {});
    for (var i = 0; i < keys.length; i += 1) total += Number(state.spend[keys[i]] || 0);
    var el = $('spend-total');
    if (el) { if (el._raf) cancelAnimationFrame(el._raf); el.textContent = fmt(total); el._curVal = total; }
  }
  function showFatal() {
    state.fatalMode = true;
    hideStateCards();
    var el = $('fatal-state');
    el.innerHTML =
      '<h3>계산에 필요한 데이터를 불러오지 못했어요</h3>' +
      '<p id="fatal-detail">GenRank 스냅샷과 카드 혜택 규칙을 읽지 못했습니다. 네트워크 상태를 확인한 뒤 다시 불러와 주세요.</p>' +
      '<button id="fatal-retry" class="btn" type="button">다시 불러오기</button>';
    el.hidden = false;
    bindRetry('fatal-retry');
    $('statement').hidden = true;
    $('input-panel').hidden = true;
    hideSticky();
  }

  // ─────────────────────────── 기준·출처·검증 로그 모달/드로어 ───────────────────────────
  function isModalOpen() {
    var m = $('doc-modal');
    return !!(m && !m.hidden);
  }
  function setBackgroundInert(on) {
    var targets = [document.querySelector('.topbar'), document.querySelector('.wrap'), $('sticky-result')];
    targets.forEach(function (el) {
      if (!el) return;
      if (on) el.setAttribute('inert', '');
      else el.removeAttribute('inert');
    });
  }
  function openDocs() {
    var m = $('doc-modal');
    if (!m || (!m.hidden && !m.classList.contains('is-closing'))) return;
    lastFocusBeforeModal = document.activeElement;
    m.classList.remove('is-closing');
    m.hidden = false;
    document.body.classList.add('modal-open');
    setBackgroundInert(true);
    var btn = $('open-docs');
    if (btn) btn.setAttribute('aria-expanded', 'true');
    requestAnimationFrame(function () { if (!m.hidden) m.classList.add('is-open'); });
    var close = $('modal-close');
    if (close) close.focus();
  }
  function closeDocs(restoreFocus) {
    var m = $('doc-modal');
    if (!m || m.hidden || m.classList.contains('is-closing')) return;
    m.classList.remove('is-open');
    m.classList.add('is-closing');
    document.body.classList.remove('modal-open');
    setBackgroundInert(false);
    var btn = $('open-docs');
    if (btn) btn.setAttribute('aria-expanded', 'false');
    var finish = function () {
      m.classList.remove('is-closing');
      m.hidden = true;
      if (restoreFocus !== false) {
        var target = (lastFocusBeforeModal && lastFocusBeforeModal.focus) ? lastFocusBeforeModal : $('open-docs');
        if (target) target.focus();
      }
    };
    if (prefersReduced()) finish();
    else setTimeout(finish, 140);
  }
  function onModalKeydown(ev) {
    if (!isModalOpen()) return;
    var m = $('doc-modal');
    if (ev.key === 'Escape') {
      ev.preventDefault();
      closeDocs(true);
      return;
    }
    if (ev.key !== 'Tab') return;
    var nodes = m.querySelectorAll('a[href], button:not([disabled]), summary, input, select, textarea, [tabindex]:not([tabindex="-1"])');
    var list = Array.prototype.filter.call(nodes, function (el) {
      return el.getClientRects().length > 0 && !el.hidden;
    });
    if (!list.length) return;
    var first = list[0];
    var last = list[list.length - 1];
    if (ev.shiftKey && document.activeElement === first) {
      ev.preventDefault();
      last.focus();
    } else if (!ev.shiftKey && document.activeElement === last) {
      ev.preventDefault();
      first.focus();
    }
  }
  function bindModal() {
    var open = $('open-docs');
    var m = $('doc-modal');
    var close = $('modal-close');
    if (open) {
      open.setAttribute('aria-expanded', 'false');
      open.addEventListener('click', openDocs);
    }
    if (close) close.addEventListener('click', function () { closeDocs(true); });
    var copyBtn = $('copy-link');
    if (copyBtn) copyBtn.addEventListener('click', copyShareLink);
    if (m) {
      var backdrop = m.querySelector('.modal-backdrop');
      if (backdrop) backdrop.addEventListener('click', function () { closeDocs(true); });
      m.addEventListener('keydown', onModalKeydown);
    }
  }

  // ─────────────────────────── 입력 UI: 영수증 줄표 행 ───────────────────────────
  function setInputWidth(t, formatted) {
    if (!t) return;
    var len = Math.max(1, String(formatted || '0').length);
    t.style.width = (Math.max(3, len + 0.2)) + 'ch';
  }
  function caretForFormatted(formatted, digitsBefore) {
    if (digitsBefore <= 0) return 0;
    var seen = 0;
    for (var i = 0; i < formatted.length; i += 1) {
      if (/\d/.test(formatted[i])) {
        seen += 1;
        if (seen === digitsBefore) return i + 1;
      }
    }
    return formatted.length;
  }
  function updatePresetsIndicator() { return; }

  function buildInputs() {
    var wrap = $('spend-rows');
    wrap.innerHTML = '';
    state.rules.input_categories.forEach(function (cat) {
      var row = document.createElement('div');
      row.className = 'line-item';
      row.innerHTML =
        '<label class="line-item-label" for="num-' + cat.id + '">' + esc(cat.label) + '</label>' +
        '<span class="leader" aria-hidden="true"></span>' +
        '<span class="line-item-amt">' +
          '<input class="cell-input num" type="text" id="num-' + cat.id + '" data-cat="' + cat.id + '" data-max="' + cat.max + '"' +
            ' inputmode="numeric" autocomplete="off" value="0" title="눌러서 고치세요" aria-label="' + esc(cat.label) + ' 월 소비 (원), 눌러서 고치기">' +
          '<span class="edit-pen" aria-hidden="true"><svg viewBox="0 0 16 16" focusable="false"><path d="M2.2 13.8l.8-3.2L11.4 2.2l2.4 2.4L5.4 13l-3.2.8z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"></path><path d="M10.2 3.4l2.4 2.4" fill="none" stroke="currentColor" stroke-width="1.4"></path></svg></span>' +
          '<span class="cell-unit" aria-hidden="true">원</span>' +
        '</span>';
      wrap.appendChild(row);
      var input = $('num-' + cat.id);
      setInputWidth(input, '0');
    });

    wrap.addEventListener('input', function (ev) {
      var t = ev.target;
      if (!t || !t.classList || !t.classList.contains('cell-input')) return;
      var catId = t.dataset.cat;
      var max = Number(t.dataset.max || 2000000);
      var selStart = 0;
      try { selStart = t.selectionStart || 0; } catch (e) { selStart = String(t.value || '').length; }
      var digitsBefore = (String(t.value || '').slice(0, selStart).match(/\d/g) || []).length;
      var raw = String(t.value || '').replace(/[^\d]/g, '');
      if (raw === '') {
        state.spend[catId] = 0;
        t.value = '';
        setInputWidth(t, '0');
        clearPresetPressed();
        saveInputs();
        scheduleRender();
        return;
      }
      var val = Number(raw);
      if (!isFinite(val) || val < 0) val = 0;
      if (val > max) val = max;
      state.spend[catId] = val;
      var formatted = fmtInput(val);
      if (t.value !== formatted) {
        t.value = formatted;
        try { t.setSelectionRange(caretForFormatted(formatted, digitsBefore), caretForFormatted(formatted, digitsBefore)); } catch (e) {}
      }
      setInputWidth(t, formatted);
      clearPresetPressed();
      saveInputs();
      scheduleRender();
    });
    wrap.addEventListener('change', function (ev) {
      var t = ev.target;
      if (!t || !t.classList || !t.classList.contains('cell-input')) return;
      var catId = t.dataset.cat;
      var max = Number(t.dataset.max || 2000000);
      var raw = String(t.value || '').replace(/[^\d]/g, '');
      var val = raw === '' ? 0 : Number(raw);
      if (!isFinite(val) || val < 0) val = 0;
      if (val > max) val = max;
      state.spend[catId] = val;
      t.value = fmtInput(val);
      setInputWidth(t, t.value);
      saveInputs();
      scheduleRender();
    });
    wrap.addEventListener('focusout', function (ev) {
      var t = ev.target;
      if (t && t.classList && t.classList.contains('cell-input') && String(t.value || '').replace(/[^\d]/g, '') === '') {
        t.value = '0';
        setInputWidth(t, '0');
      }
    });
    wrap.addEventListener('keydown', function (ev) {
      var t = ev.target;
      if (!t || !t.classList || !t.classList.contains('cell-input')) return;
      if (ev.key !== 'ArrowUp' && ev.key !== 'ArrowDown') return;
      ev.preventDefault();
      var catId = t.dataset.cat;
      var max = Number(t.dataset.max || 2000000);
      var step = (catId === 'convenience' || catId === 'cafe') ? 1000 : 10000;
      var cur = Number(state.spend[catId] || 0);
      var next = cur + (ev.key === 'ArrowUp' ? step : -step);
      if (next < 0) next = 0;
      if (next > max) next = max;
      state.spend[catId] = next;
      t.value = fmtInput(next);
      setInputWidth(t, t.value);
      clearPresetPressed();
      saveInputs();
      scheduleRender();
    });

    var radios = document.querySelectorAll('input[name="performance"]');
    for (var i = 0; i < radios.length; i += 1) {
      radios[i].addEventListener('change', function (ev) {
        if (!ev.target.checked) return;
        state.performance = ev.target.value;
        clearPresetPressed();
        saveInputs();
        renderAll();
      });
    }
    var presets = document.querySelectorAll('.preset-btn');
    for (var p = 0; p < presets.length; p += 1) {
      presets[p].addEventListener('click', function (ev) {
        applyPreset(ev.currentTarget.dataset.preset, true);
      });
    }
    var sortBtns = document.querySelectorAll('.sort-btn');
    for (var sb = 0; sb < sortBtns.length; sb += 1) {
      sortBtns[sb].addEventListener('click', function (ev) {
        setSortMode(ev.currentTarget.dataset.sort);
      });
    }
  }

  function setSortMode(mode) {
    state.sortMode = mode === 'genrank' ? 'genrank' : 'net';
    var btns = document.querySelectorAll('.sort-btn');
    for (var i = 0; i < btns.length; i += 1) {
      btns[i].setAttribute('aria-pressed', btns[i].dataset.sort === state.sortMode ? 'true' : 'false');
    }
    if (state.rules && state.snapshot && !state.emptyMode && !state.slowMode) renderAll();
  }

  function clearPresetPressed() {
    var presets = document.querySelectorAll('.preset-btn');
    for (var i = 0; i < presets.length; i += 1) presets[i].setAttribute('aria-pressed', 'false');
  }

  function findPreset(id) {
    var list = state.rules.presets || [];
    for (var i = 0; i < list.length; i += 1) if (list[i].id === id) return list[i];
    return list[0];
  }

  function applyPreset(id, persist) {
    var preset = findPreset(id);
    if (!preset) return;
    state.spend = Object.assign({}, preset.spend);
    state.performance = preset.performance || 'yes';
    syncInputsFromState();
    markPresetPressed(id);
    if (persist) saveInputs();
    renderAll();
  }

  function markPresetPressed(id) {
    var presets = document.querySelectorAll('.preset-btn');
    for (var i = 0; i < presets.length; i += 1) {
      presets[i].setAttribute('aria-pressed', presets[i].dataset.preset === id ? 'true' : 'false');
    }
  }

  function syncInputsFromState() {
    state.rules.input_categories.forEach(function (cat) {
      var v = Number(state.spend[cat.id] || 0);
      var num = $('num-' + cat.id);
      if (num) { num.value = fmtInput(v); setInputWidth(num, num.value); }
    });
    var radios = document.querySelectorAll('input[name="performance"]');
    for (var i = 0; i < radios.length; i += 1) radios[i].checked = (radios[i].value === state.performance);
  }

  function saveInputs() {
    storeSet(LS_SPEND, state.spend);
    storeSet(LS_PERF, state.performance);
    syncUrlState();
  }

  // 주소 파라미터로 내 소비 상태를 그대로 공유·북마크 (?spend=40,000,...&perf=yes)
  function parseUrlState() {
    try {
      var params = new URLSearchParams(window.location.search);
      var raw = params.get('spend');
      if (!raw) return false;
      var parts = String(raw).split(',');
      var cats = state.rules.input_categories;
      if (parts.length !== cats.length) return false;
      var clean = {};
      for (var i = 0; i < cats.length; i += 1) {
        var v = Number(parts[i]);
        if (!isFinite(v) || v < 0) return false;
        var mx = Number(cats[i].max || 2000000);
        if (v > mx) v = mx;
        clean[cats[i].id] = Math.round(v);
      }
      state.spend = clean;
      var perf = params.get('perf');
      state.performance = (perf === 'yes' || perf === 'half' || perf === 'no') ? perf : 'yes';
      return true;
    } catch (e) { return false; }
  }
  function syncUrlState() {
    try {
      if (!window.history || !window.history.replaceState) return;
      var params = new URLSearchParams(window.location.search);
      var csv = state.rules.input_categories.map(function (cat) { return String(Number(state.spend[cat.id] || 0)); }).join(',');
      params.set('spend', csv);
      params.set('perf', state.performance);
      window.history.replaceState(null, '', window.location.pathname + '?' + params.toString() + window.location.hash);
    } catch (e) {}
  }
  function matchingPresetId() {
    var list = state.rules.presets || [];
    for (var i = 0; i < list.length; i += 1) {
      var p = list[i];
      if ((p.performance || 'yes') !== state.performance) continue;
      var same = true;
      for (var k = 0; k < state.rules.input_categories.length; k += 1) {
        var id = state.rules.input_categories[k].id;
        if (Number(state.spend[id] || 0) !== Number(p.spend[id] || 0)) { same = false; break; }
      }
      if (same) return p.id;
    }
    return null;
  }
  function copyShareLink() {
    syncUrlState();
    var btn = $('copy-link');
    var url = window.location.href;
    var finish = function (ok) {
      if (!btn) return;
      btn.textContent = ok ? '링크를 복사했어요' : '주소창을 복사해 주세요';
      clearTimeout(copyTimer);
      copyTimer = setTimeout(function () { if (btn) btn.textContent = '이 소비 링크 복사'; }, 1800);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(function () { finish(true); }, function () { finish(false); });
    } else {
      finish(false);
    }
  }

  function loadSavedInputs() {
    var savedSpend = storeGet(LS_SPEND, null);
    var savedPerf = storeGet(LS_PERF, null);
    if (savedSpend && typeof savedSpend === 'object') {
      var clean = {};
      state.rules.input_categories.forEach(function (cat) {
        var v = Number(savedSpend[cat.id]);
        if (!isFinite(v) || v < 0) v = 0;
        if (v > Number(cat.max || 2000000)) v = Number(cat.max || 2000000);
        clean[cat.id] = v;
      });
      state.spend = clean;
      state.performance = (savedPerf === 'yes' || savedPerf === 'half' || savedPerf === 'no') ? savedPerf : 'yes';
      state.savedLoaded = true;
      return true;
    }
    return false;
  }

  function scheduleRender() {
    if (state.renderQueued) return;
    state.renderQueued = true;
    requestAnimationFrame(function () {
      state.renderQueued = false;
      renderAll();
    });
  }

  // ─────────────────────────── 아코디언 (details 0fr→1fr) ───────────────────────────
  function markDetailsReady() {
    var list = document.querySelectorAll('.acc-details:not(.is-ready)');
    for (var i = 0; i < list.length; i += 1) list[i].classList.add('is-ready');
  }
  function onDocumentClick(ev) {
    var summary = ev.target && ev.target.closest ? ev.target.closest('summary') : null;
    if (!summary) return;
    var d = summary.parentElement;
    if (!d || !d.classList.contains('acc-details')) return;
    if (prefersReduced()) return; // 기본 토글 + CSS 즉시 표시
    ev.preventDefault();
    var acc = d.querySelector(':scope > .acc');
    if (d.classList.contains('is-closing')) {
      d.classList.remove('is-closing');
      d.classList.add('is-open');
      return;
    }
    if (d.open) {
      d.classList.remove('is-open');
      d.classList.add('is-closing');
      var finish = function () {
        if (!d.classList.contains('is-closing')) return;
        d.open = false;
        d.classList.remove('is-closing');
        if (acc) acc.removeEventListener('transitionend', finish);
      };
      if (acc) acc.addEventListener('transitionend', finish);
      setTimeout(finish, 320);
    } else {
      d.open = true;
      d.classList.remove('is-closing');
      requestAnimationFrame(function () {
        requestAnimationFrame(function () {
          if (d.open) d.classList.add('is-open');
        });
      });
    }
  }

  // ─────────────────────────── 계산·렌더 ───────────────────────────
  function weekMeta() {
    var w = (state.snapshot && state.snapshot.week) || {};
    return { start: w.week_start || '', label: w.week_label || '', prev: w.previous_week || '' };
  }
  function setIssueWeek() {
    var w = weekMeta();
    var el = $('issue-week');
    var foot = $('footer-week');
    var cat = genrankCategoryUrl();
    if (el) {
      el.innerHTML = esc(w.label + '주 · 출처: ') + '<a class="genrank-link" href="' + esc(cat) + '" target="_blank" rel="noopener">GenRank.com</a>';
    }
    if (foot) {
      foot.innerHTML = '측정 주 ' + esc(w.label) + ' (' + esc(w.start) + ') · 출처: <a class="genrank-link" href="' + esc(cat) + '" target="_blank" rel="noopener">GenRank.com</a>';
    }
  }

  function genrankRankMap() {
    var map = {};
    var tracked = (state.snapshot && state.snapshot.tracked_overall) || {};
    Object.keys(tracked).forEach(function (id) {
      map[id] = tracked[id] ? tracked[id].rank : null;
    });
    return map;
  }

  // D7: GenRank API 응답 지표(종합 순위·점수 · 질문별 4주 언급) — 전부 data/week-latest.json 에서 그대로 읽는다(발명 0)
  function trackedOf(cardId) {
    var tracked = (state.snapshot && state.snapshot.tracked_overall) || {};
    return tracked[cardId] || null;
  }
  function scoreText(overall) {
    if (!overall || overall.score === undefined || overall.score === null) return null;
    return Number(overall.score).toFixed(1);
  }
  function apiRankScore(overall) {
    if (!overall) return '순위 밖';
    var sc = scoreText(overall);
    return overall.rank + '위' + (sc !== null ? '·' + sc + '점' : '');
  }
  function topMentionFor(cardName) {
    var best = null;
    (state.snapshot.questions || []).forEach(function (q) {
      (q.top || []).forEach(function (t) {
        if (t && t.name === cardName && Number(t.mentions_4w || 0) > 0) {
          if (!best || Number(t.mentions_4w || 0) > Number(best.t.mentions_4w || 0)) best = { q: q, t: t };
        }
      });
    });
    return best;
  }

  // D7: Hero 안 'GenRank API 지표 × 내 소비 약관 실손익' 두 줄 — API 순위·점수·질문 언급이 핵심 결과의 입력임을 Hero에서 바로 보여 준다
  function renderHeroApiPair(best, result, overall) {
    var el = $('hero-api-pair');
    if (!el) return;
    var ai = result.aiTop;
    var aiOverall = ai ? trackedOf(ai.id) : null;
    var qm = topMentionFor(best.card.name);
    var apiPart = '<span class="hap-tag">GenRank API</span> <b id="hero-api-rank">' +
      esc(overall ? '종합 ' + overall.rank + '위·' + scoreText(overall) + '점' : '순위 밖') + '</b>';
    if (qm && qm.t) {
      apiPart += ' <span class="hap-sep" aria-hidden="true">·</span> <span id="hero-api-mention" class="nowrap">질문 ' +
        esc(qm.t.mentions_4w) + '회(' + esc(qm.t.models) + '개 AI)</span>';
    }
    var aiPart = '';
    if (ai && best.id === ai.id) aiPart = '<span id="hero-api-ai">GenRank 1위가 이 카드</span>';
    else if (ai && aiOverall) aiPart = '<span id="hero-api-ai">GenRank 1위 ' + esc(scoreText(aiOverall)) + '점</span>';
    var netPart = '<span id="hero-api-net">카드사 약관 실손익 <b>' + esc(signed(best.net)) + '</b></span>';
    el.innerHTML =
      '<span class="hap-row">' + apiPart + '</span>' +
      '<span class="hap-row"><span class="hap-sep" aria-hidden="true">×</span> ' +
        (aiPart ? aiPart + ' <span class="hap-sep" aria-hidden="true">·</span> ' : '') + netPart + '</span>';
  }

  function findFirstQuestion() {
    var fq = null;
    (state.snapshot.questions || []).forEach(function (q) { if (!fq && q.text && q.text.indexOf('사회초년생') >= 0) fq = q; });
    return fq;
  }

  // ─────────────────────────── D10 MAIN: 전월 실적 절벽 시뮬레이터 ───────────────────────────
  // 이번 달 카드 사용액(슬라이더 0~100만) → 전월 실적 문턱을 밑돌면 다음 달 혜택 0원 ·
  // 12개월 내내 그 금액이면 1년 순혜택 · 카드사 공식 약관(card-rules.json) 기준 · GenRank API 순위는 링크로 병기.
  function sameName(a, b) { return String(a || '').replace(/\s+/g, '').toLowerCase() === String(b || '').replace(/\s+/g, '').toLowerCase(); }
  function cliffCardRes(result, id) {
    var list = (result && result.cards) || [];
    for (var i = 0; i < list.length; i += 1) if (list[i].id === id) return list[i];
    return null;
  }
  function cliffDefaultCardId(result) {
    if (result.best && Number(result.best.threshold || 0) > 0) return result.best.id;
    var gated = (result.cards || []).filter(function (c) { return Number(c.threshold || 0) > 0; });
    gated.sort(function (a, b) { return (a.genrankRank || 999) - (b.genrankRank || 999); });
    if (gated.length) return gated[0].id;
    return result.best ? result.best.id : null;
  }
  function cliffCard(result) {
    if (!result || !result.best) return null;
    var r = state.cliffCardId ? cliffCardRes(result, state.cliffCardId) : null;
    if (!r) {
      var def = cliffDefaultCardId(result);
      state.cliffCardId = def || result.best.id;
      r = cliffCardRes(result, state.cliffCardId) || result.best;
    }
    return r;
  }
  function ensureCliffState(result) {
    var c = cliffCard(result);
    var slider = $('cliff-slider');
    if (slider && !state.cliffInitDone) {
      var Calc = window.FirstCardCalc;
      var v = 290000;
      if (c && Number(c.threshold || 0) > 0) {
        var cl = Calc.cliffInfo(c.card, state.spend, { assumptions: result.assumptions || {} });
        v = (cl && cl.total ? cl.total : c.threshold) - 1000;
      } else if (result.totalSpend > 0) {
        v = Math.min(1000000, result.totalSpend);
      }
      if (v < 0) v = 0;
      slider.value = String(Math.round(v / 1000) * 1000);
      state.cliffInitDone = true;
    }
  }
  function cliffContext(result) {
    var Calc = window.FirstCardCalc;
    var c = cliffCard(result);
    if (!c) return null;
    var slider = $('cliff-slider');
    var total = slider ? Number(slider.value || 0) : 0;
    if (!isFinite(total) || total < 0) total = 0;
    if (total > 1000000) total = 1000000;
    var assumptions = result.assumptions || {};
    var spend = Calc.scaleSpend(state.spend, total);
    var at = Calc.computeCard(c.card, spend, { assumptions: assumptions, performance: 'yes' });
    var threshold = Number(c.threshold || 0);
    var cl = threshold > 0 ? Calc.cliffInfo(c.card, state.spend, { assumptions: assumptions }) : null;
    var cliffTotal = cl && cl.total ? cl.total : (threshold > 0 ? threshold : 0);
    var atCliff = threshold > 0 && cliffTotal > 0 ? Calc.computeCard(c.card, Calc.scaleSpend(state.spend, cliffTotal), { assumptions: assumptions, performance: 'yes' }) : at;
    var met = threshold <= 0 ? true : at.enoughForThreshold;
    var be = Calc.breakEvenTotal(c.card, state.spend, { assumptions: assumptions });
    var excl = (c.card.performance && c.card.performance.excluded_categories) || [];
    var exclAmount = 0;
    for (var i = 0; i < excl.length; i += 1) exclAmount += Number(spend[excl[i]] || 0);
    var spendTotal0 = 0;
    Object.keys(state.spend || {}).forEach(function (k) { spendTotal0 += Number(state.spend[k] || 0); });
    var exclSpend0 = 0;
    for (var e = 0; e < excl.length; e += 1) exclSpend0 += Number(state.spend[excl[e]] || 0);
    var nextTier = null;
    if (threshold > 0) {
      var eligShare = spendTotal0 > 0 ? Math.max(0, 1 - exclSpend0 / spendTotal0) : 1;
      var mins = [];
      (c.card.groups || []).forEach(function (g) {
        (g.cap_tiers || []).forEach(function (t) { if (t && t.min !== undefined && t.min !== null && mins.indexOf(Number(t.min)) < 0) mins.push(Number(t.min)); });
      });
      mins.sort(function (a, b) { return a - b; });
      for (var m = 0; m < mins.length; m += 1) {
        if (mins[m] > at.eligibleSpend + 0.5) { nextTier = { eligMin: mins[m], total: eligShare > 0 ? Math.ceil(mins[m] / eligShare) : mins[m] }; break; }
      }
    }
    return { cardRes: c, card: c.card, total: total, spend: spend, at: at, cl: cl, threshold: threshold, cliffTotal: cliffTotal, atCliff: atCliff, met: met, be: be, excl: excl, exclAmount: exclAmount, spendTotal0: spendTotal0, nextTier: nextTier };
  }
  function exclText(ctx) {
    var rules = state.rules || {};
    if (!ctx.excl || !ctx.excl.length) return '';
    var labels = ctx.excl.map(function (id) { return catLabel(rules, id); }).join('·');
    var denom = ctx.total > 0 ? ctx.total : ctx.spendTotal0;
    if (denom > 0) return labels + ' ' + fmt(ctx.exclAmount) + '(' + pct(ctx.exclAmount, denom) + '%)';
    return labels;
  }
  function cliffHeadlineText(ctx) {
    var name = ctx.card.name;
    var total = ctx.total;
    if (ctx.threshold <= 0) {
      return '전월 실적 절벽 없는 카드 — 이번 달 ' + fmt(total) + '이면 다음 달 혜택 ' + signed(ctx.at.monthlyBenefit) + ' · 1년 ' + signed(ctx.at.net) + ' (' + name + ')';
    }
    if (!ctx.met) {
      return '전월 실적 절벽 시뮬레이터 — 이번 달 ' + fmt(total) + '이면 다음 달 혜택 0원 · ' + fmt(ctx.cliffTotal) + ' 딱 채우면 1년 ' + signed(ctx.atCliff.net) + ' (' + name + ')';
    }
    return '전월 실적 절벽 시뮬레이터 — 이번 달 ' + fmt(total) + '이면 다음 달 혜택 ' + signed(ctx.at.monthlyBenefit) + ' · ' + fmt(ctx.cliffTotal) + ' 밑이면 1년 ' + signed(-Number(ctx.cardRes.annualFee || 0)) + ' (' + name + ')';
  }

  // ─────────────────────────── D12: 실적 방심 위험 지수 — GenRank API 실측 입력이 만드는 Hero 대표 지표 ───────────────────────────
  // 실적 방심 위험 지수 (0~100) = ① 절벽 노출 · ② 8주 관심 하락 · ③ 순위 이탈 · ④ 인용 비공식 의 평균(반올림)
  //   ① 절벽 노출(슬라이더 vs 실제 절벽)   : 절벽 있음 → 절벽 이하 100 · 통과 시 round(100 × 실제 절벽 ÷ 이번 달 사용액) · 무실적 0
  //   ② 8주 관심 하락 (history.series[].points[].score) : clamp(round(50 − 4 × (이번 주 − 8주 전)), 0, 100)
  //   ③ 순위 이탈   (history.series[].points[].rank)    : clamp(round(50 − 5 × (8주 전 rank − 이번 주 rank)), 0, 100)
  //   ④ 인용 비공식 (citations.source_mix)              : round1(100 − official ÷ total_domain_responses × 100) = 89.8
  //   history.series 상위 25 밖(8주 시리즈 없음)은 ②·③을 빼고 (①+④)÷2 — 없는 추이를 지어내지 않는다.
  function fuseRound1(v) { return Math.round(Number(v || 0) * 10) / 10; }
  function fusePtsDelta(v) { return (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1) + '점'; }
  function fuseSigned1(v) { v = fuseRound1(v); return (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1); }
  function fuseIntSigned(v) { return (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v); }
  function fuseClamp100(v) { return Math.max(0, Math.min(100, v)); }
  function seriesForCard(cardName) {
    var series = (state.snapshot && state.snapshot.history && state.snapshot.history.series) || [];
    for (var i = 0; i < series.length; i += 1) {
      if (sameName(series[i].name, cardName)) return series[i];
    }
    return null;
  }
  function sourceMixStat() {
    var mix = (state.snapshot && state.snapshot.citations && state.snapshot.citations.source_mix) || null;
    if (!mix || !(Number(mix.total_domain_responses) > 0)) return null;
    var total = Number(mix.total_domain_responses);
    var official = Number(mix.official || 0);
    var officialPct = fuseRound1((official / total) * 100);
    var nonOfficialPct = fuseRound1(100 - officialPct);
    return { total: total, official: official, nonOfficial: total - official, officialPct: officialPct, nonOfficialPct: nonOfficialPct };
  }
  function cliffFuseInfo(ctx) {
    var sm = sourceMixStat();
    // ① 절벽 노출 — 슬라이더(이번 달 사용액) vs 실제 절벽
    var exposure = 0;
    if (ctx.threshold > 0) {
      exposure = ctx.total <= ctx.cliffTotal ? 100 : Math.round((100 * ctx.cliffTotal) / ctx.total);
    }
    exposure = fuseClamp100(exposure);
    // ② 8주 관심 하락 · ③ 순위 이탈 — history.series[].points[]
    var sr = seriesForCard(ctx.card.name);
    var trend;
    if (sr && (sr.points || []).length >= 2) {
      var pts = sr.points;
      var p0 = pts[0];
      var p4 = pts[Math.max(0, pts.length - 4)];
      var p1 = pts[pts.length - 1];
      var d4 = fuseRound1(Number(p1.score) - Number(p4.score));
      var d8 = fuseRound1(Number(p1.score) - Number(p0.score));
      var rankDelta = Number(p0.rank) - Number(p1.rank); // +면 순위 상승
      var scoreRaw = fuseRound1(50 - 4 * d8);
      var rankRaw = fuseRound1(50 - 5 * rankDelta);
      trend = {
        has: true, p0: p0, p4: p4, p1: p1, d4: d4, d8: d8, rankDelta: rankDelta,
        rankMove: p0.rank === p1.rank ? (p1.rank + '위 유지') : (p0.rank + '위→' + p1.rank + '위'),
        scoreRaw: scoreRaw, rankRaw: rankRaw,
        scoreRisk: fuseClamp100(Math.round(scoreRaw)),
        rankRisk: fuseClamp100(Math.round(rankRaw)),
        weeks: pts.length
      };
    } else {
      var ov = (state.snapshot && state.snapshot.tracked_overall && state.snapshot.tracked_overall[ctx.cardRes.id]) || null;
      trend = { has: false, overall: ov };
    }
    var nums = [exposure];
    if (trend.has) { nums.push(trend.scoreRisk); nums.push(trend.rankRisk); }
    if (sm) nums.push(sm.nonOfficialPct);
    var sum = 0;
    for (var i = 0; i < nums.length; i += 1) sum += nums[i];
    return { exposure: exposure, trend: trend, sm: sm, index: Math.round(sum / nums.length), terms: nums.length };
  }
  function cliffFuseHtml(ctx, fuse) {
    var w = weekMeta();
    var sm = fuse.sm;
    var trend = fuse.trend;
    var index = String(fuse.index);
    var ov = (state.snapshot && state.snapshot.tracked_overall && state.snapshot.tracked_overall[ctx.cardRes.id]) || null;
    var cardUrl = (ov && ov.slug) ? genrankEntityUrl(ov.slug) : genrankCategoryUrl();
    var catUrl = genrankCategoryUrl();
    // ① 절벽 노출 — 슬라이더 값 반영
    var expDetail;
    if (ctx.threshold <= 0) {
      expDetail = '전월 실적 절벽 없음 → 0';
    } else {
      var gap = Math.max(0, ctx.cliffTotal - ctx.threshold);
      var gapPct = fuseRound1((gap / ctx.threshold) * 100);
      var gapTxt = '숨은 갭 +' + fmt(gap) + ' = 약관 문턱 ' + fmt(ctx.threshold) + '의 ' + gapPct + '%';
      if (ctx.total <= ctx.cliffTotal) {
        expDetail = '이번 달 ' + fmt(ctx.total) + ' < 실제 절벽 ' + fmt(ctx.cliffTotal) + '(' + gapTxt + ') → 100';
      } else {
        expDetail = '이번 달 ' + fmt(ctx.total) + ' ≥ 실제 절벽 ' + fmt(ctx.cliffTotal) + '(' + gapTxt + ') → 100 × ' + fmt(ctx.cliffTotal) + ' ÷ ' + fmt(ctx.total) + ' = ' + fuse.exposure;
      }
    }
    // ② 8주 관심 하락 · 03 순위 이탈 — history.series 실데이터
    var trendVal, trendDetail, rankVal, rankDetail;
    if (trend.has) {
      trendVal = String(trend.scoreRisk);
      trendDetail = Number(trend.p0.score).toFixed(1) + ' → ' + Number(trend.p1.score).toFixed(1) + '점 · history.series 8주(' + trend.p0.week_start + '~' + trend.p1.week_start + ') · 8주 ' + fusePtsDelta(trend.d8) + ' · 4주 ' + fusePtsDelta(trend.d4) +
        ' → 50 − 4×(' + fuseSigned1(trend.d8) + ') = ' + trend.scoreRaw + (trend.scoreRaw !== trend.scoreRisk ? ' → ' + trend.scoreRisk : '');
      rankVal = String(trend.rankRisk);
      var rankDeltaTxt = trend.rankDelta > 0 ? ('▲' + trend.rankDelta) : (trend.rankDelta < 0 ? ('▼' + Math.abs(trend.rankDelta)) : '');
      rankDetail = 'history.series 순위 ' + trend.rankMove + (rankDeltaTxt ? ' ' + rankDeltaTxt : '') +
        ' → 50 − 5×(' + fuseIntSigned(trend.rankDelta) + ') = ' + trend.rankRaw + (trend.rankRaw !== trend.rankRisk ? ' → ' + trend.rankRisk : '');
    } else if (trend.overall) {
      trendVal = '—'; rankVal = '—';
      trendDetail = 'history.series 상위 25 밖(8주 추이 없음) → ②·③ 제외';
      rankDetail = 'tracked_overall ' + w.label + ' · 종합 ' + trend.overall.rank + '위·' + Number(trend.overall.score).toFixed(1) + '점';
    } else {
      trendVal = '—'; rankVal = '—';
      trendDetail = 'history.series에 없는 카드 — ②·③ 제외';
      rankDetail = '8주 추이 없음';
    }
    // ④ 인용 비공식 — citations.source_mix
    var mixVal = sm ? String(sm.nonOfficialPct) : '—';
    var mixDetail = sm
      ? 'citations.source_mix ' + comma(sm.total) + '건 중 공식 ' + sm.official + '건(' + sm.officialPct + '%) · 비공식 ' + comma(sm.nonOfficial) + '건(' + sm.nonOfficialPct + '%)'
      : 'citations.source_mix 데이터 없음';
    // 산식 · API 필드
    var terms = ['절벽 노출 ' + fuse.exposure];
    if (trend.has) { terms.push('8주 관심 하락 ' + trend.scoreRisk); terms.push('순위 이탈 ' + trend.rankRisk); }
    if (sm) terms.push('인용 비공식 ' + sm.nonOfficialPct);
    var formula = '산식: (' + terms.join(' + ') + ') ÷ ' + fuse.terms + ' = ' + index;
    var fields = 'API 필드: history.series[].points[].score · points[].rank · citations.source_mix.official · total_domain_responses';
    var nowTxt;
    if (ctx.threshold <= 0) {
      nowTxt = '지금 위치 — 전월 실적 절벽 없음 · 이번 달 ' + fmt(ctx.total) + '이면 다음 달 혜택 ' + fmt(ctx.at.monthlyBenefit) + ' · 1년 ' + signed(ctx.at.net);
    } else if (!ctx.met) {
      nowTxt = '지금 절벽 아래 — 절벽선 ' + fmt(ctx.cliffTotal) + '까지 ' + fmt(Math.max(0, ctx.cliffTotal - ctx.total)) + ' 부족 (이번 달 ' + fmt(ctx.total) + ') · 다음 달 혜택 0원';
    } else {
      nowTxt = '지금 절벽 통과 — 절벽선 ' + fmt(ctx.cliffTotal) + ' 위 +' + fmt(Math.max(0, ctx.total - ctx.cliffTotal)) + ' (이번 달 ' + fmt(ctx.total) + ') · 다음 달 혜택 ' + fmt(ctx.at.monthlyBenefit);
    }
    var barW = Math.max(0, Math.min(100, fuse.index || 0));
    return '<div id="cliff-fuse" class="cliff-fuse">' +
      '<p class="caf-head"><span class="caf-tag">GenRank API 실데이터 × 절벽</span> <span id="cliff-fuse-week" class="num">' + esc(w.label + ' (' + w.start + ')') + '</span></p>' +
      '<div id="cliff-risk-cell" class="caf-index">' +
        '<span class="caf-k">실적 방심 위험 지수 <span class="caf-sub">실측 기반 다음 달 관심·혜택 리스크</span></span>' +
        '<span class="caf-val"><b id="cliff-risk-score" class="caf-num num">' + esc(index) + '</b><span class="caf-of num"> / 100</span></span>' +
        '<span class="caf-bar" aria-hidden="true"><span id="cliff-risk-bar" class="caf-bar-fill" style="width:' + barW + '%"></span></span>' +
      '</div>' +
      '<ul id="cliff-risk-parts" class="caf-parts">' +
        '<li id="cliff-part-exposure" class="caf-part"><span class="caf-pk">① 절벽 노출</span> <b id="cliff-part-exposure-v" class="caf-pv num">' + esc(String(fuse.exposure)) + '</b> <span id="cliff-part-exposure-d" class="caf-pd num">' + esc(expDetail) + '</span></li>' +
        '<li id="cliff-part-trend" class="caf-part"><span class="caf-pk">② 8주 관심 하락</span> <b id="cliff-part-trend-v" class="caf-pv num">' + esc(trendVal) + '</b> <span id="cliff-part-trend-d" class="caf-pd num">' + esc(trendDetail) + '</span></li>' +
        '<li id="cliff-part-rank" class="caf-part"><span class="caf-pk">③ 순위 이탈</span> <b id="cliff-part-rank-v" class="caf-pv num">' + esc(rankVal) + '</b> <span id="cliff-part-rank-d" class="caf-pd num">' + esc(rankDetail) + '</span></li>' +
        '<li id="cliff-part-mix" class="caf-part"><span class="caf-pk">④ 인용 비공식</span> <b id="cliff-part-mix-v" class="caf-pv num">' + esc(mixVal) + '</b> <span id="cliff-part-mix-d" class="caf-pd num">' + esc(mixDetail) + '</span></li>' +
      '</ul>' +
      '<p id="cliff-risk-formula" class="caf-formula num">' + esc(formula) + '</p>' +
      '<p id="cliff-risk-fields" class="caf-fields num">' + esc(fields) + '</p>' +
      '<p class="caf-links"><a id="cliff-fuse-card-link" class="finding-src" href="' + esc(cardUrl) + '" target="_blank" rel="noopener" aria-label="' + esc(ctx.card.name + ' GenRank ' + w.label + ' 페이지 열기') + '">' + esc(ctx.card.name + ' GenRank ' + w.label + ' 페이지 ↗') + '</a><a id="cliff-fuse-mix-link" class="finding-src" href="' + esc(catUrl) + '" target="_blank" rel="noopener">GenRank 인용 통계 원문 ↗</a></p>' +
      '<p id="cliff-fuse-now" class="caf-now num">' + esc(nowTxt) + '</p>' +
    '</div>';
  }
  function renderCliffCards(result) {
    var wrap = $('cliff-cards');
    if (!wrap || !result) return;
    var cur = cliffCard(result);
    var cards = (result.cards || []).slice();
    cards.sort(function (a, b) { return (a.genrankRank || 999) - (b.genrankRank || 999); });
    wrap.innerHTML = cards.map(function (c) {
      var pressed = cur && c.id === cur.id;
      var thr = Number(c.threshold || 0);
      var tag = thr > 0 ? ('절벽 ' + comma(thr / 10000) + '만') : '무실적';
      return '<button class="cliff-card-btn" type="button" data-card-id="' + esc(c.id) + '" aria-pressed="' + (pressed ? 'true' : 'false') + '">' +
        '<span class="ccb-name">' + esc(c.card.short_name || c.card.name) + '</span> <span class="ccb-tag num">' + esc(tag) + '</span></button>';
    }).join('');
  }
  function renderCliffSim(result) {
    var box = $('cliff-sim');
    if (!box || !result || !result.best) return;
    var ctx = cliffContext(result);
    if (!ctx) return;
    renderCliffCards(result);
    var Calc = window.FirstCardCalc;
    var slider = $('cliff-slider');
    var amount = $('cliff-amount');
    if (amount) amount.textContent = fmt(ctx.total);
    if (slider) slider.setAttribute('aria-valuetext', fmt(ctx.total) + ' — ' + (ctx.met ? '절벽 통과' : '절벽 아래'));

    // 절벽 지도: 0~100만 트랙 · 채움(이번 달) · 절벽선 · 구간 계단
    var track = $('cliff-track');
    if (track) {
      var pos = Math.max(0, Math.min(100, ctx.total / 10000));
      var html = '<span class="cliff-fill" style="width:' + pos.toFixed(1) + '%"></span>';
      if (ctx.threshold > 0) {
        var cp = Math.max(0, Math.min(100, ctx.cliffTotal / 10000));
        html += '<span class="cliff-marker" style="left:' + cp.toFixed(1) + '%"></span>';
        var mins = [];
        (ctx.card.groups || []).forEach(function (g) { (g.cap_tiers || []).forEach(function (t) { if (t && t.min && mins.indexOf(Number(t.min)) < 0) mins.push(Number(t.min)); }); });
        mins.sort(function (a, b) { return a - b; });
        mins.forEach(function (m) { html += '<span class="cliff-step" style="left:' + Math.max(0, Math.min(100, m / 10000)).toFixed(1) + '%"></span>'; });
      }
      track.innerHTML = html;
    }

    // 결과 한 판
    var resEl = $('cliff-result');
    if (resEl) {
      var verdict, monthlyTxt, annualTxt, linesTxt, stampTxt, stampCls;
      if (ctx.threshold <= 0) {
        verdict = '전월 실적 절벽이 없는 카드 — 이번 달 ' + fmt(ctx.total) + '이면 다음 달 혜택 ' + fmt(ctx.at.monthlyBenefit);
        monthlyTxt = '+' + fmt(ctx.at.monthlyBenefit);
        annualTxt = signed(ctx.at.net);
        linesTxt = '전월 실적 조건 없음 · 연회비 ' + fmt(ctx.at.annualFee) + (ctx.be !== null ? ' · 연회비 본전선 월 ' + fmt(ctx.be) + (ctx.total >= ctx.be ? ' (이번 달 본전선 위)' : ' (이번 달 본전선 아래)') : '');
        stampTxt = '통과'; stampCls = 'stamp stamp-pass';
      } else if (!ctx.met) {
        verdict = '이번 달 ' + fmt(ctx.total) + ' 쓰면, 다음 달 혜택 0원 증발 — 절벽선 ' + fmt(ctx.cliffTotal) + '까지 ' + fmt(Math.max(0, ctx.cliffTotal - ctx.total)) + ' 부족';
        monthlyTxt = '0원';
        annualTxt = signed(ctx.at.net);
        linesTxt = '실적 인정액 ' + fmt(ctx.at.eligibleSpend) + ' · 약관 문턱 ' + fmt(ctx.threshold) +
          (ctx.excl.length ? ' · 실적 제외 ' + exclText(ctx) : ' · 실적 제외 없음') +
          ' → 실제 절벽 ' + fmt(ctx.cliffTotal) + ' · 연회비 ' + fmt(ctx.at.annualFee) + '만 나가요';
        stampTxt = '절벽'; stampCls = 'stamp';
      } else {
        var over = Math.max(0, ctx.total - ctx.cliffTotal);
        verdict = '이번 달 ' + fmt(ctx.total) + ' 쓰면, 다음 달 혜택 ' + fmt(ctx.at.monthlyBenefit) + ' — 절벽선 ' + fmt(ctx.cliffTotal) + ' 통과 (' + fmt(over) + ' 여유)';
        monthlyTxt = '+' + fmt(ctx.at.monthlyBenefit);
        annualTxt = signed(ctx.at.net);
        linesTxt = '실적 인정액 ' + fmt(ctx.at.eligibleSpend) + ' · 약관 문턱 ' + fmt(ctx.threshold) +
          (ctx.excl.length ? ' · 실적 제외 ' + exclText(ctx) : ' · 실적 제외 없음') +
          ' → 실제 절벽 ' + fmt(ctx.cliffTotal) + ' · 연간 혜택 ' + fmt(ctx.at.annualBenefit) + ' − 연회비 ' + fmt(ctx.at.annualFee);
        stampTxt = '통과'; stampCls = 'stamp stamp-pass';
      }
      var annualCls = ctx.at.net < 0 ? ' neg' : '';
      var monthlyCls = ctx.at.monthlyBenefit <= 0 ? ' neg' : '';
      resEl.innerHTML =
        '<div class="cliff-result-main">' +
          '<p id="cliff-verdict" class="cliff-verdict">' + esc(verdict) + '</p>' +
          '<p class="cliff-figures">' +
            '<span class="cliff-figure"><span class="cf-k">다음 달 혜택</span> <b id="cliff-monthly" class="cf-v num' + monthlyCls + '">' + esc(monthlyTxt) + '</b></span>' +
            '<span class="cliff-figure"><span class="cf-k">1년 순혜택</span> <b id="cliff-annual" class="cf-v num' + annualCls + '">' + esc(annualTxt) + '</b></span>' +
          '</p>' +
          '<p id="cliff-lines" class="cliff-lines num">' + esc(linesTxt) + '</p>' +
          cliffFuseHtml(ctx, cliffFuseInfo(ctx)) +
        '</div>' +
        '<div class="stamp-wrap"><span id="cliff-stamp" class="' + stampCls + '" aria-label="' + (stampTxt === '절벽' ? '절벽 아래' : '절벽 통과') + '">' + esc(stampTxt) + '</span></div>';
    }

    // ① 부족액 채우기 vs ② 다른 카드 전환
    var chooseEl = $('cliff-choose');
    if (chooseEl) {
      var fillTxt;
      if (ctx.threshold <= 0) {
        fillTxt = '채울 실적이 없어요 — 전월 실적 조건 없는 카드입니다. 이번 달 ' + fmt(ctx.total) + '이면 12개월 내내 1년 ' + signed(ctx.at.net) + '.';
      } else if (!ctx.met) {
        var shortfall = Math.max(0, ctx.cliffTotal - ctx.total);
        fillTxt = '부족액 ' + fmt(shortfall) + '을 실적 인정 항목으로 채우면(이번 달 ' + fmt(ctx.cliffTotal) + ') 다음 달 혜택 ' + fmt(ctx.atCliff.monthlyBenefit) + ' · 1년 ' + signed(ctx.at.net) + ' → ' + signed(ctx.atCliff.net) +
          ' (낙차 ' + fmt(ctx.atCliff.net - ctx.at.net) + ')' + (ctx.excl.length ? ' · ' + exclText(ctx).split(' ')[0] + '은 실적 제외라 채워도 소용없어요' : '');
      } else {
        var nxt = ctx.nextTier ? ' 다음 계단 ' + fmt(ctx.nextTier.total) + '까지 ' + fmt(Math.max(0, ctx.nextTier.total - ctx.total)) + ' 더 쓰면 월 한도 구간이 올라가요.' : '';
        fillTxt = '절벽 통과 — 이번 달 ' + fmt(ctx.total) + '이면 다음 달 ' + fmt(ctx.at.monthlyBenefit) + ' · 1년 ' + signed(ctx.at.net) + '. 절벽선(' + fmt(ctx.cliffTotal) + ')부터 ' + fmt(Math.max(0, ctx.total - ctx.cliffTotal)) + ' 여유.' + nxt;
      }
      var allAt = Calc.computeAll(state.rules, ctx.spend, 'yes', { genrankRankById: genrankRankMap() });
      var bestAll = allAt.best;
      var noThr = allAt.cards.filter(function (x) { return Number(x.threshold || 0) <= 0; });
      noThr.sort(function (a, b) { return b.net - a.net; });
      var bestNo = noThr[0] || null;
      var switchTxt;
      var noPart = bestNo ? ((bestAll && bestNo.id === bestAll.id) ? ' · 전월 실적 조건 없는 카드' : ' · 무실적 ' + noThr.length + '장 중 1위 ' + bestNo.card.name + ' ' + signed(bestNo.net)) : '';
      if (bestAll && bestAll.id === ctx.cardRes.id) {
        switchTxt = '지금 ' + fmt(ctx.total) + ' 그대로면 이 카드(' + ctx.card.name + ')가 8장 중 1위 ' + signed(bestAll.net) + ' — 유지' + noPart;
      } else if (bestAll) {
        var diff = bestAll.net - ctx.at.net;
        switchTxt = '지금 ' + fmt(ctx.total) + ' 그대로면 8장 중 1위 ' + bestAll.card.name + ' 1년 ' + signed(bestAll.net) + ' (' + ctx.card.name + ' ' + signed(ctx.at.net) + ' 대비 ' + signed(diff) + ')' + noPart;
      } else {
        switchTxt = '';
      }
      chooseEl.innerHTML =
        '<div class="cliff-opt" id="cliff-opt-fill">' +
          '<p class="cliff-opt-title">① 이번 달 부족액 채우기</p>' +
          '<p id="cliff-fill-text" class="cliff-opt-text num">' + esc(fillTxt) + '</p>' +
        '</div>' +
        '<div class="cliff-opt" id="cliff-opt-switch">' +
          '<p class="cliff-opt-title">② 다른 카드 전환</p>' +
          '<p id="cliff-switch-text" class="cliff-opt-text num">' + esc(switchTxt) + '</p>' +
        '</div>';
    }

    // 공식 약관 링크
    var off = $('cliff-official');
    if (off) {
      var srcUrl = (ctx.card.sources && ctx.card.sources[0]) ? ctx.card.sources[0].url : '';
      if (srcUrl) { off.href = srcUrl; off.hidden = false; } else { off.hidden = true; }
      off.setAttribute('aria-label', ctx.card.name + ' 카드사 공식 약관 확인 (새 창)');
    }

    renderCliffCheck(result, ctx);
  }
  function renderCliffCheck(result, ctx) {
    var panel = $('cliff-check-panel');
    var btn = $('cliff-check-btn');
    if (!panel || !ctx) return;
    if (btn) btn.setAttribute('aria-expanded', state.cliffCheckOpen ? 'true' : 'false');
    panel.hidden = !state.cliffCheckOpen;
    if (!state.cliffCheckOpen) { panel.innerHTML = ''; return; }
    var rules = state.rules || {};
    var cats = rules.input_categories || [];
    var shortfall = ctx.threshold > 0 ? Math.max(0, ctx.cliffTotal - ctx.total) : 0;
    var sum = 0;
    var rowsHtml = '';
    cats.forEach(function (cat) {
      var amt = Number(state.spend[cat.id] || 0);
      var isExcl = ctx.excl.indexOf(cat.id) >= 0;
      var picked = !!state.cliffCheckPicked[cat.id];
      if (isExcl) {
        rowsHtml += '<li class="cc-row cc-excl"><span class="cc-box cc-box-off" aria-hidden="true">×</span> <span class="cc-label">' + esc(cat.label) + '</span> <span class="cc-amt num">' + esc(fmt(amt)) + '</span> <span class="cc-tag cc-out">실적 제외</span></li>';
      } else {
        if (picked) sum += amt;
        rowsHtml += '<li class="cc-row"><label class="cc-item"><input class="cc-input sr-only" type="checkbox" data-cat="' + esc(cat.id) + '"' + (picked ? ' checked' : '') + (amt <= 0 ? ' disabled' : '') + '><span class="cc-box" aria-hidden="true"><svg viewBox="0 0 14 14" focusable="false"><path d="M2 7.2 L5.6 10.8 L12 3.6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></path></svg></span> <span class="cc-label">' + esc(cat.label) + '</span></label> <span class="cc-amt num">' + esc(fmt(amt)) + '</span> <span class="cc-tag cc-in">실적 인정</span></li>';
      }
    });
    var statusHtml;
    if (ctx.threshold <= 0) statusHtml = '전월 실적 조건이 없어 부족액이 없어요 — 이번 달 ' + fmt(ctx.total) + '이면 1년 ' + signed(ctx.at.net) + '.';
    else if (shortfall <= 0) statusHtml = '이미 절벽을 통과했어요 (부족액 0원).' + (ctx.nextTier ? ' 다음 계단 ' + fmt(ctx.nextTier.total) + '까지 ' + fmt(Math.max(0, ctx.nextTier.total - ctx.total)) + ' 남았어요.' : '');
    else if (sum >= shortfall) statusHtml = '부족액을 채웠어요 — 체크 ' + fmt(sum) + ' ≥ 부족액 ' + fmt(shortfall) + ' → 이번 달 ' + fmt(ctx.cliffTotal) + '이면 다음 달 혜택 ' + fmt(ctx.atCliff.monthlyBenefit) + ' · 1년 ' + signed(ctx.atCliff.net) + '.';
    else statusHtml = '체크 ' + fmt(sum) + ' / 부족액 ' + fmt(shortfall) + ' — ' + fmt(shortfall - sum) + ' 더 필요해요.';
    panel.innerHTML =
      '<p id="cliff-check-intro" class="cc-intro">' + esc(ctx.threshold > 0
        ? (shortfall > 0 ? '이번 달 부족액 ' + fmt(shortfall) + '을 실적 인정 항목으로 채워 보세요. 체크한 금액 합계가 부족액을 넘는지 보여 드려요.' : '이번 달은 이미 절벽을 통과했어요. 실적 인정·제외 항목과 금액을 확인해 보세요.')
        : '전월 실적 조건이 없는 카드라 부족액이 없어요. 항목별 실적 인정 여부만 보여 드려요.') + '</p>' +
      '<ul id="cliff-check-list" class="cc-list">' + rowsHtml + '</ul>' +
      '<p id="cliff-check-status" class="cc-status num">' + esc(statusHtml) + '</p>' +
      '<p class="cc-note">체크는 ‘이번 달에 이 카드로 옮길 결제’를 고르는 용도예요 · 금액은 내 소비 입력(월)의 항목별 값 · 서버 전송 없음</p>';
  }
  function bindCliff() {
    var wrap = $('cliff-cards');
    if (wrap) {
      wrap.addEventListener('click', function (ev) {
        var b = ev.target && ev.target.closest ? ev.target.closest('.cliff-card-btn') : null;
        if (!b) return;
        var id = b.getAttribute('data-card-id');
        if (!id || id === state.cliffCardId) return;
        state.cliffCardId = id;
        state.cliffCardManual = true;
        var result = window.__FCC_LAST_RESULT__;
        if (result) {
          var c = cliffCardRes(result, id);
          var sl = $('cliff-slider');
          if (c && sl) {
            var Calc = window.FirstCardCalc;
            var cl = Number(c.threshold || 0) > 0 ? Calc.cliffInfo(c.card, state.spend, { assumptions: result.assumptions || {} }) : null;
            var v = cl && cl.total ? cl.total - 1000 : Math.min(1000000, result.totalSpend || 0);
            sl.value = String(Math.max(0, Math.round(v / 1000) * 1000));
          }
        }
        renderAll();
      });
    }
    var slider = $('cliff-slider');
    if (slider) {
      slider.addEventListener('input', function () { scheduleRender(); });
      slider.addEventListener('change', function () { scheduleRender(); });
    }
    var btn = $('cliff-check-btn');
    if (btn) btn.addEventListener('click', function () {
      state.cliffCheckOpen = !state.cliffCheckOpen;
      renderAll();
    });
    var panel = $('cliff-check-panel');
    if (panel) panel.addEventListener('change', function (ev) {
      var t = ev.target;
      if (!t || !t.classList || !t.classList.contains('cc-input')) return;
      var cat = t.getAttribute('data-cat');
      if (t.checked) state.cliffCheckPicked[cat] = true; else delete state.cliffCheckPicked[cat];
      var res = window.__FCC_LAST_RESULT__;
      var ctx = res ? cliffContext(res) : null;
      if (ctx) renderCliffCheck(res, ctx);
    });
    var ics = $('cliff-ics');
    if (ics) ics.addEventListener('click', function () {
      var note = $('cliff-actions-note');
      if (!note) return;
      note.hidden = false;
      note.textContent = '매월 25일 오전 9시 ‘전월 실적 절벽 점검’ 반복 일정이 캘린더에 추가돼요 — 25일이 지나면 그 달 실적이 확정됩니다.';
      clearTimeout(state.cliffNoteTimer);
      state.cliffNoteTimer = setTimeout(function () { if (note) { note.hidden = true; note.textContent = ''; } }, 4000);
    });
  }

  function renderAll() {
    if (!state.rules || !state.snapshot) { showFatal(); return; }
    if (state.emptyMode) { showEmpty(); return; }
    if (state.slowMode) return;
    if (!state.snapshot.rankings_top || state.snapshot.rankings_top.length === 0) { showEmpty(); return; }

    hideStateCards();
    $('input-panel').hidden = false;
    $('statement').hidden = false;
    $('result-main').hidden = false;

    var Calc = window.FirstCardCalc;
    var result = Calc.computeAll(state.rules, state.spend, state.performance, { genrankRankById: genrankRankMap() });
    window.__FCC_LAST_RESULT__ = result;

    var total = result.totalSpend;
    var best = result.best;
    var ai = result.aiTop;
    var first = !state.firstRenderDone;
    // 첫 로드는 선렌더 값을 그대로 쓴다(0→카운트업 깜빡임 없음). 값이 바뀐 뒤에만 200ms 카운트업.
    var dur = (first || prefersReduced()) ? 0 : 200;
    var bestChanged = state.lastBestId !== null && state.lastBestId !== best.id;

    animateAmount($('spend-total'), total, dur, fmt);
    var spendKey = JSON.stringify(state.spend) + '|' + state.performance;
    var pulse = !first && state.lastSpendKey !== '' && state.lastSpendKey !== spendKey;
    ensureCliffState(result);
    renderIllusion(result);
    renderQuickVerdict(result);
    renderHero(result, dur);
    renderCliffSim(result);
    renderHeroSrc(result);
    renderTraps(result);
    renderSources(result);
    renderWhyAi(result);
    renderLedgerHead(result);
    renderLedger(result, bestChanged && !first, pulse);
    renderChecklist(result);
    renderPagesNav();
    renderPagesStrip();
    renderNextWeek();
    renderRevisit(result);
    renderMeasureStrip();
    setIssueWeek();
    renderSticky(result);
    triggerMotion(result, first, bestChanged);
    scheduleLiveSummary(result, dur);

    state.firstRenderDone = true;
    state.lastVerdict = result.verdict;
    state.lastBestId = best.id;
    state.lastSpendKey = spendKey;
    state.stickyAllowed = true;
    updateStickyVisibility();
  }

  function renderHero(result, dur) {
    var best = result.best;
    var snap = state.snapshot;
    var w = weekMeta();
    var overall = (snap.tracked_overall || {})[best.id] || null;
    var nameEl = $('best-card-name');
    if (nameEl) nameEl.textContent = best.card.name;
    var link = $('best-card-link');
    if (link) {
      link.href = overall && overall.slug ? genrankEntityUrl(overall.slug) : genrankCategoryUrl();
      link.setAttribute('aria-label', best.card.name + ' GenRank 페이지 열기');
    }
    var rankEl = $('best-rank-link');
    if (rankEl) {
      rankEl.textContent = overall
        ? 'GenRank ' + w.label + ' 종합 ' + overall.rank + '위 ↗'
        : 'GenRank ' + w.label + ' 순위 밖 ↗';
    }
    // D7: Hero 첫 줄 = GenRank API 순위·점수 × 내 소비 판정 (API 지표가 대표 문장에 들어간다)
    var roleEl = $('hero-role');
    if (roleEl) roleEl.textContent = 'GenRank API ' + apiRankScore(overall) + ' × 내 소비 1년 순혜택 1위';
    var netEl = $('best-net');
    netEl.className = 'best-net num ' + (best.net > 0 ? 'pos' : best.net < 0 ? 'neg' : '');
    animateAmount(netEl, best.net, dur, signed);
    $('best-sub').textContent = '연간 혜택 ' + fmt(best.annualBenefit) + ' − 연회비 ' + fmt(best.annualFee);
    $('best-reason').textContent = bestReason(best, result);
    // D7: GenRank API 지표 × 내 소비 약관 실손익 짝짓기 (Hero 안 두 줄)
    renderHeroApiPair(best, result, overall);
    // Hero 옆 문장형 GenRank.com 원문 링크 — "GenRank 2026-52 NH 올바른 FLEX 페이지 ↗"
    var pageLink = $('hero-genrank-page');
    if (pageLink) {
      pageLink.href = overall && overall.slug ? genrankEntityUrl(overall.slug) : genrankCategoryUrl();
      pageLink.textContent = 'GenRank ' + w.label + ' ' + best.card.name + ' 페이지 ↗';
      pageLink.setAttribute('aria-label', best.card.name + ' GenRank ' + w.label + ' 페이지 열기');
    }
    // D7: 링크 옆 1줄 미리보기 — 이 링크가 가리키는 GenRank 페이지의 실제 내용(종합 순위·점수)
    var heroPreview = $('hero-genrank-preview');
    if (heroPreview) {
      heroPreview.textContent = '이 페이지: ' + best.card.name +
        (overall ? ' · 종합 ' + overall.rank + '위 · ' + scoreText(overall) + '점' : ' · 순위 밖') +
        ' (GenRank ' + w.label + ' API)';
    }
  }

  var GROUP_SHORTCUTS = {
    'nh-bareun-flex': { cafe: '커피', delivery: '배달', transit_telecom: '교통·통신', shop_conv: '쇼핑·편의점' },
    'shinhan-mr-life': { monthly_bill: '공과금·통신', time: '편의점·카페', weekend: '주유' },
    'shinhan-deep-oil': { fuel: '주유', life: '편의점·커피' },
    'samsung-mileage-platinum': { base: '기본 적립', domestic_option: '커피·편의점' },
    'hana-travelog': { base: '모든 가맹점', overseas: '해외결제' },
    'hyundai-zero-ed3-discount': { all: '모든 가맹점' },
    'shinhan-sol-travel-check': { domestic: '편의점·교통', overseas: '해외결제' },
    'woori-jeongseok2-super': { all: '모든 가맹점' }
  };
  function groupShort(cardId, g) {
    var map = GROUP_SHORTCUTS[cardId] || {};
    if (g && g.id && map[g.id]) return map[g.id];
    if (g && g.label) {
      var m = String(g.label).match(/^([^(]+)/);
      return (m ? m[1] : String(g.label)).replace(/\s*(할인|적립|청구할인).*$/, '').trim().slice(0, 16);
    }
    return '';
  }
  function paidGroups(c, sortByAmount) {
    var list = c.breakdown.filter(function (g) { return g.paid && g.amount > 0; });
    if (sortByAmount) list.sort(function (a, b) { return b.amount - a.amount; });
    return list;
  }
  function leadGroupsText(cardId, groups) {
    var capped = groups.filter(function (g) { return g.capApplied; });
    if (capped.length >= 2) {
      var l1 = groupShort(cardId, capped[0]);
      var l2 = groupShort(cardId, capped[1]);
      return l1 + '·' + l2 + ' 등 ' + capped.length + '곳에서 한도까지 받아요';
    }
    if (groups.length) return groupShort(cardId, groups[0]) + '에서 월 ' + fmt(groups[0].amount) + ' 받아요';
    return '이 소비에선 받는 혜택이 없어요';
  }
  function bestReason(best, result) {
    if (result.totalSpend <= 0) return '프리셋을 고르거나 각 항목에 이번 달 카드 소비를 넣으면 1년 순혜택을 계산해 드려요.';
    if (best.threshold > 0 && best.monthsCounted === 0) {
      return '전월실적 ' + fmt(best.threshold) + '을 못 채워 혜택은 0원이에요';
    }
    var paid = paidGroups(best, true);
    var capped = paid.filter(function (g) { return g.capApplied; });
    var lead = (paid.length >= 2 && capped.length === paid.length)
      ? '월 한도 ' + fmt(best.monthlyBenefit) + ' 꽉 차 한도까지 받아요'
      : leadGroupsText(best.id, paid);
    var tail;
    if (best.threshold > 0) tail = best.monthsCounted === 6 ? '연 6개월만 채움' : '전월실적 충족';
    else tail = '전월실적 조건 없음';
    return lead + ' · ' + tail;
  }

  function verdictWord(v) { return v === 'gain' ? '이득' : v === 'loss' ? '손해' : '본전'; }

  // Hero·보조 비교 바로 아래 출처 링크(GenRank 원문) — 누를 수 있는 링크임을 분명히
  function renderHeroSrc(result) {
    var ai = result.aiTop;
    if (!ai) return;
    var snap = state.snapshot || {};
    var w = weekMeta();
    var aiOverall = (snap.tracked_overall || {})[ai.id] || {};
    var aiLink = $('hero-src-genrank');
    if (aiLink) {
      aiLink.href = aiOverall.slug ? genrankEntityUrl(aiOverall.slug) : genrankCategoryUrl();
      aiLink.textContent = '출처: GenRank.com API 응답 ' + w.label + ' 종합 순위 ↗';
    }
  }

  // 판정서 핵심 1줄: AI 1위를 믿었을 때 내 1위 대비 손해액 + AI 인용 중 카드사 공식 비중
  function citationOfficialPct() {
    var mix = (state.snapshot && state.snapshot.citations && state.snapshot.citations.source_mix) || null;
    if (!mix || !(mix.total_domain_responses > 0)) return null;
    return pct(mix.official, mix.total_domain_responses);
  }
  // ── 약관 교차로 찾은 숨은 함정 2 (GenRank 종합 1위 × 카드사 공식 약관 8종 × 내 소비) ──
  // ── 약관 교차로 찾은 숨은 함정 2 (GenRank AI 순위 × 카드사 공식 약관 8종 × 내 소비) ──
  function pct1(rate) {
    var p = Number(rate || 0) * 100;
    return (Math.round(p * 10) / 10).toFixed(1) + '%';
  }
  function capLossInfo(c) {
    var ruleLoss = 0, groupLoss = 0, uncapped = 0;
    (c.breakdown || []).forEach(function (g) {
      if (!g.paid) return;
      groupLoss += Math.max(0, g.raw - g.amount);
      (g.lines || []).forEach(function (l) {
        uncapped += Number(l.rawAmount || 0);
        ruleLoss += Math.max(0, Number(l.rawAmount || 0) - Number(l.amount || 0));
      });
    });
    return { ruleLoss: ruleLoss, groupLoss: groupLoss, total: ruleLoss + groupLoss, uncapped: uncapped };
  }
  function catLabel(rules, id) {
    var list = (rules && rules.input_categories) || [];
    for (var i = 0; i < list.length; i += 1) if (list[i].id === id) return list[i].label;
    return id;
  }
  function renderTraps(result) {
    var el = $('traps');
    if (!el || !result || !result.best || !result.aiTop) return;
    var Calc = window.FirstCardCalc;
    var rules = state.rules || {};
    var snap = state.snapshot || {};
    var assumptions = result.assumptions || {};
    var catIds = (rules.input_categories || []).map(function (c) { return c.id; });
    var best = result.best;
    var ai = result.aiTop;
    var total = result.totalSpend;
    var w = weekMeta();
    var basisDate = ((rules.meta || {}).basis_date || '');

    // 01 전월 실적 절벽 · 손익분기 월 소비액
    var cliff = Calc.cliffInfo(ai.card, state.spend, { assumptions: assumptions });
    var beAi = Calc.breakEvenTotal(ai.card, state.spend, { assumptions: assumptions });
    var beBest = Calc.breakEvenTotal(best.card, state.spend, { assumptions: assumptions });
    var thresholdCards = result.cards.filter(function (c) { return c.threshold > 0; });
    var noThresholdCount = result.cards.length - thresholdCards.length;
    var t1Line = '';
    var t1Case = '';
    if (cliff) {
      t1Line = '전월 실적 절벽 · GenRank 종합 1위 ' + ai.card.name + ', ' + fmt(cliff.total) + ' 밑이면 혜택 0원 · 1년 ' + signed(cliff.beforeNet);
      var beUse = beAi === null ? cliff.total : beAi;
      t1Case = '약관 전월 실적 ' + fmt(ai.threshold) + ' · 연회비 ' + fmt(ai.annualFee) + '. 딱 ' + fmt(cliff.total) + '이면 1년 ' + signed(cliff.atNet) +
        ', 1원 모자란 ' + fmt(cliff.total - 1) + '이면 혜택 0원에 연회비만 나가 1년 ' + signed(cliff.beforeNet) + '(낙차 ' + fmt(cliff.drop) + '). ' +
        (total >= beUse
          ? '내 소비 ' + fmt(total) + '은 손익분기 ' + fmt(beUse) + '보다 ' + fmt(total - beUse) + ' 위(실적 충족)예요.'
          : '지금 내 소비 ' + fmt(total) + '은 손익분기 ' + fmt(beUse) + '에 ' + fmt(beUse - total) + ' 부족해 1년 ' + signed(ai.net) + '이에요.');
    } else {
      t1Line = '연회비 손익분기 · GenRank 종합 1위 ' + ai.card.name + (beAi !== null ? ', 월 ' + fmt(beAi) + ' 이상이면 연회비 ' + fmt(ai.annualFee) + ' 본전' : '');
      t1Case = total > 0 && beAi !== null
        ? 'GenRank 종합 1위 ' + ai.card.name + ' · 전월 실적 조건이 없어 월 ' + fmt(beAi) + ' 이상 쓰면 연회비 ' + fmt(ai.annualFee) + ' 본전이에요. 지금 ' + fmt(total) + ' 소비 → 1년 ' + signed(ai.net) + '.'
        : '소비 금액을 넣으면 GenRank 종합 1위 ' + ai.card.name + '의 손익분기를 계산해 드려요.';
    }
    var t1Second = '';
    if (best.threshold > 0) {
      var excl = (best.card.performance && best.card.performance.excluded_categories) || [];
      var exclLabels = excl.map(function (id) { return catLabel(rules, id); }).join('·');
      var beBestTxt = beBest === null ? '계산 불가' : fmt(beBest);
      t1Second = '내 1위 ' + best.card.name + ' · 손익분기 월 소비액 ' + beBestTxt + ' · 전월 실적 ' + fmt(best.threshold) +
        (excl.length ? ': ' + exclLabels + ' ' + fmt(best.excludedSpend) + '(' + pct1(total > 0 ? best.excludedSpend / total : 0) + ')이 실적에서 빠져서예요. ' : ' 기준이에요. ') +
        (best.eligibleSpend >= best.threshold
          ? '지금 실적 ' + fmt(best.eligibleSpend) + '(' + fmt(best.eligibleSpend - best.threshold) + ' 여유).'
          : '지금 실적 ' + fmt(best.eligibleSpend) + '(' + fmt(best.threshold - best.eligibleSpend) + ' 부족 → 1년 ' + signed(best.net) + ').');
    } else if (best.annualFee === 0) {
      t1Second = '내 1위 ' + best.card.name + ' · 전월 실적도 연회비도 0원이라 손익분기 없이 항상 이득이에요. 지금 1년 ' + signed(best.net) + '.';
    } else if (beBest !== null) {
      t1Second = '내 1위 ' + best.card.name + ' · 전월 실적 조건이 없어 월 ' + fmt(beBest) + ' 이상 쓰면 연회비 ' + fmt(best.annualFee) + ' 본전이에요. ' +
        (total >= beBest ? '지금 ' + fmt(total) + ' → ' + fmt(total - beBest) + ' 위.' : '지금 ' + fmt(total) + ' → ' + fmt(beBest - total) + ' 부족.');
    }
    var t1Meta = '실적 절벽 카드 ' + thresholdCards.length + '장(' + thresholdCards.map(function (c) { return c.card.name; }).join(' · ') + ') · 무실적 ' + noThresholdCount + '장 · 카드사 공식 약관 전월 실적·연회비 기준';
    var aiOverall = (snap.tracked_overall || {})[ai.id] || {};
    var aiUrl = aiOverall.slug ? genrankEntityUrl(aiOverall.slug) : genrankCategoryUrl();
    var aiSrc = (ai.card.sources && ai.card.sources[0]) ? ai.card.sources[0] : null;
    var bestSrc = (best.card.sources && best.card.sources[0]) ? best.card.sources[0] : null;
    var t1Src = '<a class="finding-src" href="' + esc(aiUrl) + '" target="_blank" rel="noopener">출처: GenRank.com API 응답 ' + esc(w.label) + ' 종합 순위 ↗</a>' +
      (aiSrc ? ' · <a class="finding-src" href="' + esc(aiSrc.url) + '" target="_blank" rel="noopener">' + esc(ai.card.name) + ' 공식 약관 ↗</a>' : '') +
      (bestSrc && best.id !== ai.id ? ' · <a class="finding-src" href="' + esc(bestSrc.url) + '" target="_blank" rel="noopener">' + esc(best.card.name) + ' 공식 약관 ↗</a>' : '');

    // 02 표기 할인율 vs 실효 할인율 착시
    var rows = result.cards.map(function (c) {
      var head = Calc.headlineRate(c.card, catIds);
      var eff = total > 0 ? (c.annualBenefit / (total * 12)) : 0;
      var loss = capLossInfo(c);
      var uncappedRate = total > 0 ? (loss.uncapped / total) : 0;
      return { c: c, head: head.rate, headCat: head.category, eff: eff, uncappedRate: uncappedRate, loss: loss.total };
    });
    rows.sort(function (a, b) {
      var ga = a.head - a.eff;
      var gb = b.head - b.eff;
      if (gb !== ga) return gb - ga;
      if (b.loss !== a.loss) return b.loss - a.loss;
      return a.c.card.name < b.c.card.name ? -1 : 1;
    });
    function rowOf(id) {
      for (var i = 0; i < rows.length; i += 1) if (rows[i].c.id === id) return rows[i];
      return null;
    }
    var aiRow = rowOf(ai.id);
    var bestRow = rowOf(best.id);
    var otherRow = (best.id !== ai.id) ? bestRow : (rows.filter(function (r) { return r.c.id !== ai.id; })[0] || bestRow);
    var otherLabel = (best.id !== ai.id) ? ('내 1위 ' + best.card.name) : ('다음으로 격차 큰 카드 ' + otherRow.c.card.name);
    var t2Line = '표기 할인율 착시 · GenRank 종합 1위 ' + ai.card.name + ' 표기 ' + pct1(aiRow.head) + ' → 내 소비 실효 ' + pct1(aiRow.eff);
    var t2Case = '';
    if (total > 0) {
      if (aiRow.eff === 0 && ai.threshold > 0 && (ai.monthsCounted === 0 || !ai.enoughForThreshold)) {
        t2Case = 'GenRank 종합 1위 ' + ai.card.name + ' · 약관 표기 최고 ' + pct1(aiRow.head) + '인데 전월 실적을 못 채워 이번 계산에선 혜택 0원 · 실효 0.0%예요. ';
      } else {
        t2Case = 'GenRank 종합 1위 ' + ai.card.name + ' · 약관 표기 최고 ' + pct1(aiRow.head) + '여도 ' +
          (aiRow.uncappedRate > 0 ? '할인 대상 항목에 다 넣으면 ' + pct1(aiRow.uncappedRate) + ', ' : '') +
          '월 한도에 ' + fmt(aiRow.loss) + '이 잘려 내 소비 ' + fmt(total) + ' 기준 실효 ' + pct1(aiRow.eff) + '예요. ';
      }
      if (otherRow) {
        t2Case += otherLabel + ' · 표기 ' + pct1(otherRow.head) +
          (otherRow.uncappedRate > 0 ? ' → 대상 항목 ' + pct1(otherRow.uncappedRate) : '') +
          ' → 한도에 월 ' + fmt(otherRow.loss) + ' 잘려 실효 ' + pct1(otherRow.eff) + '.';
      }
    } else {
      t2Case = '소비 금액을 넣으면 카드 8장의 표기 할인율과 내 소비 기준 실효 할인율을 비교해 드려요.';
    }
    var rowHtml = rows.map(function (r) {
      var cls = [];
      if (r.c.id === ai.id) cls.push('is-ai');
      if (r.c.id === best.id) cls.push('is-best');
      return '<tr' + (cls.length ? ' class="' + cls.join(' ') + '"' : '') + ' data-card-id="' + esc(r.c.id) + '">' +
        '<th scope="row">' + esc(r.c.card.short_name || r.c.card.name) + '</th>' +
        '<td class="num">' + esc(pct1(r.head)) + '</td>' +
        '<td class="num">' + esc(pct1(r.eff)) + '</td>' +
        '<td class="num">' + esc(fmt(r.loss)) + '</td>' +
        '</tr>';
    }).join('');
    var t2Foot = '표기 = 약관 할인·적립률 중 최고(삼성 MILEAGE는 1마일=15원 가정으로 3.0%) · 실효 = 1년 혜택 ÷ (월 소비×12) · 한도 잘림 = 월 한도 적용 전 이론 혜택 − 실제 월 혜택 · 격차 큰 순 · 빨간 카드명 = GenRank 종합 1위 · 밑줄 카드명 = 내 소비 1위';
    // 접힌 표 미리보기 한 줄: GenRank 종합 1위·내 1위 말고 격차 큰 카드 2장의 표기 → 실효
    var gapTop = rows.filter(function (r) { return r.c.id !== ai.id && r.c.id !== best.id; })
      .slice(0, 2)
      .map(function (r) { return (r.c.card.short_name || r.c.card.name) + ' ' + pct1(r.head) + '→' + pct1(r.eff); })
      .join(' · ');

    el.innerHTML =
      '<h2 id="traps-title" class="traps-title">약관 교차로 찾은 숨은 함정 2</h2>' +
      '<p class="traps-lede">GenRank 종합 1위 × 카드사 공식 약관 8종(전월 실적·월 통합할인한도·연회비) × 내 소비 교차 계산 · GenRank 순위만 봐서는 안 보이는 두 가지.</p>' +
      '<ol class="traps-list">' +
        '<li class="trap" id="trap-1">' +
          '<p class="trap-line"><span class="trap-no num" aria-hidden="true">01</span> <strong id="trap-1-line">' + esc(t1Line) + '</strong></p>' +
          '<p class="trap-case num" id="trap-1-case">' + esc(t1Case) + '</p>' +
          '<p class="trap-case num" id="trap-1-second">' + esc(t1Second) + '</p>' +
          '<p class="trap-meta num" id="trap-1-meta">' + esc(t1Meta) + '</p>' +
          '<p class="trap-src" id="trap-1-src">' + t1Src + '</p>' +
        '</li>' +
        '<li class="trap" id="trap-2">' +
          '<p class="trap-line"><span class="trap-no num" aria-hidden="true">02</span> <strong id="trap-2-line">' + esc(t2Line) + '</strong></p>' +
          '<p class="trap-case num" id="trap-2-case">' + esc(t2Case) + '</p>' +
          '<details id="trap-2-more" class="traps-more acc-details">' +
            '<summary class="acc-summary"><span id="trap-2-more-label">카드 8장 표기·실효 전체 표 보기</span> <span id="trap-2-top" class="trap-top num">' + esc(gapTop) + '</span> <span class="chev" aria-hidden="true">▾</span></summary>' +
            '<div class="acc"><div class="acc-inner">' +
              '<table class="trap-table" id="trap-2-table">' +
                '<caption class="sr-only">카드 8장 표기 최고 할인율·내 소비 실효 할인율·월 한도에 잘린 금액</caption>' +
                '<thead><tr><th scope="col">카드</th><th scope="col">표기</th><th scope="col">실효</th><th scope="col">한도 잘림(월)</th></tr></thead>' +
                '<tbody>' + rowHtml + '</tbody>' +
              '</table>' +
              '<p class="trap-foot num" id="trap-2-foot">' + esc(t2Foot) + '</p>' +
            '</div></div>' +
          '</details>' +
          '<p class="trap-src" id="trap-2-src">출처: 카드사 공식 약관 8종(각 카드사 공식 상품 페이지 확인 ' + esc(basisDate) + ') × 내 소비 ' + esc(fmt(total)) + '</p>' +
        '</li>' +
      '</ol>';
  }

  // ─────────────────────────── D13/D14 SECONDARY: AI 순위 vs 내 소비 순위 — GenRank API 종합 순위 vs 내 지갑 순위 ───────────────────────────
  // GenRank API tracked_overall[].rank(종합 순위, rankings_top[].rank 원천) − 내 지갑 순위(내 소비 1년 순혜택 순위) = 역전폭.
  //   +면 착시 하락(남들은 높은데 내 지갑에선 낮음) · −면 역전 상승(숨은 카드).
  //   최대 착시 = GenRank 종합 8위 안 카드 중 역전폭 최대 · 최대 역전 = 8장 전체 중 역전 상승 최대.
  function illusionData(total, result) {
    var Calc = window.FirstCardCalc;
    if (!state.rules || !state.snapshot) return null;
    var spend = Calc.scaleSpend(state.spend, total);
    var at = Calc.computeAll(state.rules, spend, 'yes', { genrankRankById: genrankRankMap() });
    var tracked = (state.snapshot && state.snapshot.tracked_overall) || {};
    var cards = at.cards.map(function (c) {
      var ov = tracked[c.id] || null;
      return {
        id: c.id,
        name: c.card.name,
        short: c.card.short_name || c.card.name,
        net: c.net,
        annualBenefit: c.annualBenefit,
        annualFee: c.annualFee,
        apiRank: ov && ov.rank !== undefined && ov.rank !== null ? Number(ov.rank) : null,
        apiScore: ov && ov.score !== undefined && ov.score !== null ? Number(ov.score) : null,
        slug: ov && ov.slug ? ov.slug : ''
      };
    });
    var sorted = cards.slice().sort(function (a, b) {
      if (b.net !== a.net) return b.net - a.net;
      if (b.annualBenefit !== a.annualBenefit) return b.annualBenefit - a.annualBenefit;
      var ra = a.apiRank === null ? 999 : a.apiRank;
      var rb = b.apiRank === null ? 999 : b.apiRank;
      return ra - rb;
    });
    sorted.forEach(function (c, i) { c.walletRank = i + 1; });
    cards.forEach(function (c) {
      c.delta = c.apiRank !== null ? (c.walletRank - c.apiRank) : 0; // + = 착시 하락(계단)
      c.gain = c.apiRank !== null ? (c.apiRank - c.walletRank) : -999;
      c.isTop = c.apiRank !== null && c.apiRank <= 8;
    });
    var byApi = cards.slice().sort(function (a, b) {
      var ra = a.apiRank === null ? 999 : a.apiRank;
      var rb = b.apiRank === null ? 999 : b.apiRank;
      if (ra !== rb) return ra - rb;
      return a.walletRank - b.walletRank;
    });
    var shock = null;
    byApi.forEach(function (c) {
      if (!c.isTop) return;
      if (!shock || c.delta > shock.delta ||
        (c.delta === shock.delta && (c.apiRank < shock.apiRank ||
          (c.apiRank === shock.apiRank && c.walletRank > shock.walletRank)))) shock = c;
    });
    var reversal = null;
    cards.forEach(function (c) {
      if (c.apiRank === null) return;
      if (!reversal || c.gain > reversal.gain ||
        (c.gain === reversal.gain && c.apiRank > reversal.apiRank)) reversal = c;
    });
    return { total: total, cards: cards, byApi: byApi, byWallet: sorted, shock: shock, reversal: reversal };
  }
  function illDeltaText(delta) {
    if (delta > 0) return '▼' + delta + '계단';
    if (delta < 0) return '▲' + (-delta) + '계단';
    return '0계단';
  }
  function illDeltaClass(delta) {
    return delta > 0 ? 'drop' : delta < 0 ? 'rise' : 'same';
  }
  function illusionHeadline(il) {
    var s = il && il.shock;
    if (!s) return 'AI 순위 vs 내 소비 순위 — GenRank API 종합 순위 × 내 지갑 순위';
    var who = s.apiRank === 1 ? 'AI가 1위로 꼽은 ' + s.short : '인기 ' + s.apiRank + '위 ' + s.short;
    var drop = s.delta > 0 ? ' ▼' + s.delta + '계단' : (s.delta < 0 ? ' ▲' + (-s.delta) + '계단' : '');
    var line = who + ', 내 ' + fmt(il.total) + '엔 ' + s.walletRank + '위' + drop;
    return s.delta > 0 ? line + ' — 순위 하락' : line;
  }
  function illusionResultHtml(il) {
    var w = weekMeta();
    var s = il.shock;
    var rev = il.reversal;
    var maxScale = 8;
    var rows = il.byApi.map(function (c) {
      var dw = illDeltaClass(c.delta);
      var wPct = Math.max(0, Math.min(100, (Math.abs(c.delta) / maxScale) * 100));
      var isShock = !!(s && c.id === s.id);
      var url = c.slug ? genrankEntityUrl(c.slug) : genrankCategoryUrl();
      var scoreTxt = c.apiScore !== null ? Number(c.apiScore).toFixed(1) + '점' : '점수 없음';
      return '<div class="ill-row' + (isShock ? ' is-shock' : '') + '" role="listitem" data-card-id="' + esc(c.id) +
        '" data-api-rank="' + esc(String(c.apiRank)) + '" data-wallet-rank="' + c.walletRank + '" data-delta="' + c.delta + '">' +
        '<div class="ill-row-top">' +
          '<span class="ill-ranks num" aria-label="GenRank 종합 ' + c.apiRank + '위에서 내 지갑 ' + c.walletRank + '위"><span class="ill-rk ill-rk-api">' + c.apiRank + '</span><span class="ill-arrow" aria-hidden="true">→</span><span class="ill-rk ill-rk-wallet">' + c.walletRank + '</span></span>' +
          '<span class="ill-name">' + esc(c.name) + '</span>' +
          '<b class="ill-delta ' + dw + ' num">' + esc(illDeltaText(c.delta)) + '</b>' +
        '</div>' +
        '<div class="ill-row-track" aria-hidden="true"><span class="ill-row-bar ' + dw + '" style="width:' + wPct.toFixed(1) + '%"></span></div>' +
        '<p class="ill-row-sub num">GenRank ' + c.apiRank + '위·' + esc(scoreTxt) + ' · 1년 ' + esc(signed(c.net)) +
          ' <a class="ill-genrank-link" href="' + esc(url) + '" target="_blank" rel="noopener" aria-label="' + esc(c.name + ' GenRank ' + w.label + ' ' + c.apiRank + '위 페이지 열기') + '"><span class="row-genrank-chip">GenRank ↗</span></a></p>' +
      '</div>';
    }).join('');
    var shockHtml;
    if (s) {
      var sUrl = s.slug ? genrankEntityUrl(s.slug) : genrankCategoryUrl();
      shockHtml =
        '<div class="ill-shock-box" id="illusion-shock-box">' +
          '<p class="ill-shock-head"><span class="ill-tag">최대 하락</span> <a id="illusion-shock-link" class="ill-card-link" href="' + esc(sUrl) + '" target="_blank" rel="noopener">' + esc(s.name) + ' ↗</a></p>' +
          '<p id="illusion-shock" class="ill-shock num">GenRank ' + s.apiRank + '위 → 내 지갑 ' + s.walletRank + '위 <span class="ill-bigdrop ' + illDeltaClass(s.delta) + ' num">' + esc(illDeltaText(s.delta)) + '</span></p>' +
          '<p id="illusion-shock-sub" class="ill-shock-sub num">남들은 ' + s.apiRank + '위, 내 월 ' + esc(fmt(il.total)) + ' 소비는 ' + s.walletRank + '위 · 1년 ' + esc(signed(s.net)) + ' · 역전폭 = 내 지갑 순위 ' + s.walletRank + ' − GenRank API ' + s.apiRank + ' = +' + s.delta + '계단</p>' +
        '</div>';
    } else {
      shockHtml = '<div class="ill-shock-box" id="illusion-shock-box"><p id="illusion-shock" class="ill-shock">GenRank API 순위가 있는 카드가 없어요</p></div>';
    }
    var revHtml = rev
      ? '<p id="illusion-reversal" class="ill-reversal num">최대 역전 — GenRank ' + rev.apiRank + '위 ' + esc(rev.short) + ' → 내 지갑 ' + rev.walletRank + '위 ' + (rev.gain > 0 ? '▲' + rev.gain + '계단' : '0계단') + ' · 1년 ' + esc(signed(rev.net)) + '</p>'
      : '';
    var formula = '역전폭 = 내 지갑 순위 − GenRank API 종합 순위 · API 필드: tracked_overall[].rank · rankings_top[].rank · 내 지갑 순위는 8장 1년 순혜택 순';
    var totalCnt = state.snapshot && state.snapshot.rankings_total ? String(state.snapshot.rankings_total) : '';
    return shockHtml +
      '<div id="illusion-bars" class="ill-bars" role="list" aria-label="GenRank 종합 순위 vs 내 지갑 순위 8장">' + rows + '</div>' +
      revHtml +
      '<p id="illusion-formula" class="ill-formula num">' + esc(formula) + '</p>' +
      '<p class="ill-links"><a id="illusion-card-link" class="finding-src" href="' + esc(s ? (s.slug ? genrankEntityUrl(s.slug) : genrankCategoryUrl()) : genrankCategoryUrl()) + '" target="_blank" rel="noopener">GenRank ' + esc(w.label) + ' ' + esc(s ? s.short : '') + (s ? ' ' + s.apiRank + '위' : '') + ' 페이지 ↗</a>' +
      '<a id="illusion-cat-link" class="finding-src" href="' + esc(genrankCategoryUrl()) + '" target="_blank" rel="noopener">GenRank 신용카드 종합 ' + esc(totalCnt) + '장 순위 ↗</a></p>';
  }
  function renderIllusion(result) {
    var box = $('illusion-sim');
    if (!box || !result || !result.best) return;
    var slider = $('illusion-slider');
    var spendKey = JSON.stringify(state.spend) + '|' + state.performance;
    if (state.illusionTotal === null || state.illusionSpendKey !== spendKey) {
      var initTotal = Math.round(Number(result.totalSpend || 0) / 10000) * 10000;
      initTotal = Math.max(0, Math.min(1500000, initTotal));
      state.illusionTotal = initTotal;
      state.illusionSpendKey = spendKey;
      if (slider) slider.value = String(initTotal);
    }
    var total = Math.max(0, Math.min(1500000, Number(state.illusionTotal || 0)));
    state.illusionTotal = total;
    var amount = $('illusion-amount');
    if (amount) amount.textContent = fmt(total);
    if (slider) slider.setAttribute('aria-valuetext', fmt(total));
    var il = illusionData(total, result);
    if (!il) return;
    window.__FCC_ILLUSION__ = il;
    var resEl = $('illusion-result');
    if (resEl) resEl.innerHTML = illusionResultHtml(il);
    renderIllusionChips(total, result);
  }
  // D13 P0-1: 원터치 26만 칩 — 한 맵에 인기 1위 Mr.Life가 내 지갑 8위로 추락하는 장면을 보여 준다(기본 550,000원 유지).
  function renderIllusionChips(total, result) {
    var chips = $('ill-chips');
    if (!chips) return;
    var cTotal = 260000;
    var cil = illusionData(cTotal, result);
    var cs = cil && cil.shock;
    var label = cs
      ? ('26만: AI ' + cs.apiRank + '위 ' + cs.short + ' → 내 지갑 ' + cs.walletRank + '위 ' + illDeltaText(cs.delta))
      : '26만 보기';
    chips.innerHTML = '<button id="ill-chip-26" class="ill-chip" type="button" data-illusion-total="' + cTotal + '" aria-pressed="' + (total === cTotal ? 'true' : 'false') + '">' + esc(label) + '</button>';
  }
  // ── D10: 첫 화면 맨 위 '결론 1줄' — 전월 실적 절벽(선택 카드 × 이번 달 사용액) · 슬라이더를 움직이면 즉시 갱신 ──
  function renderQuickVerdict(result) {
    var el = $('quick-verdict');
    if (!el || !result || !result.best) return;
    var main = $('qv-main');
    var sub = $('qv-sub');
    if (!main || !sub) return;
    var ctx = cliffContext(result);
    if (!ctx) return;
    var fx = cliffFuseInfo(ctx);
    var riskSuffix = ' · 실적 방심 위험 <span class="qv-risk num">' + fx.index + '/100</span>';
    var w = weekMeta();
    var h1 = $('hero-title');
    if (h1) h1.textContent = cliffHeadlineText(ctx);
    var c = ctx.card;
    var src = '<a id="qv-src" class="finding-src src-anchor" href="' + esc(genrankCategoryUrl()) + '" target="_blank" rel="noopener">출처: 카드사 공식 약관 · GenRank.com ↗ · ' + esc(w.label) + '</a>';
    var exclTxt = exclText(ctx);
    if (ctx.threshold <= 0) {
      main.innerHTML = '전월 실적 조건 없음 — 이번 달 ' + esc(fmt(ctx.total)) + '이면 1년 <span class="qv-amt num">' + esc(signed(ctx.at.net)) + '</span>' + (ctx.be !== null ? ' · 연회비 본전선 월 ' + esc(fmt(ctx.be)) : '') + riskSuffix;
      sub.innerHTML = esc(c.name + ' · 연회비 ' + fmt(ctx.at.annualFee) + ' · 전월 실적 문턱 없음') + ' · ' + src;
      return;
    }
    var cliffPctTxt = exclTxt
      ? ('약관 문턱 ' + fmt(ctx.threshold) + ' → ' + exclTxt + ' 실적 제외 → 지금 소비 비율이면 실제 절벽 ' + fmt(ctx.cliffTotal))
      : ('약관 문턱 ' + fmt(ctx.threshold) + ' · 실적 제외 없음 → 절벽 ' + fmt(ctx.cliffTotal));
    if (!ctx.met) {
      main.innerHTML = '이번 달 ' + esc(fmt(ctx.total)) + '이면 1년 <span class="qv-amt num">' + esc(signed(ctx.at.net)) + '</span> (연회비만) — 절벽선 ' + esc(fmt(ctx.cliffTotal)) + '까지 ' + esc(fmt(Math.max(0, ctx.cliffTotal - ctx.total))) + ' 부족' + riskSuffix;
      sub.innerHTML = esc(c.name + ' · ' + cliffPctTxt) + ' · ' + src;
    } else {
      main.innerHTML = '이번 달 ' + esc(fmt(ctx.total)) + '이면 1년 <span class="qv-amt num">' + esc(signed(ctx.at.net)) + '</span> — 절벽선 ' + esc(fmt(ctx.cliffTotal)) + ' 통과 (' + esc(fmt(Math.max(0, ctx.total - ctx.cliffTotal))) + ' 여유)' + riskSuffix;
      sub.innerHTML = esc(c.name + ' · ' + cliffPctTxt) + ' · ' + src;
    }
  }
  function bindIllusion() {
    var slider = $('illusion-slider');
    if (slider) {
      var onSlide = function () {
        state.illusionTotal = Math.max(0, Math.min(1500000, Number(slider.value || 0)));
        scheduleRender();
      };
      slider.addEventListener('input', onSlide);
      slider.addEventListener('change', onSlide);
    }
    var chips = $('ill-chips');
    if (chips) {
      chips.addEventListener('click', function (ev) {
        var btn = ev.target && ev.target.closest ? ev.target.closest('.ill-chip') : null;
        if (!btn) return;
        var v = Number(btn.getAttribute('data-illusion-total') || 0);
        state.illusionTotal = Math.max(0, Math.min(1500000, v));
        if (slider) slider.value = String(state.illusionTotal);
        scheduleRender();
      });
    }
    var saveBtn = $('save-share-card');
    if (saveBtn) saveBtn.addEventListener('click', saveShareCardPng);
  }

  // ── D10 SECONDARY: 공식 약관 vs 인용 출처 비율 (정보 유통기한 판독) ──
  var CAP_NOTES = {
    'hana-travelog': '해외 3% 구간 월 5만 하나머니(통합) · 기본 1% 한도 없음',
    'samsung-mileage-platinum': '기본 적립 한도 없음 · 국내형 옵션 월 2,000마일(30,000원)',
    'hyundai-zero-ed3-discount': '한도 제한 없음 (실적·한도 없음)',
    'woori-jeongseok2-super': '월 할인한도 100,000원'
  };
  function capSummary(card) {
    if (CAP_NOTES[card.id]) return CAP_NOTES[card.id];
    var parts = [];
    (card.groups || []).forEach(function (g) {
      var name = groupShort(card.id, g);
      if (g.cap_tiers && g.cap_tiers.length) {
        var caps = g.cap_tiers.map(function (t) { return Number(t.cap); });
        parts.push(name + ' ' + fmt(caps[0]) + (caps[caps.length - 1] !== caps[0] ? '→' + fmt(caps[caps.length - 1]) : ''));
      } else if (Number(g.monthly_cap || 0) > 0) {
        parts.push(name + ' ' + fmt(g.monthly_cap));
      } else {
        var rcs = (g.rules || []).map(function (r) { return r.monthly_cap; }).filter(function (x) { return x !== null && x !== undefined; });
        if (rcs.length) parts.push(name + ' ' + (rcs.length > 1 ? rcs.map(function (x) { return fmt(x); }).join(' + ') : fmt(rcs[0])));
      }
    });
    return parts.length ? parts.join(' · ') : '한도 제한 없음';
  }
  function renderSources(result) {
    var body = $('sources-body');
    if (!body || !result || !result.best) return;
    var snap = state.snapshot || {};
    var w = weekMeta();
    var Calc = window.FirstCardCalc;
    var rules = state.rules || {};
    var assumptions = result.assumptions || {};
    var mix = (snap.citations && snap.citations.source_mix) || null;
    var catUrl = genrankCategoryUrl();
    var totalCit = mix ? Number(mix.total_domain_responses || 0) : 0;
    var official = mix ? Number(mix.official || 0) : 0;
    var comparison = mix ? Number(mix.comparison || 0) : 0;
    var portal = mix ? Number(mix.portal_community || 0) : 0;
    var pOfficial = totalCit ? pct(official, totalCit) : 0;
    var pComparison = totalCit ? pct(comparison, totalCit) : 0;
    var pPortal = totalCit ? pct(portal, totalCit) : 0;
    var nonOfficial = totalCit ? Math.round((100 - pOfficial) * 10) / 10 : 0;
    var doms = ((snap.citations && snap.citations.domains) || []).slice(0, 6);
    var domTxt = doms.map(function (d) { return d.domain + ' ' + d.responses; }).join(' · ');

    // 카드 8장 공식 약관 사각지대표 (GenRank 순위순, 행마다 GenRank /e/ 링크)
    var cardsSorted = (result.cards || []).slice();
    cardsSorted.sort(function (a, b) { return (a.genrankRank || 999) - (b.genrankRank || 999); });
    var gapRows = cardsSorted.map(function (c) {
      var overall = trackedOf(c.id);
      var url = overall && overall.slug ? genrankEntityUrl(overall.slug) : catUrl;
      var thr = Number(c.threshold || 0);
      var excl = (c.card.performance && c.card.performance.excluded_categories) || [];
      var cl = thr > 0 ? Calc.cliffInfo(c.card, state.spend, { assumptions: assumptions }) : null;
      var cliffTotal = cl ? cl.total : thr;
      var cliffCell;
      if (thr > 0) {
        cliffCell = '약관 ' + fmt(thr);
        if (excl.length) {
          var labels = excl.map(function (id) { return catLabel(rules, id); }).join('·');
          cliffCell += ' · 제외 ' + labels + ' ' + fmt(c.excludedSpend) + (result.totalSpend > 0 ? '(' + pct(c.excludedSpend, result.totalSpend) + '%)' : '') + ' → 실제 절벽 ' + fmt(cliffTotal);
        } else {
          cliffCell += ' → 절벽 ' + fmt(cliffTotal);
        }
      } else {
        cliffCell = '없음 (무실적)';
      }
      var be = Calc.breakEvenTotal(c.card, state.spend, { assumptions: assumptions });
      var beCell = be === 0 ? '연회비 0원 · 본전선 없음' : (be === null ? '계산 불가' : '월 ' + fmt(be) + ' 이상' + (thr > 0 && be === cliffTotal ? ' (절벽과 같음)' : '') + ' · 연회비 ' + fmt(c.annualFee));
      var rankTxt = overall ? ('GenRank ' + w.label + ' 종합 ' + overall.rank + '위·' + scoreText(overall) + '점') : 'GenRank 순위 밖';
      return '<tr class="src-gap-row" data-card-id="' + esc(c.id) + '">' +
        '<th scope="row"><a class="src-card-link" href="' + esc(url) + '" target="_blank" rel="noopener" aria-label="' + esc(c.card.name + ' GenRank ' + w.label + ' 페이지 열기') + '">' + esc(c.card.name) + ' ↗</a> <span class="src-rank num">' + esc(rankTxt) + '</span></th>' +
        '<td data-label="전월 실적 절벽" class="num">' + esc(cliffCell) + '</td>' +
        '<td data-label="월간 한도" class="num">' + esc(capSummary(c.card)) + '</td>' +
        '<td data-label="연회비 본전선" class="num">' + esc(beCell) + '</td>' +
      '</tr>';
    }).join('');

    // 8주 순위 변동 (history.series) — 4주 변화 큰 순
    var series = (snap.history && snap.history.series) || [];
    var hist = [];
    series.forEach(function (sr) {
      var card = null;
      for (var i = 0; i < (rules.cards || []).length; i += 1) if (sameName(rules.cards[i].name, sr.name)) { card = rules.cards[i]; break; }
      var pts = sr.points || [];
      if (!card || pts.length < 2) return;
      var p0 = pts[0], p4 = pts[Math.max(0, pts.length - 4)], p1 = pts[pts.length - 1];
      var d4 = Math.round((Number(p1.score) - Number(p4.score)) * 10) / 10;
      var d8 = Math.round((Number(p1.score) - Number(p0.score)) * 10) / 10;
      hist.push({ card: card, p0: p0, p4: p4, p1: p1, d4: d4, d8: d8 });
    });
    hist.sort(function (a, b) { return Math.abs(b.d4) - Math.abs(a.d4); });
    function signedPts(v) { return (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(1) + '점'; }
    var histHtml = hist.map(function (h) {
      var overall = trackedOf(h.card.id);
      var url = overall && overall.slug ? genrankEntityUrl(overall.slug) : catUrl;
      var rankMove = h.p0.rank === h.p1.rank ? h.p1.rank + '위 유지' : h.p0.rank + '위→' + h.p1.rank + '위';
      return '<li class="src-hist-row" data-card-id="' + esc(h.card.id) + '"><a class="src-card-link" href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(h.card.name) + ' ↗</a> <span class="num">' + esc(Number(h.p4.score).toFixed(1)) + '→' + esc(Number(h.p1.score).toFixed(1)) + '점 · 4주 ' + esc(signedPts(h.d4)) + ' · 8주 ' + esc(signedPts(h.d8)) + ' · ' + esc(rankMove) + '</span></li>';
    }).join('');

    // 질문 3개 (questions[].top) — 사회초년생 · 전월 실적 조건 없는 · 혜택이 가장 좋은
    var qs = snap.questions || [];
    var picked = [];
    function pushQ(q) { if (q && picked.indexOf(q) < 0) picked.push(q); }
    pushQ(findFirstQuestion());
    for (var i = 0; i < qs.length; i += 1) if (qs[i].slug === 'financial-creditcards-best-general-4') pushQ(qs[i]);
    for (var j = 0; j < qs.length; j += 1) if (qs[j].slug === 'credit-cards-offer-rewards-ko') pushQ(qs[j]);
    for (var k = 0; k < qs.length && picked.length < 3; k += 1) pushQ(qs[k]);
    var qHtml = picked.slice(0, 3).map(function (q) {
      var tops = (q.top || []).slice(0, 3).map(function (t) { return t.name + ' ' + t.mentions_4w + '회(' + t.models + '개 AI 표면' + (t.first_place ? ' · 1순위 ' + t.first_place + '회' : '') + ')'; }).join(' · ');
      return '<li class="src-q-row"><a class="src-q-link" href="' + esc(genrankQuestionUrl(q.slug)) + '" target="_blank" rel="noopener">‘' + esc(q.text) + '’ GenRank 질문 페이지 ↗</a> <a class="inline-link src-q-local" href="' + esc(localQuestionUrl(q.slug)) + '">질문별 페이지</a>' +
        '<p class="src-q-tops num">' + esc(tops) + '</p></li>';
    }).join('');
    var histWeeks = (snap.history && snap.history.weeks) || [];
    var histIds = hist.map(function (h) { return h.card.id; });
    var histOut = (rules.cards || []).filter(function (c) { return histIds.indexOf(c.id) < 0; }).map(function (c) { return c.name; });

    body.innerHTML =
      '<div id="src-mix" class="src-mix">' +
        '<p class="src-big"><span id="src-official-pct" class="src-big-num num">' + esc(pOfficial + '%') + '</span> <span class="src-big-label">GenRank AI 인용 <b id="src-total" class="num">' + esc(comma(totalCit)) + '</b>건 중 <b>카드사 공식 도메인</b> <b id="src-official" class="num">' + esc(String(official)) + '</b>건</span> <a id="src-mix-link" class="finding-src" href="' + esc(catUrl) + '" target="_blank" rel="noopener">GenRank.com 인용 통계 ↗</a></p>' +
        '<ul class="src-mix-list">' +
          '<li class="src-mix-row" data-group="official"><span class="src-mix-k">카드사 공식</span><span class="src-mix-track" aria-hidden="true"><span class="src-mix-bar src-bar-official" style="width:' + pOfficial + '%"></span></span><span class="src-mix-v num">' + esc(official + '건 · ' + pOfficial + '%') + '</span></li>' +
          '<li class="src-mix-row" data-group="comparison"><span class="src-mix-k">비교사이트·매체</span><span class="src-mix-track" aria-hidden="true"><span class="src-mix-bar src-bar-comparison" style="width:' + pComparison + '%"></span></span><span class="src-mix-v num">' + esc(comparison + '건 · ' + pComparison + '%') + '</span></li>' +
          '<li class="src-mix-row" data-group="portal"><span class="src-mix-k">포털·블로그·커뮤니티</span><span class="src-mix-track" aria-hidden="true"><span class="src-mix-bar src-bar-portal" style="width:' + pPortal + '%"></span></span><span class="src-mix-v num">' + esc(portal + '건 · ' + pPortal + '%') + '</span></li>' +
        '</ul>' +
        '<p id="src-domains" class="src-domains num">많이 인용된 곳: ' + esc(domTxt) + '</p>' +
        '<p class="src-note">공식 도메인 = 카드사·은행 공식 페이지. 나머지 <b id="src-nonofficial-pct">' + esc(nonOfficial + '%') + '</b>는 비교·요약 글이에요 — 그 글들이 잘 안 적는 약관 항목을 아래에서 공식 약관으로 직접 계산했습니다. <a class="finding-src" href="' + esc(catUrl) + '" target="_blank" rel="noopener">GenRank.com 인용 원문 보기 ↗</a></p>' +
      '</div>' +
      '<h3 id="src-gap-title" class="src-sec-title">블로그가 빼먹는 약관 사각지대 3 — 카드 8장 공식 약관 vs 인용</h3>' +
      '<p id="src-gap-lede" class="src-gap-lede">① 전월 실적 절벽(제외 항목 포함) · ② 월간 통합 한도 · ③ 연회비 본전선 — GenRank 인용의 ' + esc(nonOfficial + '%') + '가 카드사 공식 밖인데, 그 글들이 안 적는 세 가지를 공식 약관으로 계산했습니다. 카드 이름을 누르면 GenRank 카드 페이지가 열려요.</p>' +
      '<div class="src-table-wrap"><table id="src-gap-table" class="src-gap-table">' +
        '<caption class="sr-only">카드 8장 공식 약관 사각지대 — 전월 실적 절벽·월간 한도·연회비 본전선</caption>' +
        '<thead><tr><th scope="col">카드</th><th scope="col">전월 실적 절벽</th><th scope="col">월간 한도</th><th scope="col">연회비 본전선</th></tr></thead>' +
        '<tbody>' + gapRows + '</tbody>' +
      '</table></div>' +
      '<p class="src-foot num">실제 절벽 = 내 소비 9항목 비율 그대로 실적 제외 항목을 뺀 뒤 전월 실적 문턱에 닿는 총 사용액 · 본전선 = 1년 순혜택 ≥ 0이 되는 최소 월 사용액 · 출처: 카드사 공식 약관 8장(확인 2026-12-21)</p>' +
      '<h3 class="src-sec-title">정보 유통기한 — 8주 순위 변동 (history.series)</h3>' +
      '<ul id="src-history" class="src-history">' + histHtml + '</ul>' +
      '<p id="src-history-src" class="src-src-line">출처: GenRank API <code>history.series</code> 8주(' + esc(histWeeks.length ? histWeeks[0] : '') + '~' + esc(histWeeks.length ? histWeeks[histWeeks.length - 1] : '') + ') · 4주 = ' + esc(hist.length ? hist[0].p4.week_start : w.start) + ' 대비' + (histOut.length ? ' · history 상위 25 밖 추적 카드: ' + esc(histOut.join(' · ')) : '') + ' · <a class="finding-src" href="' + esc(catUrl) + '" target="_blank" rel="noopener">GenRank.com 신용카드 실시간 데이터 보기 ↗</a></p>' +
      '<h3 class="src-sec-title">사람들이 많이 묻는 카드 (questions 4주 언급)</h3>' +
      '<ul id="src-questions" class="src-questions">' + qHtml + '</ul>' +
      '<p id="src-fields" class="src-src-line num">GenRank API 필드: <code>citations.source_mix</code> · <code>citations.domains[]</code> · <code>history.series[].points[]</code> · <code>questions[].top[].mentions_4w</code> · <code>tracked_overall[].rank</code> — 측정 주 ' + esc(w.label) + ' (' + esc(w.start) + ')</p>' +
      '<p class="src-links"><a id="src-q-link" class="genrank-page-link" href="' + esc(picked.length ? genrankQuestionUrl(picked[0].slug) : catUrl) + '" target="_blank" rel="noopener">GenRank 질문 ‘' + esc(picked.length ? picked[0].text : '신용카드') + '’ 원문 보기 ↗</a> · <a id="src-cat-link" class="genrank-page-link" href="' + esc(catUrl) + '" target="_blank" rel="noopener">GenRank.com 신용카드 카테고리 보기 ↗</a></p>';
  }

  function renderWhyAi(result) {
    var snap = state.snapshot;
    var ai = result.aiTop;
    var w = weekMeta();
    var matrix = snap.matrix || { surfaces: [], rows: [] };
    var row = null;
    for (var i = 0; i < matrix.rows.length; i += 1) {
      if (matrix.rows[i].name === ai.card.name) { row = matrix.rows[i]; break; }
    }
    var overall = (snap.tracked_overall || {})[ai.id];
    var rank = overall && overall.rank !== undefined ? overall.rank : 1;
    var score = overall && overall.score !== undefined ? overall.score : null;
    var scoreTxt = score !== null ? Number(score).toFixed(1) : '-';
    var mentioned = row && row.cells ? row.cells.filter(function (c) { return Number(c.mentions || 0) > 0; }).length : 0;
    var mix = (snap.citations && snap.citations.source_mix) || null;
    var officialPct = mix && mix.total_domain_responses > 0 ? pct(mix.official, mix.total_domain_responses) : null;

    // 1줄 요약 (모바일 390px에서 한 줄)
    var summary = 'GenRank ' + rank + '위 · ' + scoreTxt + '점' + (officialPct !== null ? ' · 공식 인용 ' + officialPct + '%' : '');
    $('why-ai-summary-text').textContent = summary;

    var brandLink = $('why-ai-brand-link');
    if (brandLink && overall && overall.slug) {
      brandLink.textContent = 'GenRank ' + w.label + ' ' + ai.card.name + ' 페이지 ↗';
      brandLink.href = genrankEntityUrl(overall.slug);
    }

    $('why-ai-score').innerHTML = esc(scoreTxt + '점 · 종합 ' + rank + '위 · ') +
      '<a id="why-ai-brand-link" class="inline-link" href="' + esc(overall && overall.slug ? genrankEntityUrl(overall.slug) : genrankCategoryUrl()) + '" target="_blank" rel="noopener">' +
      esc('GenRank ' + w.label + ' ' + ai.card.name + ' 페이지 ↗') + '</a>';

    if (row && row.total) {
      $('why-ai-mentions').textContent = row.total.trials + '답변 중 ' + row.total.mentions + '회 · ' + (mentioned === 6 ? 'AI 6곳 모두' : 'AI 6곳 중 ' + mentioned + '곳');
      var modelRows = matrix.surfaces.map(function (s, idx) {
        var cell = (row.cells || [])[idx] || (row.cells || []).filter(function (c) { return c.model_id === s.model_id; })[0] || {};
        return '<tr><th scope="row">' + esc(s.name) + '</th><td class="num">' + (cell.mentions || 0) + ' / ' + (cell.trials || 0) + '</td></tr>';
      }).join('');
      $('why-ai-models').innerHTML = '<tbody>' + modelRows + '</tbody>';
    } else {
      $('why-ai-mentions').textContent = '언급 데이터 없음';
      $('why-ai-models').innerHTML = '';
    }

    if (mix && mix.total_domain_responses > 0) {
      var total = mix.total_domain_responses;
      var official = mix.official || 0;
      var comparison = mix.comparison || 0;
      var portal = mix.portal_community || 0;
      $('source-mix-text').textContent = '카드사 공식 ' + official + '건(' + pct(official, total) + '%) · 비교사이트·매체 ' + comparison + '건(' + pct(comparison, total) + '%) · 포털·블로그·커뮤니티 ' + portal + '건(' + pct(portal, total) + '%) · 이번 주 신용카드 답변 인용 ' + total + '건';
      var doms = (snap.citations.domains || []).slice(0, 6).map(function (d) { return d.domain + ' ' + d.responses; });
      $('source-mix-top').textContent = '많이 본 곳: ' + doms.join(' · ');
    } else {
      $('source-mix-text').textContent = '이번 주 인용 출처 데이터가 없어요.';
      $('source-mix-top').textContent = '';
    }

    var ev = (snap.evidence || {})[ai.id];
    if (ev) {
      var pctOfficial = ev.cited_total > 0 ? Math.round((ev.citation_groups.official / ev.cited_total) * 1000) / 10 : 0;
      var topDoms = (ev.top_domains || []).slice(0, 4).map(function (d) { return d.domain + ' ' + d.count; }).join(' · ');
      $('why-ai-card-evidence').textContent = '‘' + ai.card.name + '’ 관련 이번 주 답변 ' + ev.answers_mentioning + '건(전체 ' + ev.answers_measured + '건)이 인용한 ' +
        ev.cited_total + '건 중 카드사 공식 ' + ev.citation_groups.official + '건(' + pctOfficial + '%) · 비교사이트·매체 ' + ev.citation_groups.comparison +
        '건 · 포털·블로그·커뮤니티 ' + ev.citation_groups.portal_community + '건 · 많이 본 곳: ' + topDoms;
    } else {
      $('why-ai-card-evidence').textContent = '이 카드 근거 데이터가 없어요.';
    }

    var fq = findFirstQuestion();
    if (fq && fq.top && fq.top.length) {
      var top3 = fq.top.slice(0, 3).map(function (t) { return t.name + ' ' + t.mentions_4w + '회(' + t.models + '개 AI)'; }).join(' · ');
      $('first-question').innerHTML = esc('“' + fq.text + '” 4주 언급: ' + top3) +
        ' <a class="inline-link" href="' + esc(genrankQuestionUrl(fq.slug)) + '" target="_blank" rel="noopener">GenRank 질문 페이지 ↗</a>' +
        ' · <a class="inline-link" href="' + esc(localQuestionUrl(fq.slug)) + '">질문별 페이지</a>';
    } else {
      $('first-question').textContent = '';
    }

    var cat = $('citations-link');
    if (cat) cat.href = genrankCategoryUrl();
  }

  function capNoteHtml(result) {
    var best = result && result.best;
    if (!best) return '';
    var paid = paidGroups(best, true);
    var capped = paid.filter(function (g) { return g.capApplied; });
    if (!(paid.length >= 2 && capped.length === paid.length && best.monthlyBenefit > 0)) return '';
    var names = paid.map(function (g) { return groupShort(best.id, g); }).join(', ');
    return '<p id="ledger-cap-note" class="ledger-cap-note">' +
      esc(best.card.name + '는 ' + names + ' ' + paid.length + '개 항목의 월 한도 합 ' + fmt(best.monthlyBenefit) + '에 꽉 차서, 소비가 늘어도 1년 순혜택은 ' + signed(best.net) + ' 그대로예요.') +
      '</p>';
  }

  function renderLedgerHead(result) {
    var snap = state.snapshot;
    var w = weekMeta();
    var tracked = snap.tracked_overall || {};
    var nh = tracked['nh-bareun-flex'];
    var fq = findFirstQuestion();
    var cat = genrankCategoryUrl();
    var qUrl = fq ? genrankQuestionUrl(fq.slug) : cat;
    var nhRank = nh && nh.rank ? nh.rank : null;
    var axis = axisInfo(result);
    var subLead = axis.mode === 'both'
      ? '오른쪽은 플러스, 왼쪽 빨간 막대는 연회비가 더 커서 손해예요.'
      : (axis.mode === 'neg'
        ? '왼쪽 빨간 막대는 연회비가 더 커서 손해예요.'
        : '전부 플러스예요. 오른쪽으로 길수록 1년 순혜택이 커요.');
    var basis = '후보 8장 = <a class="genrank-link" href="' + esc(cat) + '" target="_blank" rel="noopener">GenRank ' + esc(w.label) + ' 종합</a> 1~7위 + ' +
      '<a class="genrank-link" href="' + esc(qUrl) + '" target="_blank" rel="noopener">‘사회초년생 첫 신용카드’ 질문</a> 2위(NH ' + (nhRank !== null ? nhRank + '위' : '순위 밖') + ') · <span class="nowrap">측정 주 ' + esc(w.label) + ' (' + esc(w.start) + ')</span>';
    $('ledger-head').innerHTML =
      '<h3 class="ledger-title">내 소비 기준 카드별 손익계산서</h3>' +
      '<p class="ledger-basis">' + basis + '</p>' +
      '<p class="ledger-sub">' + subLead + ' 카드 비교 30~40분 대신 1분, 카드사 약관과 내 소비로 계산했어요. ‘계산 과정’을 누르면 기준 금액과 가정이 보여요.</p>' +
      capNoteHtml(result);
  }

  function deltaTag(overall) {
    if (!overall || typeof overall.previous_rank !== 'number' || overall.previous_rank === overall.rank) return '';
    var d = overall.previous_rank - overall.rank;
    return '<span class="tag num">' + (d > 0 ? '▲' + d : '▼' + Math.abs(d)) + ' · ' + overall.previous_rank + '→' + overall.rank + '</span>';
  }

  function lineMath(line) {
    if (line.kind === 'per_liter') {
      var fu = '기준 주유 ' + fmt(line.base);
      if (line.share !== 1) fu += ' × ' + shareText(line.share) + ' 가정';
      fu += ' ÷ ' + fmt(line.pricePerLiter) + '/ℓ × ' + fmt(line.wonPerLiter) + '/ℓ';
      return fu;
    }
    if (line.kind === 'tiered_benefit') {
      return '기준 ' + fmt(line.base) + ' × ' + pctText(line.firstRate) + '(한도 ' + fmt(line.firstCap) + ') 초과분 × ' + pctText(line.thenRate);
    }
    var s = '기준 ' + fmt(line.base) + ' × ' + pctText(line.rate);
    if (line.share !== 1) s += ' × ' + shareText(line.share) + ' 가정';
    return s;
  }

  function axisInfo(result) {
    var maxPos = 0;
    var maxNeg = 0;
    result.sorted.forEach(function (c) {
      if (c.net > maxPos) maxPos = c.net;
      if (-c.net > maxNeg) maxNeg = -c.net;
    });
    var mode = (maxPos > 0 && maxNeg > 0) ? 'both' : (maxNeg > 0 ? 'neg' : 'pos');
    return { mode: mode, maxPos: maxPos, maxNeg: maxNeg, maxAbs: Math.max(maxPos, maxNeg) };
  }

  function barHtml(c, axis) {
    var denom = axis.mode === 'pos' ? axis.maxPos : (axis.mode === 'neg' ? axis.maxNeg : axis.maxAbs);
    var scale = denom > 0 ? Math.min(1, Math.abs(c.net) / denom) : 0;
    var cls = c.net > 0 ? 'pos' : (c.net < 0 ? 'neg' : 'zero');
    var target = scale.toFixed(4);
    return '<div class="ledger-bar" aria-hidden="true">' +
      '<div class="bar-track mode-' + axis.mode + '">' +
        '<span class="bar-axis"></span>' +
        '<span class="bar-fill ' + cls + '" data-scale="' + target + '" style="--scale:' + target + '"></span>' +
      '</div>' +
    '</div>';
  }

  function renderLegend(mode) {
    var el = $('ledger-legend');
    if (!el) return;
    el.className = 'ledger-legend mode-' + mode;
    if (mode === 'both') {
      el.innerHTML = '<span class="legend-neg">◂ 연회비 초과 손실</span><span class="legend-zero">0원</span><span class="legend-pos">+ 순혜택 ▸</span>';
    } else if (mode === 'pos') {
      el.innerHTML = '<span class="legend-zero">0원</span><span class="legend-pos">전부 플러스 · + 순혜택 ▸</span>';
    } else {
      el.innerHTML = '<span class="legend-neg">◂ 연회비 초과 손실</span><span class="legend-zero">0원</span>';
    }
  }

  function singleBadge(c, result) {
    if (c.id === result.bestId) return '<span class="tag tag-best">내 소비 1위</span>';
    if (c.id === result.aiTopId) return '<span class="tag tag-ai">GenRank 1위</span>';
    if (c.threshold > 0 && (!c.enoughForThreshold || state.performance === 'no')) return '<span class="tag">전월실적 미달</span>';
    if (c.threshold > 0 && c.monthsCounted === 6) return '<span class="tag">연 6개월만</span>';
    if (c.threshold === 0) return '<span class="tag">무실적</span>';
    return '';
  }

  function cardOneLiner(c, best, idx, result) {
    if (c.id === best.id) {
      if (result.totalSpend <= 0) return '소비를 넣으면 어디서 남는지 바로 짚어 드려요';
      if (c.threshold > 0 && c.monthsCounted === 0) return '전월실적이 모자라 혜택은 0원, 연회비가 낮아 1위예요';
      var paid = paidGroups(c, true);
      var capped = paid.filter(function (g) { return g.capApplied; });
      if (capped.length >= 2) {
        return groupShort(c.id, capped[0]) + '·' + groupShort(c.id, capped[1]) + ' 등 ' + capped.length + '곳에서 한도까지 받았어요';
      }
      if (paid.length) return groupShort(c.id, paid[0]) + '에서 월 ' + fmt(paid[0].amount) + ' 받았어요';
      return '이 소비에선 받는 혜택이 없어요';
    }
    if (c.threshold > 0 && c.monthsCounted === 0) {
      return c.enoughForThreshold ? '전월실적을 못 채운다고 보고 0원으로 계산했어요' : '전월실적 ' + fmt(c.threshold) + '을 못 채워서 혜택이 0원이에요';
    }
    if (c.net < 0) return '연회비가 혜택보다 커서 마이너스예요';
    if (idx <= 1) {
      var bestMap = {};
      var cMap = {};
      var labs = [];
      best.breakdown.forEach(function (g) {
        if (!g.paid) return;
        var l = groupShort(best.id, g);
        bestMap[l] = (bestMap[l] || 0) + g.amount;
        if (labs.indexOf(l) < 0) labs.push(l);
      });
      c.breakdown.forEach(function (g) {
        if (!g.paid) return;
        var l = groupShort(c.id, g);
        cMap[l] = (cMap[l] || 0) + g.amount;
        if (labs.indexOf(l) < 0) labs.push(l);
      });
      var gaps = labs.map(function (l) { return { label: l, gap: (bestMap[l] || 0) - (cMap[l] || 0) }; })
        .sort(function (a, b) { return b.gap - a.gap; });
      var posGaps = gaps.filter(function (x) { return x.gap > 0; });
      if (posGaps.length && posGaps[0].gap >= 1000) {
        var g1 = posGaps[0];
        var g2 = (posGaps[1] && posGaps[1].gap >= Math.max(1000, g1.gap * 0.5)) ? posGaps[1] : null;
        if (g1.label === '모든 가맹점') return '가맹점 할인율에서 1위와 갈렸어요';
        return g1.label + (g2 ? '·' + g2.label : '') + '에서 1위와 갈렸어요';
      }
      if (c.annualFee > best.annualFee) return '혜택은 비슷한데 연회비에서 갈렸어요';
      return '1위와 ' + signed(c.net - best.net) + ' 차이예요';
    }
    var paidC = paidGroups(c, true);
    if (!paidC.length) return '이 소비에선 받는 혜택이 없어요';
    if (paidC.length === 1) return groupShort(c.id, paidC[0]) + '에서 월 ' + fmt(paidC[0].amount) + ' 받아요';
    var top = paidC.slice(0, 2);
    var topSum = top[0].amount + top[1].amount;
    return groupShort(c.id, top[0]) + '·' + groupShort(c.id, top[1]) + '에서 월 ' + fmt(topSum) + ' 받아요';
  }

  function renderLedger(result, animateCircle, pulse) {
    var snap = state.snapshot;
    var w = weekMeta();
    var tracked = snap.tracked_overall || {};
    var axis = axisInfo(result);
    renderLegend(axis.mode);

    var ordered = result.sorted.slice();
    if (state.sortMode === 'genrank') {
      ordered.sort(function (a, b) {
        var ta = tracked[a.id];
        var tb = tracked[b.id];
        var ra = ta && ta.rank !== undefined && ta.rank !== null ? ta.rank : 9999;
        var rb = tb && tb.rank !== undefined && tb.rank !== null ? tb.rank : 9999;
        if (ra !== rb) return ra - rb;
        return b.net - a.net;
      });
    }

    var rankMap = {};
    ordered.forEach(function (c, i) { rankMap[c.id] = i + 1; });
    var pulseIds = {};
    if (pulse) {
      ordered.forEach(function (c) {
        if (state.lastRankById[c.id] !== undefined && state.lastRankById[c.id] !== rankMap[c.id]) pulseIds[c.id] = true;
      });
      if (state.lastBestId && state.lastBestId !== result.bestId) pulseIds[result.bestId] = true;
    }
    state.lastRankById = rankMap;

    // 열려 있던 '계산 과정'을 기억한다 — 입력을 바꿔도 펼친 상태 유지
    var openIds = state.openCalcRows || {};
    var prevRows = document.querySelectorAll('#ledger .ledger-row');
    for (var r = 0; r < prevRows.length; r += 1) {
      var rowId = prevRows[r].dataset.cardId;
      var det = prevRows[r].querySelector('details.calc-steps');
      if (det && (det.open || det.classList.contains('is-open'))) openIds[rowId] = true;
      else delete openIds[rowId];
    }
    state.openCalcRows = openIds;

    var html = ordered.map(function (c, idx) {
      var card = c.card;
      var overall = tracked[c.id] || null;
      var badge = singleBadge(c, result);
      var netClass = c.net > 0 ? 'pos' : (c.net < 0 ? 'neg' : '');
      var quip = cardOneLiner(c, result.best, idx, result);
      var rowCls = 'ledger-row' + (c.id === result.bestId ? ' is-best' : '') + (c.id === result.aiTopId ? ' is-aitop' : '') + (pulseIds[c.id] ? ' is-pulsed' : '');

      var groupsHtml = c.breakdown.map(function (g) {
        var gPaid = g.paid;
        var h = '<div class="steps-group">' +
          '<div class="steps-group-head"><span class="lbl">' + esc(g.label) + '</span><span class="amt num">' + (gPaid ? '+ ' + fmt(g.amount) : '0원') + '</span></div>';
        (g.lines || []).forEach(function (line) {
          var sub = lineMath(line);
          if (line.ruleCap !== null && line.ruleCap !== undefined) {
            sub += line.ruleCapApplied
              ? ' · 월 한도 ' + fmt(line.ruleCap) + '에 막혀 ' + fmt(line.rawAmount) + ' → ' + fmt(line.amount)
              : ' · 월 한도 ' + fmt(line.ruleCap) + ' · 계산 ' + fmt(line.rawAmount);
          }
          if (line.perTxCap !== null && line.perTxCap !== undefined) sub += ' · 건당 한도 ' + fmt(line.perTxCap) + '은 반영 안 함(월 합산 기준)';
          h += '<div class="steps-line">' +
            '<span class="lbl">' + esc(line.label) + '</span>' +
            '<span class="amt num">' + (gPaid ? '+ ' + fmt(line.amount) : '0원') + '</span>' +
            '<span class="sub">' + esc(sub) + '</span>' +
            (line.note ? '<span class="sub">' + esc(line.note) + '</span>' : '') +
            '</div>';
        });
        if (g.cap !== null && g.cap !== undefined) {
          h += '<div class="steps-cap">' + (g.capApplied
            ? '월 한도 ' + fmt(g.cap) + '에 막혀 ' + fmt(g.raw) + ' → ' + fmt(g.amount) + '만 받았어요'
            : '월 한도 ' + fmt(g.cap) + ' · 계산 ' + fmt(g.raw) + '은 한도 안이에요') + '</div>';
        }
        if (!gPaid) h += '<div class="steps-cap">전월실적에 못 미쳐서 이 혜택은 0원으로 계산했어요.</div>';
        if (g.note) h += '<p class="steps-note">' + esc(g.note) + '</p>';
        h += '</div>';
        return h;
      }).join('');

      var perfStatus = c.enoughForThreshold ? (c.performanceMet ? (c.monthsCounted === 6 ? '연 6개월만 충족' : '충족') : '미적용') : '미달';
      var perfLine = c.threshold > 0
        ? '<div class="steps-cap"><b>전월실적</b> ' + perfStatus + ' · 기준 ' + fmt(c.threshold) + ' · 실적 잡히는 금액 ' + fmt(c.eligibleSpend) + (c.excludedSpend > 0 ? ' (' + fmt(c.excludedSpend) + '는 제외)' : '') + ' · 혜택 ' + c.monthsCounted + '개월 적용. ' + esc(card.performance.note || '') + '</div>'
        : '<div class="steps-cap"><b>전월실적</b> 조건 없어요. ' + esc(card.performance.note || '') + '</div>';

      var feeNote = '';
      if (card.annual_fee_note || (card.annual_fee_options && card.annual_fee_options.length)) {
        var feeText = '연회비는 ' + (card.annual_fee_note || '');
        if (card.annual_fee_options && card.annual_fee_options.length > 1) {
          feeText += ' 선택지: ' + card.annual_fee_options.map(function (o) { return o.label + ' ' + fmt(o.amount); }).join(' / ');
        }
        if (card.annual_fee_basis) feeText += ' · ' + card.annual_fee_basis;
        feeText = feeText.replace(/\s*—\s*/g, ' · ');
        feeNote = '<p class="steps-note">' + esc(feeText) + '</p>';
      }

      var sourceLinks = (overall && overall.slug
        ? '<div class="source-row"><a class="inline-link" href="' + esc(localCardUrl(overall.slug)) + '">‘' + esc(card.name) + '’ 카드별 페이지 보기</a></div>'
        : '') + (card.sources || []).map(function (s) {
        return '<div class="source-row"><a class="source-link" href="' + esc(s.url) + '" target="_blank" rel="noopener">' + esc(s.label) + ' ↗</a> <span class="src-date">확인 ' + esc(s.checked_at) + '</span></div>';
      }).join('');

      var rankText = overall
        ? 'GenRank ' + w.label + ' 종합 ' + overall.rank + '위'
        : 'GenRank 순위 밖';
      var infoLinkHref = overall && overall.slug ? genrankEntityUrl(overall.slug) : genrankCategoryUrl();
      var isOpen = !!openIds[c.id];

      var row = '<article class="' + rowCls + '"' +
        ' data-card-id="' + esc(c.id) + '" data-rank="' + (idx + 1) + '" data-net="' + c.net + '" data-annual-benefit="' + c.annualBenefit + '"' +
        ' data-annual-fee="' + c.annualFee + '" data-monthly-benefit="' + c.monthlyBenefit + '" data-months="' + c.monthsCounted + '">' +
        '<div class="ledger-main">' +
          '<div class="ledger-rank">' +
            '<span class="rank-num num">' + (idx + 1) + '</span>' +
            (c.id === result.bestId
              ? '<svg class="pencil-circle" viewBox="0 0 40 40" aria-hidden="true" focusable="false">' +
                  '<path pathLength="1" d="M20 5.5 C31 4.6 36.6 12.4 35.4 21 C34.2 30.6 27 35.4 17.8 34.6 C8.6 33.8 4.4 27.2 5.4 18.2 C6.4 9.4 14.4 4.8 22 5.6 C26 6 29 7.4 31.2 9.4"></path>' +
                '</svg>'
              : '') +
          '</div>' +
          '<div class="ledger-info">' +
            '<a class="ledger-card-link" href="' + esc(infoLinkHref) + '" target="_blank" rel="noopener">' +
              '<div class="ledger-name">' + esc(card.name) + '</div>' +
            '</a>' +
            '<div class="ledger-meta num">' + esc(card.issuer) + ' · ' + esc(card.kind) + ' · ' + esc(rankText) +
              ' <a class="row-genrank-link" href="' + esc(infoLinkHref) + '" target="_blank" rel="noopener" aria-label="' + esc(card.name + ' ' + rankText + ' GenRank 원문 열기') + '"><span class="row-genrank-chip">GenRank ↗</span></a>' +
            '</div>' +
            (badge ? '<div class="ledger-badges">' + badge + '</div>' : '') +
          '</div>' +
          '<div class="ledger-net-box">' +
            '<div class="ledger-net num ' + netClass + '">' + signed(c.net) + '</div>' +
          '</div>' +
        '</div>' +
        '<p class="ledger-quip">' + esc(quip) + '</p>' +
        barHtml(c, axis) +
        '<div class="ledger-parts num">' +
          '<span><b>연간 혜택</b>' + fmt(c.annualBenefit) + '</span>' +
          '<span><span class="part-sep" aria-hidden="true">·</span><b>연회비</b>' + fmt(c.annualFee) + '</span>' +
          '<span><span class="part-sep" aria-hidden="true">·</span><b>월 혜택</b>' + fmt(c.monthlyBenefit) + '</span>' +
          '<span><span class="part-sep" aria-hidden="true">·</span><b>적용 개월</b>' + c.monthsCounted + '개월</span>' +
        '</div>' +
        '<details class="calc-steps acc-details' + (isOpen ? ' is-ready is-open" open' : '"') + '>' +
          '<summary class="acc-summary">계산 과정: 월 혜택 ' + fmt(c.monthlyBenefit) + ' × ' + c.monthsCounted + '개월 − 연회비 ' + fmt(c.annualFee) + ' = ' + signed(c.net) + ' <span class="chev" aria-hidden="true">▾</span></summary>' +
          '<div class="acc"><div class="acc-inner steps-body">' +
            (groupsHtml || '<p class="steps-note">계산에 반영된 혜택 항목이 없어요.</p>') +
            perfLine +
            feeNote +
            '<div class="steps-total"><span>연간 혜택 ' + fmt(c.annualBenefit) + ' − 연회비 ' + fmt(c.annualFee) + '</span><span class="amt num">' + signed(c.net) + '</span></div>' +
            '<div class="steps-sources">' + sourceLinks + '</div>' +
          '</div></div>' +
        '</details>' +
      '</article>';
      if (idx === 4) row = '<div class="fold fold-mid" aria-hidden="true"></div>' + row;
      return row;
    }).join('');
    $('ledger').innerHTML = html;
    markDetailsReady();

    // 1위가 바뀐 순간에만 연필 동그라미 드로잉 (첫 렌더·입력 변경 시 재생 안 함)
    if (animateCircle && !prefersReduced()) {
      var circle = document.querySelector('#ledger .ledger-row.is-best .pencil-circle');
      if (circle) {
        circle.classList.remove('is-drawing');
        void circle.getBoundingClientRect();
        circle.classList.add('is-drawing');
        clearTimeout(circleTimer);
        circleTimer = setTimeout(function () { circle.classList.remove('is-drawing'); }, 560);
      }
    }
  }

  // 발급 전 체크리스트 3 — 1위 카드 약관에서 사용자가 직접 확인할 항목
  function manwonText(n) {
    var v = roundWon(n);
    if (v >= 10000 && v % 10000 === 0) return (v / 10000) + '만 원';
    return fmt(v);
  }
  function monthlyCapInfo(result) {
    var sum = 0, has = false;
    (result.breakdown || []).forEach(function (g) {
      if (g.cap !== null && g.cap !== undefined) { has = true; sum += Number(g.cap) || 0; }
    });
    if (!has) {
      (result.breakdown || []).forEach(function (g) {
        (g.lines || []).forEach(function (line) {
          if (line.ruleCap !== null && line.ruleCap !== undefined) { has = true; sum += Number(line.ruleCap) || 0; }
        });
      });
    }
    return { has: has, sum: sum };
  }
  function precheckItems(result) {
    var card = result.best.card;
    var srcs = card.sources || [];
    var officialUrl = (srcs[0] && srcs[0].url) || '';
    var perf = card.performance || {};
    var threshold = Number(perf.threshold || 0);
    var item1 = threshold > 0
      ? '전월실적 ' + manwonText(threshold) + '·제외 항목 확인'
      : '전월실적 조건 없음 확인';
    var opts = card.annual_fee_options || [];
    var dom = null, ovs = null;
    opts.forEach(function (o) {
      if (!dom && /국내/.test(o.label) && !/해외/.test(o.label)) dom = o;
      if (!ovs && /해외|국내외/.test(o.label)) ovs = o;
    });
    var fee = Number(card.annual_fee || 0);
    var item2;
    if (fee === 0 && !opts.length) {
      item2 = '연회비 0원 확인';
    } else if (dom && ovs && Number(dom.amount) !== Number(ovs.amount)) {
      item2 = '국내/해외 연회비 선택 확인 · 국내 ' + fmt(dom.amount) + ' / 해외 ' + fmt(ovs.amount);
    } else {
      var amt = dom ? dom.amount : (ovs ? ovs.amount : (opts[0] ? opts[0].amount : fee));
      item2 = '국내/해외 연회비 선택 확인 · ' + fmt(amt);
    }
    var cap = monthlyCapInfo(result.best);
    var item3 = cap.has && cap.sum > 0
      ? '월 통합 할인 한도 확인 · 월 최대 ' + fmt(cap.sum)
      : '월 통합 할인 한도 없음 확인';
    return [
      { key: 'perf', text: item1, url: officialUrl, linkLabel: '공식 약관에서 확인' },
      { key: 'fee', text: item2, url: officialUrl, linkLabel: '공식 약관에서 확인' },
      { key: 'cap', text: item3, url: officialUrl, linkLabel: '공식 약관에서 확인' }
    ];
  }
  function renderChecklist(result) {
    var box = $('precheck');
    if (!box || !result || !result.best) return;
    var best = result.best;
    box.setAttribute('data-card-id', best.id);
    var title = $('precheck-title');
    if (title) title.textContent = best.card.name + ' 발급 전 체크리스트 3';
    var list = $('precheck-list');
    if (!list) return;
    var saved = state.precheck[best.id] || {};
    list.innerHTML = precheckItems(result).map(function (it) {
      var on = !!saved[it.key];
      return '<li class="precheck-row"><label class="precheck-item">' +
        '<input class="sr-only precheck-input" type="checkbox" data-precheck-key="' + esc(it.key) + '"' + (on ? ' checked' : '') + '>' +
        '<span class="precheck-box" aria-hidden="true"><svg viewBox="0 0 16 16" focusable="false"><path d="M2.5 8.5 L6.5 12.2 L13.6 4.2" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"></path></svg></span>' +
        '<span class="precheck-text">' + esc(it.text) + '</span>' +
        '</label>' +
        (it.url ? '<a class="precheck-link" href="' + esc(it.url) + '" target="_blank" rel="noopener">' + esc(it.linkLabel) + ' ↗</a>' : '') +
        '</li>';
    }).join('');
    var off = $('precheck-official');
    if (off) {
      var firstUrl = (precheckItems(result)[0] || {}).url || '';
      var issuer = best.card.issuer || '카드사';
      off.innerHTML = firstUrl ? '<a id="precheck-official-link" class="precheck-official-btn" href="' + esc(firstUrl) + '" target="_blank" rel="noopener">' + esc(issuer) + ' 공식 페이지에서 발급 전 확인하기 ↗</a> <span class="precheck-official-note">카드사 공식 · 제휴 링크 아님 · 수수료 0원</span>' : '';
    }
    renderPrecheckStatus(best.id);
  }
  function renderPrecheckStatus(cardId) {
    var st = $('precheck-status');
    if (!st) return;
    var saved = state.precheck[cardId] || {};
    var n = ['perf', 'fee', 'cap'].filter(function (k) { return !!saved[k]; }).length;
    st.textContent = n >= 3
      ? '발급 전 확인 3/3 완료 · 이 소비 링크를 복사해 두면 다음 주에 그대로 다시 열 수 있어요.'
      : '발급 전 확인 ' + n + '/3 · 각 줄의 ‘공식 약관에서 확인’을 눌러 카드사 페이지에서 확인하세요.';
    st.setAttribute('data-count', String(n));
  }
  function bindPrecheck() {
    var box = $('precheck');
    if (!box) return;
    box.addEventListener('change', function (ev) {
      var inp = ev.target && ev.target.closest ? ev.target.closest('.precheck-input') : null;
      if (!inp) return;
      var cardId = box.getAttribute('data-card-id') || '';
      var key = inp.getAttribute('data-precheck-key') || '';
      if (!cardId || !key) return;
      if (!state.precheck[cardId]) state.precheck[cardId] = {};
      state.precheck[cardId][key] = !!inp.checked;
      storeSet(LS_PRECHECK, state.precheck);
      renderPrecheckStatus(cardId);
    });
  }

  // ── D12: 입력창 위 1줄 재방문 훅 — 다음 측정(일요일) + 지난주 대비 순위 변동 + .ics + 지난주와 달라진 점 ──
  function trackedWeekChanges() {
    var w = weekMeta();
    var series = (state.snapshot && state.snapshot.history && state.snapshot.history.series) || [];
    var rulesCards = (state.rules && state.rules.cards) || [];
    var out = [];
    series.forEach(function (s) {
      var mine = false;
      for (var i = 0; i < rulesCards.length; i += 1) if (sameName(rulesCards[i].name, s.name)) mine = true;
      if (!mine) return;
      var pts = s.points || [];
      var a = null, b = null;
      for (var j = 0; j < pts.length; j += 1) {
        if (pts[j].week_start === w.prev) a = pts[j];
        if (pts[j].week_start === w.start) b = pts[j];
      }
      if (a && b && a.rank !== b.rank) out.push({ name: s.name, from: a.rank, to: b.rank, delta: a.rank - b.rank });
    });
    out.sort(function (x, y) { return Math.abs(y.delta) - Math.abs(x.delta); });
    return out;
  }
  function renderMeasureStrip() {
    var w = weekMeta();
    if (!w.start) return;
    var next = isoAddDays(w.start, 7);
    var nextTxt = '';
    if (next) {
      var wd = ['일', '월', '화', '수', '목', '금', '토'][new Date(next + 'T00:00:00+09:00').getDay()];
      nextTxt = next.slice(5) + '(' + wd + ')';
    }
    var ch = trackedWeekChanges();
    var mt = $('measure-text');
    if (mt) {
      var chTxt = ch.length
        ? '지난주(' + w.prev.slice(5) + ') 대비 추적 8장 중 ' + ch.length + '장 순위 변동 — ' + ch.slice(0, 2).map(function (x) { return x.name + ' ' + x.from + '→' + x.to + '위 ' + (x.delta > 0 ? '▲' + x.delta : '▼' + Math.abs(x.delta)); }).join(' · ')
        : '지난주(' + w.prev.slice(5) + ') 대비 추적 8장 순위 변동 없음';
      mt.innerHTML = '다음 측정 <b id="measure-date" class="num">' + esc(nextTxt) + '</b> — ' + esc(chTxt) + ' · 새 스냅샷이 오면 실적 방심 위험 지수도 다시 계산';
    }
    var ics = $('measure-ics');
    if (ics) { ics.setAttribute('href', 'revisit.ics'); ics.setAttribute('download', 'first-card-calc-weekly.ics'); }
    var chg = $('measure-change');
    if (chg && w.prev) {
      chg.setAttribute('href', '?seen=' + encodeURIComponent(w.prev));
      if (ch.length) chg.textContent = '지난주와 달라진 점 ' + ch.length + '장';
    }
  }

  // ── D8 ①: 접힌 <details> 밖에 하위 페이지 링크 4개를 바로 보이게 (검색·크롤러에도 노출) ──
  function renderPagesStrip() {
    var nav = $('pages-strip');
    if (!nav) return;
    var snap = state.snapshot;
    var tracked = snap.tracked_overall || {};
    var fq = findFirstQuestion();
    var picks = [];
    ['nh-bareun-flex', 'shinhan-mr-life'].forEach(function (cid) {
      var t = tracked[cid];
      var card = null;
      (state.rules.cards || []).forEach(function (c) { if (c.id === cid) card = c; });
      if (t && t.slug && card) picks.push('<a class="pages-strip-link" href="' + esc(localCardUrl(t.slug)) + '">' + esc(card.name) + '</a>');
    });
    if (fq) picks.push('<a class="pages-strip-link" href="' + esc(localQuestionUrl(fq.slug)) + '">‘' + esc(fq.text) + '’ 질문</a>');
    picks.push('<a class="pages-strip-link" href="' + esc(localCategoryUrl()) + '">신용카드 종합 순위</a>');
    nav.innerHTML = '<span class="pages-strip-label">바로 가는 하위 페이지</span>' + picks.join('');
  }

  function renderPagesNav() {
    var nav = $('pages-nav');
    if (!nav) return;
    var snap = state.snapshot;
    var tracked = snap.tracked_overall || {};
    var cardsHtml = (state.rules.cards || []).map(function (c) {
      var t = tracked[c.id];
      return t && t.slug ? '<li><a href="' + esc(localCardUrl(t.slug)) + '">' + esc(c.name) + '</a></li>' : '';
    }).join('');
    var qHtml = (snap.questions || []).map(function (q) {
      return '<li><a href="' + esc(localQuestionUrl(q.slug)) + '">' + esc(q.text) + '</a></li>';
    }).join('');
    nav.innerHTML =
      '<details class="pages-details"><summary>카드별·질문별 페이지 17개 보기 <span class="chev" aria-hidden="true">▾</span></summary>' +
      '<div class="pages-details-body">' +
        '<p class="pages-nav-title">카드별 페이지 · 질문별 페이지</p>' +
        '<ul class="pages-list">' + cardsHtml + '</ul>' +
        '<ul class="pages-list">' + qHtml + '</ul>' +
        '<p class="pages-nav-note"><a href="' + esc(localCategoryUrl()) + '">GenRank 2026-52 신용카드 종합 순위 페이지</a> · <a href="' + esc(genrankCategoryUrl()) + '" target="_blank" rel="noopener">GenRank.com 카테고리 ↗</a></p>' +
      '</div></details>';
  }

  function renderNextWeek() {
    var snap = state.snapshot;
    var w = weekMeta();
    var movers = snap.movers || [];
    var slugByName = {};
    (snap.rankings_top || []).forEach(function (r) { if (r && r.name && r.slug) slugByName[r.name] = r.slug; });
    $('movers').innerHTML = movers.map(function (m) {
      var sl = slugByName[m.name];
      var nm = sl
        ? '<a class="mover-link" href="' + esc(genrankEntityUrl(sl)) + '" target="_blank" rel="noopener">' + esc(m.name) + ' ↗</a>'
        : '<span class="mover-name">' + esc(m.name) + '</span>';
      return '<li class="mover-item">' + nm + ' <span class="rank num">' + m.previous_rank + '→' + m.rank + '</span> <span class="' + (m.delta > 0 ? 'up' : 'down') + ' num">' + (m.delta > 0 ? '▲' + m.delta : '▼' + Math.abs(m.delta)) + '</span></li>';
    }).join('') || '<li class="mover-item">이번 주 순위 변동이 없어요.</li>';

    var lastWeek = storeGet(LS_WEEK, null);
    var banner = $('new-week-banner');
    if (lastWeek && w.start && lastWeek !== w.start) {
      banner.hidden = false;
      banner.textContent = '새 측정 주 ' + w.label + ' (' + w.start + ')가 나왔어요! 지난 방문(' + lastWeek + ') 이후 순위 변동 ' + movers.length + '건 · 저장해 둔 내 소비로 다시 계산했어요.';
    } else {
      banner.hidden = true;
      banner.textContent = '';
    }
    if (w.start) storeSet(LS_WEEK, w.start);

    var note = $('saved-note');
    note.textContent = state.savedLoaded
      ? '지난 방문에서 저장한 소비와 전월실적을 이 브라우저(localStorage)에서 불러왔어요. 서버로 보내지 않아요. 주소창 링크(?spend=…&perf=…)를 저장하거나 ‘이 소비 링크 복사’로 공유하면 다른 기기에서도 같은 소비로 계산돼요. 새 측정 주가 나오면 순위 변동도 알려 드려요.'
      : '입력한 소비와 전월실적은 이 브라우저(localStorage)에만 저장돼요. 서버로 보내지 않아요. 주소창 링크(?spend=…&perf=…)를 북마크하거나 공유하면 다른 기기에서도 같은 소비로 계산돼요.';
  }

  // ── 다음 주에 다시 보기: 마지막으로 본 측정 주와의 순위 비교 + .ics 주간 알림 ──
  function isoAddDays(iso, days) {
    try {
      var d = new Date(iso + 'T00:00:00+09:00');
      d.setDate(d.getDate() + days);
      var y = d.getFullYear(), m = String(d.getMonth() + 1).padStart(2, '0'), day = String(d.getDate()).padStart(2, '0');
      return y + '-' + m + '-' + day;
    } catch (e) { return ''; }
  }
  function weekCompareHtml(seenStart, curStart, label) {
    var snap = state.snapshot;
    var series = (snap.history && snap.history.series) || [];
    var changes = [];
    series.forEach(function (s) {
      var pts = s.points || [];
      var a = null, b = null;
      for (var i = 0; i < pts.length; i += 1) {
        if (pts[i].week_start === seenStart && pts[i].rank !== undefined) a = pts[i];
        if (pts[i].week_start === curStart && pts[i].rank !== undefined) b = pts[i];
      }
      if (!a && !b && pts.length) b = pts[pts.length - 1];
      if (a && b && a.rank !== b.rank) {
        var up = b.rank < a.rank;
        changes.push('<span class="revisit-move">' + esc(s.name) + ' <span class="num">' + a.rank + '→' + b.rank + '위</span> <span class="' + (up ? 'up' : 'down') + ' num">' + (up ? '▲' + (a.rank - b.rank) : '▼' + (b.rank - a.rank)) + '</span></span>');
      }
    });
    var head = '지난번 ' + esc(seenStart) + ' → 이번 주 ' + esc(label) + ' (' + esc(curStart) + '): ';
    if (!changes.length) return head + '추적 8장의 종합 순위 변동이 없어요.';
    return head + '바뀐 카드 ' + changes.length + '장 · ' + changes.slice(0, 4).join(' · ') + '.';
  }
  function renderRevisit(result) {
    var w = weekMeta();
    if (!w.start) return;
    var next = isoAddDays(w.start, 7);
    var nextEl = $('revisit-next');
    if (nextEl && next) {
      var wd = ['일', '월', '화', '수', '목', '금', '토'][new Date(next + 'T00:00:00+09:00').getDay()];
      nextEl.textContent = next + '(' + wd + ') 일요일 측정';
    }
    var seenWeek = state.seenParam || state.prevSeen;
    var cmp = $('revisit-compare');
    if (cmp) {
      var historyWeeks = (state.snapshot.history && state.snapshot.history.weeks) || [];
      if (seenWeek && seenWeek !== w.start && historyWeeks.indexOf(seenWeek) >= 0) {
        cmp.innerHTML = weekCompareHtml(seenWeek, w.start, w.label);
      } else if (state.prevSeen && state.prevSeen === w.start) {
        cmp.textContent = '지난 방문(' + w.start + ')과 같은 측정 주예요. 다음 측정 주 ' + (next || '다음 주') + '에 1위가 바뀌었는지 알려 드려요.';
      } else {
        cmp.textContent = '이번 주를 처음 봤어요. 다음 측정 주 ' + (next || '다음 주') + '에 지난주와 바뀐 1위를 보여 드릴게요.';
      }
    }
    var seenLink = $('revisit-seen-link');
    if (seenLink && w.prev) {
      seenLink.href = '?seen=' + encodeURIComponent(w.prev);
      seenLink.textContent = '지난주(' + w.prev + ')와 비교해 보기';
    }
    var ics = $('ics-link');
    if (ics) ics.setAttribute('download', 'first-card-calc-weekly.ics');
  }

  function renderSticky(result) {
    var best = result.best;
    var word, cls;
    if (Number(best.threshold || 0) <= 0) { word = '무실적'; cls = ' stamp-even'; }
    else if (best.enoughForThreshold && best.monthsCounted > 0) { word = '통과'; cls = ''; }
    else { word = '미달'; cls = ''; }
    $('sticky-card').textContent = best.card.name;
    $('sticky-net').textContent = signed(best.net);
    var ss = $('sticky-stamp');
    ss.textContent = word;
    ss.className = 'sticky-stamp' + cls;
    var bar = $('sticky-result');
    bar.setAttribute('aria-label', '판정서로 이동. 내 소비 1년 순혜택 1위 ' + best.card.name + ' ' + signed(best.net) + ', 전월 실적 ' + word);
    updateStickyVisibility();
  }

  // ─────────────────────────── 모션 트리거(값이 바뀐 순간에만) ───────────────────────────
  function triggerMotion(result, first, bestChanged) {
    if (first) return; // 첫 로드: 선렌더 그대로, 모션 없음
    if (bestChanged) { playStamp(); playUnderline(); }
  }
  function playStamp() {
    var el = $('cliff-stamp');
    if (!el) return;
    el.classList.remove('is-stamping');
    if (prefersReduced()) return;
    void el.offsetWidth;
    el.classList.add('is-stamping');
    clearTimeout(stampTimer);
    stampTimer = setTimeout(function () { el.classList.remove('is-stamping'); }, 340);
  }
  function playUnderline() {
    var u = $('best-underline');
    if (!u) return;
    u.classList.remove('is-drawing');
    if (prefersReduced()) return;
    void u.offsetWidth;
    u.classList.add('is-drawing');
    clearTimeout(underTimer);
    underTimer = setTimeout(function () { u.classList.remove('is-drawing'); }, 760);
  }
  function scheduleLiveSummary(result, dur) {
    clearTimeout(liveTimer);
    liveTimer = setTimeout(function () {
      var best = result.best;
      var ai = result.aiTop;
      var lctx = cliffContext(result);
      var ltxt = '내 소비 기준 1년 순혜택 1위 ' + best.card.name + ' ' + signed(best.net) + '.';
      if (lctx) ltxt += ' 전월 실적 절벽 ' + lctx.card.name + ' — 이번 달 ' + fmt(lctx.total) + '이면 ' + (lctx.threshold > 0 ? (lctx.met ? '다음 달 혜택 ' + fmt(lctx.at.monthlyBenefit) : '다음 달 혜택 0원') : '다음 달 혜택 ' + fmt(lctx.at.monthlyBenefit)) + '.';
      $('live-summary').textContent = ltxt;
    }, (dur || 0) + 40);
  }

  function renderStatic() {
    var rules = state.rules;
    var meta = rules.meta || {};
    $('rules-basis').textContent = '카드 혜택 기준일 ' + meta.basis_date + ' · 카드사 공식 상품 페이지에서 직접 확인했어요 · 실제 발급 전 카드사 공식 약관을 확인해 주세요.';
    $('basis-disclaimer').textContent = meta.disclaimer || '';
    $('assumption-list').innerHTML = (meta.assumption_notes || []).map(function (n) { return '<li>' + esc(n) + '</li>'; }).join('');
    $('source-list').innerHTML = rules.cards.map(function (card) {
      var links = (card.sources || []).map(function (s) {
        return '<div class="source-row"><a class="source-link" href="' + esc(s.url) + '" target="_blank" rel="noopener">' + esc(s.label) + ' ↗</a> <span class="src-date">확인 ' + esc(s.checked_at) + '</span></div>';
      }).join('');
      return '<div class="source-item" data-source-card="' + esc(card.id) + '"><b>' + esc(card.name) + '</b>' + links + '</div>';
    }).join('');
    var btn = $('open-docs');
    if (btn) btn.textContent = '출처·근거 보기';
    var vline = $('verify-line');
    if (vline) {
      var w = weekMeta();
      vline.textContent = '데이터: GenRank.com ' + (w.label || '') + ' 스냅샷 · 카드사 공식 상품 페이지 확인 ' + (meta.basis_date || '');
    }
    if (state.snapshot && state.snapshot.week) setIssueWeek();
  }

  // ─────────────────────────── 최신화/상태 ───────────────────────────
  function isStaleSnapshot(snap) {
    try {
      var w = snap.week.week_start;
      if (!w) return false;
      var start = new Date(w + 'T00:00:00+09:00').getTime();
      var now = Date.now();
      return (now - start) > 9 * 24 * 3600 * 1000;
    } catch (e) { return false; }
  }

  function refresh() {
    if (state.refreshing) return Promise.resolve();
    state.refreshing = true;
    var slowTimer = window.setTimeout(function () {
      if (state.refreshing) setBanner('loading', '최신 측정 주를 불러오는 중… (응답이 느려요. 지금 화면 숫자는 이번 주 스냅샷 기준이에요)', false);
    }, 1200);
    var url = SNAP_URL + '?ts=' + Date.now();
    return window.fetch(url, { cache: 'no-store' })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      })
      .then(function (snap) {
        if (!snap || !snap.week || !Array.isArray(snap.rankings_top)) throw new Error('스냅샷 형식 오류');
        var prevStart = state.snapshot && state.snapshot.week ? state.snapshot.week.week_start : null;
        var changed = prevStart && snap.week.week_start !== prevStart;
        state.snapshot = snap;
        state.fatalMode = false;
        hideBanner();
        if (changed) {
          setBanner('ok', '새 측정 주 ' + snap.week.week_label + ' (' + snap.week.week_start + ') 반영했어요.', false);
        } else if (isStaleSnapshot(snap)) {
          state.mock = 'stale';
          setBanner('stale', '(' + snap.week.week_label + ' · ' + snap.week.week_start + ') 기준으로 표시 중 · 새 측정 주가 아직 올라오지 않았어요.', true);
        }
        renderAll();
      })
      .catch(function (err) {
        state.mock = 'error';
        var w = weekMeta();
        var reason = err && err.message ? String(err.message).replace(/[<>]/g, '') : 'network';
        var msg = state.snapshot
          ? '최신 데이터를 불러오지 못했어요(API 오류: ' + reason + '). 이번 주 스냅샷(' + w.label + ' · ' + w.start + ')으로 계산합니다.'
          : '최신 데이터를 불러오지 못했어요. 저장된 스냅샷도 없어 계산할 수 없어요.';
        setBanner('error', msg, true);
        if (!state.snapshot) showFatal(); else renderAll();
      })
      .then(function () {
        window.clearTimeout(slowTimer);
        state.refreshing = false;
      });
  }

  function onRetry() {
    state.mock = null;
    state.emptyMode = false;
    if (state.snapshot && state.rules) {
      state.fatalMode = false;
      hideBanner();
      renderAll();
    }
    refresh();
  }

  // ─────────────────────────── 영수증 결과 PNG 저장 ───────────────────────────
  function saveReceiptPng() {
    var result = window.__FCC_LAST_RESULT__;
    var btn = $('save-png');
    if (!result || !result.best) return;
    var origLabel = '영수증 결과 한 장 저장(PNG)';
    var done = function () {
      if (!btn) return;
      btn.textContent = '영수증 이미지를 저장했어요';
      clearTimeout(saveTimer);
      saveTimer = setTimeout(function () { if (btn) btn.textContent = origLabel; }, 1800);
    };
    try {
      var best = result.best;
      var ai = result.aiTop;
      var w = weekMeta();
      var snap = state.snapshot || {};
      var aiOverall = ((snap.tracked_overall || {})[ai.id]) || { rank: 1 };
      var word = verdictWord(result.verdict);
      var W = 1080, H = 1520;
      var canvas = document.createElement('canvas');
      canvas.width = W; canvas.height = H;
      var ctx = canvas.getContext('2d');
      if (!ctx) { return; }
      var ink = '#1F1B16', ink2 = '#3B342B', ink3 = '#4C4438', sheet = '#F8F5EE', paper = '#F4EFE6', rule = '#D8CFBE', stamp = '#B3261E';
      var sans = '"Noto Sans KR", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif';
      var mono = '"SF Mono", "JetBrains Mono", "Roboto Mono", ui-monospace, Menlo, Consolas, monospace';
      function label(text, x, y, size, weight, color, align) {
        ctx.font = (weight || 400) + ' ' + size + 'px ' + sans;
        ctx.fillStyle = color || ink;
        ctx.textAlign = align || 'left';
        ctx.textBaseline = 'alphabetic';
        ctx.fillText(String(text), x, y);
      }
      function wrap(text, x, y, maxW, lineH, size, weight, color) {
        ctx.font = (weight || 400) + ' ' + size + 'px ' + sans;
        ctx.fillStyle = color || ink;
        ctx.textAlign = 'left';
        var words = String(text).split(' ');
        var line = '';
        var cy = y;
        words.forEach(function (wd) {
          var test = line ? line + ' ' + wd : wd;
          if (ctx.measureText(test).width > maxW && line) { ctx.fillText(line, x, cy); cy += lineH; line = wd; }
          else line = test;
        });
        if (line) { ctx.fillText(line, x, cy); cy += lineH; }
        return cy;
      }
      ctx.fillStyle = paper; ctx.fillRect(0, 0, W, H);
      ctx.fillStyle = sheet; ctx.fillRect(36, 36, W - 72, H - 72);
      ctx.strokeStyle = rule; ctx.lineWidth = 2; ctx.strokeRect(36, 36, W - 72, H - 72);
      label('첫 카드 손익계산서', 84, 96, 30, 800, ink);
      ctx.font = '400 22px ' + mono; ctx.fillStyle = ink3; ctx.textAlign = 'right';
      ctx.fillText('NO. 2026-52-1220', W - 84, 96);
      ctx.strokeStyle = ink; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(84, 118); ctx.lineTo(W - 84, 118); ctx.stroke();
      label('내 소비 1년 순혜택 1위, 전월 실적 절벽까지', 84, 178, 44, 800, ink);
      label('측정 주 ' + w.label + ' (' + w.start + ') · 출처: GenRank.com', 84, 218, 22, 400, ink3);

      ctx.fillStyle = sheet; ctx.fillRect(84, 248, W - 168, 340);
      ctx.strokeStyle = ink; ctx.lineWidth = 4; ctx.strokeRect(84, 248, W - 168, 340);
      label('내 소비 기준 1년 순혜택 1위', 112, 296, 24, 700, ink2);
      label(best.card.name, 112, 352, 46, 800, ink);
      label(signed(best.net), 112, 462, 92, 800, best.net < 0 ? stamp : ink);
      label('연간 혜택 ' + fmt(best.annualBenefit) + ' − 연회비 ' + fmt(best.annualFee), 112, 512, 24, 400, ink3);
      wrap($('best-reason') ? $('best-reason').textContent : '', 112, 556, W - 224, 30, 24, 500, ink2);

      var ctxCliff = cliffContext(result);
      var stampWord = '절벽';
      if (ctxCliff) {
        label('전월 실적 절벽 시뮬레이터 · ' + ctxCliff.card.name, 84, 648, 24, 700, ink3);
        wrap($('cliff-verdict') ? $('cliff-verdict').textContent : '', 84, 700, 700, 34, 30, 800, ink);
        label('이번 달 ' + fmt(ctxCliff.total) + ' · 다음 달 혜택 ' + ($('cliff-monthly') ? $('cliff-monthly').textContent : '') + ' · 1년 ' + ($('cliff-annual') ? $('cliff-annual').textContent : ''), 84, 800, 24, 500, ink2);
        stampWord = ctxCliff.met ? '통과' : '절벽';
      }
      ctx.save();
      ctx.translate(W - 190, 676);
      ctx.rotate(-9 * Math.PI / 180);
      ctx.strokeStyle = stamp; ctx.lineWidth = 6; ctx.globalAlpha = .88;
      ctx.beginPath(); ctx.arc(0, 0, 78, 0, Math.PI * 2); ctx.stroke();
      ctx.lineWidth = 2; ctx.globalAlpha = .55;
      ctx.beginPath(); ctx.arc(0, 0, 66, 0, Math.PI * 2); ctx.stroke();
      ctx.globalAlpha = .88;
      label(stampWord, 0, 16, 44, 800, stamp, 'center');
      ctx.restore();

      ctx.strokeStyle = rule; ctx.lineWidth = 2; ctx.setLineDash([6, 8]);
      ctx.beginPath(); ctx.moveTo(84, 860); ctx.lineTo(W - 84, 860); ctx.stroke();
      ctx.setLineDash([]);
      label('내 소비 순혜택 순위', 84, 912, 28, 800, ink);
      var top = result.sorted.slice(0, 3);
      var maxNet = Math.max(1, top.length ? Math.abs(top[0].net) : 1);
      top.forEach(function (c, i) {
        var y = 970 + i * 84;
        label(String(i + 1), 84, y, 26, 700, ink2);
        label(c.card.name, 126, y, 30, 700, ink);
        label(signed(c.net), W - 84, y, 34, 800, c.net < 0 ? stamp : ink, 'right');
        ctx.fillStyle = '#E7E0D2'; ctx.fillRect(126, y + 15, W - 210, 10);
        ctx.fillStyle = c.net < 0 ? stamp : ink;
        ctx.fillRect(126, y + 16, Math.max(2, (W - 210) * Math.min(1, Math.abs(c.net) / maxNet)), 8);
        label(cardOneLiner(c, result.best, i, result), 126, y + 48, 21, 400, ink3);
      });

      ctx.strokeStyle = ink; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(84, 1240); ctx.lineTo(W - 84, 1240); ctx.stroke();
      label('약관 2026-12-20 기준 · 실제 발급 전 카드사 확인 필요', 84, 1290, 23, 700, ink2);
      label('발급 링크·수수료 없음 · 내 브라우저 안에서만 계산(서버 전송 없음)', 84, 1330, 22, 400, ink2);
      label('금융 조언·광고 아님 · 출처: 카드사 공식 약관 8장 · GenRank.com', 84, 1370, 22, 400, ink3);
      ctx.font = '400 20px ' + mono; ctx.fillStyle = ink3; ctx.textAlign = 'left';
      ctx.fillText('jinrov41-spec.github.io/first-card-calc', 84, 1420);

      canvas.toBlob(function (blob) {
        if (!blob) return;
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = '첫카드-손익계산서-2026-52.png';
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
        done();
      }, 'image/png');
    } catch (e) { done(); }
  }

  // ─────────────────────────── D13/D14: AI 순위 vs 내 소비 순위 교차표 카드 PNG 저장 (Canvas, 외부 라이브러리 0) ───────────────────────────
  function todayIso() {
    try {
      var d = new Date();
      var m = String(d.getMonth() + 1); if (m.length < 2) m = '0' + m;
      var day = String(d.getDate()); if (day.length < 2) day = '0' + day;
      return d.getFullYear() + '-' + m + '-' + day;
    } catch (e) { return ''; }
  }
  function saveShareCardPng() {
    var il = window.__FCC_ILLUSION__;
    var btn = $('save-share-card');
    if (!il || !il.shock) return;
    var origLabel = '결과 카드 저장 (PNG)';
    var done = function () {
      if (!btn) return;
      btn.textContent = '결과 카드를 저장했어요';
      clearTimeout(saveTimer);
      saveTimer = setTimeout(function () { if (btn) btn.textContent = origLabel; }, 1800);
    };
    try {
      var w = weekMeta();
      var s = il.shock;
      var rev = il.reversal;
      var W = 1080, H = 1350;
      var canvas = document.createElement('canvas');
      canvas.width = W; canvas.height = H;
      var ctx = canvas.getContext('2d');
      if (!ctx) { return; }
      var ink = '#1F1B16', ink2 = '#3B342B', ink3 = '#4C4438', sheet = '#F8F5EE', paper = '#F4EFE6', rule = '#D8CFBE', stamp = '#B3261E';
      var sans = '"Noto Sans KR", "Noto Sans CJK KR", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif';
      var mono = '"SF Mono", "JetBrains Mono", "Roboto Mono", ui-monospace, Menlo, Consolas, monospace';
      function label(text, x, y, size, weight, color, align, font) {
        ctx.font = (weight || 400) + ' ' + size + 'px ' + (font || sans);
        ctx.fillStyle = color || ink;
        ctx.textAlign = align || 'left';
        ctx.textBaseline = 'alphabetic';
        ctx.fillText(String(text), x, y);
        return ctx.measureText(String(text)).width;
      }
      function fitLabel(text, x, y, maxW, size, weight, color, align, minSize) {
        var sz = size;
        while (sz > (minSize || 18)) {
          ctx.font = (weight || 400) + ' ' + sz + 'px ' + sans;
          if (ctx.measureText(String(text)).width <= maxW) break;
          sz -= 1;
        }
        label(text, x, y, sz, weight, color, align);
        return sz;
      }
      function wrap(text, x, y, maxW, lineH, size, weight, color) {
        ctx.font = (weight || 400) + ' ' + size + 'px ' + sans;
        ctx.fillStyle = color || ink;
        ctx.textAlign = 'left';
        ctx.textBaseline = 'alphabetic';
        var words = String(text).split(' ');
        var line = '';
        var cy = y;
        words.forEach(function (wd) {
          var test = line ? line + ' ' + wd : wd;
          if (ctx.measureText(test).width > maxW && line) { ctx.fillText(line, x, cy); cy += lineH; line = wd; }
          else line = test;
        });
        if (line) { ctx.fillText(line, x, cy); cy += lineH; }
        return cy;
      }
      var mmdd = (w.start || '').slice(5, 7) + (w.start || '').slice(8, 10);
      // 종이 + 테두리
      ctx.fillStyle = paper; ctx.fillRect(0, 0, W, H);
      ctx.fillStyle = sheet; ctx.fillRect(30, 30, W - 60, H - 60);
      ctx.strokeStyle = rule; ctx.lineWidth = 2; ctx.strokeRect(30, 30, W - 60, H - 60);
      // 머리글
      label('첫 카드 손익계산서', 72, 96, 28, 800, ink);
      ctx.font = '400 22px ' + mono; ctx.fillStyle = ink3; ctx.textAlign = 'right';
      ctx.fillText('NO. ' + w.label + '-' + mmdd, W - 72, 96);
      ctx.strokeStyle = ink; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(72, 118); ctx.lineTo(W - 72, 118); ctx.stroke();
      // 제목
      label('AI 순위 vs 내 소비 순위', 72, 178, 30, 800, ink3);
      label('GenRank AI 순위 vs 내 소비 순위', 72, 258, 58, 800, ink);
      label('GenRank API ' + w.label + ' (' + w.start + ') · 내 월 지출 ' + fmt(il.total) + ' · 최대 역전폭', 72, 304, 24, 600, ink3);
      // 최대 착시 블록
      ctx.fillStyle = paper; ctx.fillRect(72, 340, W - 144, 320);
      ctx.strokeStyle = ink; ctx.lineWidth = 4; ctx.strokeRect(72, 340, W - 144, 320);
      label('최대 하락', 100, 392, 26, 800, stamp);
      var dwTxt = illDeltaText(s.delta);
      label(dwTxt, 100, 500, 88, 800, s.delta > 0 ? stamp : ink);
      // D13 폴리시: 제목 줄이 인주 도장 '착시'와 겹치지 않게 도장을 8px 오른쪽으로 옮기고 제목 폭을 340px로 줄여 ≥20px 여백 확보
      fitLabel('GenRank ' + s.apiRank + '위 → 내 지갑 ' + s.walletRank + '위', 452, 420, 340, 32, 800, ink, 'left', 24);
      wrap(s.name, 452, 458, 330, 32, 26, 800, ink);
      wrap('남들은 ' + s.apiRank + '위, 내 ' + fmt(il.total) + ' 소비는 ' + s.walletRank + '위 · 1년 ' + signed(s.net), 100, 574, 760, 32, 24, 600, ink2);
      label('역전폭 = 내 지갑 순위 ' + s.walletRank + ' − GenRank API ' + s.apiRank + ' = +' + s.delta + '계단', 100, 636, 22, 400, ink3, 'left', mono);
      // 인주 도장 '착시'
      ctx.save();
      ctx.translate(W - 170, 462);
      ctx.rotate(-9 * Math.PI / 180);
      ctx.strokeStyle = stamp; ctx.lineWidth = 6; ctx.globalAlpha = .88;
      ctx.beginPath(); ctx.arc(0, 0, 78, 0, Math.PI * 2); ctx.stroke();
      ctx.lineWidth = 2; ctx.globalAlpha = .55;
      ctx.beginPath(); ctx.arc(0, 0, 66, 0, Math.PI * 2); ctx.stroke();
      ctx.globalAlpha = .88;
      ctx.textBaseline = 'middle';
      label('역전', 0, 4, 46, 800, stamp, 'center');
      ctx.restore();
      // 순위 하락 TOP 3
      label('순위 하락 TOP 3 — GenRank 순위가 내 지갑에서 밀린 카드', 72, 728, 26, 800, ink);
      ctx.strokeStyle = rule; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(72, 746); ctx.lineTo(W - 72, 746); ctx.stroke();
      var drops = il.byApi.filter(function (c) { return c.isTop && c.delta > 0; })
        .sort(function (a, b) { return (b.delta - a.delta) || (a.apiRank - b.apiRank); }).slice(0, 3);
      var ry = 800;
      drops.forEach(function (c) {
        fitLabel(c.name, 72, ry, 700, 30, 800, ink, 'left', 20);
        label(illDeltaText(c.delta), W - 72, ry, 30, 800, stamp, 'right');
        label('GenRank ' + c.apiRank + '위 → 내 지갑 ' + c.walletRank + '위 · 1년 ' + signed(c.net), 72, ry + 34, 22, 400, ink3);
        ctx.strokeStyle = rule; ctx.lineWidth = 1; ctx.setLineDash([4, 6]);
        ctx.beginPath(); ctx.moveTo(72, ry + 52); ctx.lineTo(W - 72, ry + 52); ctx.stroke();
        ctx.setLineDash([]);
        ry += 76;
      });
      // 최대 역전
      if (rev) {
        var revTxt = '최대 역전 — GenRank ' + rev.apiRank + '위 ' + rev.short + ' → 내 지갑 ' + rev.walletRank + '위 ' + (rev.gain > 0 ? '▲' + rev.gain + '계단' : '0계단') + ' · 1년 ' + signed(rev.net);
        var ry2 = Math.max(ry + 26, 1030);
        ctx.fillStyle = paper; ctx.fillRect(72, ry2 - 34, 8, 62);
        wrap(revTxt, 98, ry2, W - 170, 32, 26, 800, ink);
      }
      // 꼬리말
      ctx.strokeStyle = ink; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(72, 1150); ctx.lineTo(W - 72, 1150); ctx.stroke();
      label('역전폭 = 내 지갑 순위 − GenRank API 종합 순위 · API: GenRank.com · 약관: 카드사 공식 8장', 72, 1196, 21, 700, ink2);
      label('측정 주 ' + w.label + ' (' + w.start + ') · 생성 ' + todayIso() + ' · 출처: GenRank.com', 72, 1232, 20, 400, ink3);
      label('발급 링크·수수료 없음 · 내 브라우저 안에서만 계산(서버 전송 없음) · 금융 조언·광고 아님', 72, 1266, 20, 400, ink3);
      ctx.font = '400 20px ' + mono; ctx.fillStyle = ink3; ctx.textAlign = 'left';
      ctx.fillText('jinrov41-spec.github.io/first-card-calc', 72, 1304);

      canvas.toBlob(function (blob) {
        if (!blob) return;
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = '첫카드-순위교차표-' + (w.label || '') + '.png';
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
        done();
      }, 'image/png');
    } catch (e) { done(); }
  }

  // ─────────────────────────── 시작 ───────────────────────────
  function init() {
    var params = new URLSearchParams(window.location.search);
    state.mock = params.get('mock');
    state.seenParam = params.get('seen');
    state.prevSeen = storeGet(LS_WEEK, null);
    var savedPrecheck = storeGet(LS_PRECHECK, null);
    state.precheck = (savedPrecheck && typeof savedPrecheck === 'object') ? savedPrecheck : {};
    document.addEventListener('click', onDocumentClick);
    bindModal();
    bindPrecheck();

    if (!state.rules) {
      showFatal();
      return;
    }
    buildInputs();
    renderStatic();
    bindCliff();
    bindIllusion();
    setupStickyObserver();
    var saveBtn = $('save-png');
    if (saveBtn) saveBtn.addEventListener('click', saveReceiptPng);

    if (!parseUrlState()) {
      if (!loadSavedInputs()) {
        var p = findPreset('starter');
        state.spend = Object.assign({}, p.spend);
        state.performance = p.performance || 'yes';
        markPresetPressed('starter');
      } else {
        var savedPreset = matchingPresetId();
        if (savedPreset) markPresetPressed(savedPreset); else markPresetPressed(null);
      }
    } else {
      state.savedLoaded = storeGet(LS_SPEND, null) !== null;
      var urlPreset = matchingPresetId();
      if (urlPreset) markPresetPressed(urlPreset); else markPresetPressed(null);
    }
    syncInputsFromState();
    markDetailsReady();

    if (state.mock === 'fatal') {
      showFatal();
      return;
    }
    if (!state.snapshot) {
      showFatal();
      refresh();
      return;
    }
    if (state.mock === 'empty') {
      state.emptyMode = true;
      showEmpty();
      return;
    }
    if (state.mock === 'slow') {
      state.slowMode = true;
      showSkeleton();
      window.setTimeout(function () {
        state.slowMode = false;
        hideSkeleton();
        hideBanner();
        renderAll();
      }, 2200);
      return;
    }
    if (state.mock === 'error') {
      var w = weekMeta();
      setBanner('error', '최신 데이터를 불러오지 못했어요(API 오류 503). 이번 주 스냅샷(' + w.label + ' · ' + w.start + ')으로 계산합니다.', true);
      renderAll();
      return;
    }
    if (state.mock === 'stale') {
      var w2 = weekMeta();
      setBanner('stale', '(' + w2.prev + ') 기준으로 표시 중 · 최신 측정 주를 불러오지 못했어요.', true);
      renderAll();
      return;
    }
    renderAll();
    refresh();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
