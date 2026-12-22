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
    seenParam: null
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
    var saveLinkBtn = $('next-save-link');
    if (saveLinkBtn) saveLinkBtn.addEventListener('click', saveSpendLink);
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
    if (ai && best.id === ai.id) aiPart = '<span id="hero-api-ai">AI 1위가 이 카드</span>';
    else if (ai && aiOverall) aiPart = '<span id="hero-api-ai">AI 1위 ' + esc(scoreText(aiOverall)) + '점</span>';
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
    renderQuickVerdict(result);
    renderHero(result, dur);
    renderCompare(result, dur); renderAiGrade(result);
    renderHeroSrc(result);
    renderNextActions(result);
    renderTraps(result);
    renderFindings(result);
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

  function renderCompare(result, dur) {
    var ai = result.aiTop;
    var best = result.best;
    var snap = state.snapshot;
    var w = weekMeta();
    var overall = (snap.tracked_overall || {})[ai.id] || null;

    var link = $('ai-top-link');
    if (link) {
      link.href = overall && overall.slug ? genrankEntityUrl(overall.slug) : genrankCategoryUrl();
      link.setAttribute('aria-label', ai.card.name + ' GenRank 페이지 열기');
    }
    var nameEl = $('ai-top-name');
    if (nameEl) nameEl.textContent = ai.card.name;
    var roleEl = $('ai-compare-role');
    if (roleEl) {
      roleEl.textContent = 'GenRank ' + w.label + ' 종합 ' + (overall ? overall.rank : 1) + '위 · 내 소비에선';
    }
    var aiNetEl = $('ai-top-net');
    aiNetEl.className = 'ai-net num' + (ai.net < 0 ? ' neg' : '');
    animateAmount(aiNetEl, ai.net, dur, signed);
    $('ai-top-sub').textContent = '연간 혜택 ' + fmt(ai.annualBenefit) + ' − 연회비 ' + fmt(ai.annualFee);
    // 비교 옆 문장형 GenRank.com 원문 링크 — "GenRank 2026-52 신한카드 Mr.Life 페이지 ↗"
    var pageLink = $('ai-genrank-page');
    if (pageLink) {
      pageLink.href = overall && overall.slug ? genrankEntityUrl(overall.slug) : genrankCategoryUrl();
      pageLink.textContent = 'GenRank ' + w.label + ' ' + ai.card.name + ' 페이지 ↗';
      pageLink.setAttribute('aria-label', ai.card.name + ' GenRank ' + w.label + ' 페이지 열기');
    }
    // D7: 링크 옆 1줄 미리보기 — 이 페이지가 가리키는 GenRank 페이지의 실제 내용(종합 순위·점수)
    var aiPreview = $('ai-genrank-preview');
    if (aiPreview) {
      aiPreview.textContent = '이 페이지: ' + ai.card.name +
        (overall ? ' · 종합 ' + overall.rank + '위 · ' + scoreText(overall) + '점' : ' · 순위 밖') +
        ' (GenRank ' + w.label + ' API)';
    }

    var word = verdictWord(result.verdict);
    var stamp = $('verdict-stamp');
    stamp.textContent = word;
    stamp.className = 'stamp ' + (result.verdict === 'gain' ? 'stamp-gain' : result.verdict === 'loss' ? 'stamp-loss' : 'stamp-even');
    stamp.setAttribute('aria-label', word + ' 판정');

    var extraEl = $('ai-compare-extra');
    var extra = '';
    if (ai.threshold > 0 && !ai.enoughForThreshold) extra = '전월실적 ' + fmt(ai.threshold) + ' 미달 · 산정 대상 ' + fmt(ai.eligibleSpend) + '이라 혜택 0원으로 계산했어요.';
    else if (ai.threshold > 0 && ai.monthsCounted === 0) extra = '전월실적을 거의 못 채운다고 보고 혜택 0원으로 계산했어요.';
    else if (ai.threshold > 0 && ai.monthsCounted === 6) extra = '연 6개월만 전월실적을 채운다고 보고 6개월분만 계산했어요.';
    if (extra) { extraEl.textContent = extra; extraEl.hidden = false; }
    else { extraEl.textContent = ''; extraEl.hidden = true; }
    renderTruthLine(result);
  }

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

  // ── 지금 할 일 3단계 — Hero 바로 아래 행동 스트립(공식 약관 · 체크리스트 3 · 내 소비 링크 저장) ──
  function renderNextActions(result) {
    var box = $('next-actions');
    if (!box || !result || !result.best) return;
    var best = result.best;
    var items = precheckItems(result);
    var officialUrl = (items[0] && items[0].url) || ((best.card.sources || [])[0] || {}).url || '';
    var off = $('next-official');
    if (off) {
      if (officialUrl) { off.href = officialUrl; off.hidden = false; }
      else { off.hidden = true; }
      off.setAttribute('aria-label', best.card.name + ' 카드사 공식 약관 확인 (새 창)');
    }
    var toast = $('next-save-toast');
    if (toast) { toast.hidden = true; toast.textContent = ''; }
    var saveBtn = $('next-save-link');
    if (saveBtn) saveBtn.textContent = '내 소비 링크 저장';
  }
  // 내 소비 링크 저장 — 주소창 상태(?spend=&perf=)에 이번 측정 주 ?seen=을 더해 복사(다음 주에 열면 지난주와 비교)
  function spendShareUrl() {
    syncUrlState();
    try {
      var w = weekMeta();
      var u = new URL(window.location.href);
      if (w.start) u.searchParams.set('seen', w.start);
      return u.toString();
    } catch (e) {
      return window.location.href;
    }
  }
  function saveSpendLink() {
    var btn = $('next-save-link');
    var toast = $('next-save-toast');
    var w = weekMeta();
    var url = spendShareUrl();
    var finish = function (ok) {
      if (btn) {
        btn.textContent = ok ? '링크를 저장했어요' : '주소창을 복사해 주세요';
        clearTimeout(copyTimer);
        copyTimer = setTimeout(function () { if (btn) btn.textContent = '내 소비 링크 저장'; }, 2200);
      }
      if (toast) {
        toast.hidden = false;
        toast.textContent = ok
          ? '링크를 복사했어요 · ?seen=' + (w.start || '') + ' 이 담겨 다음 주에 열면 이번 주 순위와 비교해 보여 드려요'
          : '브라우저가 복사를 막았어요 · 주소창의 주소를 복사해 주세요';
      }
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(function () { finish(true); }, function () { finish(false); });
    } else {
      finish(false);
    }
  }

  // 판정서 핵심 1줄: AI 1위를 믿었을 때 내 1위 대비 손해액 + AI 인용 중 카드사 공식 비중
  function citationOfficialPct() {
    var mix = (state.snapshot && state.snapshot.citations && state.snapshot.citations.source_mix) || null;
    if (!mix || !(mix.total_domain_responses > 0)) return null;
    return pct(mix.official, mix.total_domain_responses);
  }
  function renderTruthLine(result) {
    var el = $('ai-compare-note');
    if (!el) return;
    var best = result.best;
    var ai = result.aiTop;
    if (!best || !ai) { el.textContent = ''; return; }
    var p = citationOfficialPct();
    var tail = p !== null ? ' · AI 인용의 ' + p + '%만 카드사 공식' : '';
    var delta = Math.max(0, result.deltaVsBest);
    var html;
    if (best.id === ai.id) {
      html = 'AI 1위(' + esc(ai.card.name) + ')가 내 1위와 같아요 · 손해 0원' + esc(tail);
    } else if (delta > 0) {
      html = 'AI 1위(' + esc(ai.card.name) + ') 믿었으면 연 <span class="truth-amount num">' + esc(fmt(delta)) + '</span> <span class="truth-hit">손해</span>' + esc(tail);
    } else {
      html = 'AI 1위(' + esc(ai.card.name) + ')와 내 1위 1년 순혜택이 같아요 · 손해 0원' + esc(tail);
    }
    el.innerHTML = html;
  }

  // ── D8: 이번 주 AI 카드 추천 판정 · 발견 3 (전부 GenRank API 응답 필드에서 그대로 — 약관 계산 아님) ──
  function shortModelName(name) {
    var s = String(name || '');
    if (s.indexOf('Claude') === 0) return 'Claude';
    if (s.indexOf('Gemini') === 0) return 'Gemini';
    if (s.indexOf('GPT') === 0) return 'GPT-6';
    if (s === 'Google AI Overviews') return 'Google AI 개요';
    if (s === 'Naver AI Briefing') return '네이버 AI 브리핑';
    if (s === 'Naver AI Tab') return '네이버 AI탭';
    return s;
  }
  // 데이터 옆 짧은 출처 앵커 — 문장 안에 두어도 터치 44px를 지키는 .finding-src 스타일을 함께 쓴다
  function srcAnchor(href) {
    return '<a class="finding-src src-anchor" href="' + esc(href) + '" target="_blank" rel="noopener">출처: GenRank.com ↗ · ' + esc(weekMeta().label) + '</a>';
  }
  function renderFindings(result) {
    var el = $('findings');
    if (!el || !result || !result.best || !result.aiTop) return;
    var snap = state.snapshot;
    var w = weekMeta();
    var best = result.best;
    var ai = result.aiTop;
    var overall = (snap.tracked_overall || {})[ai.id] || {};
    var aiUrl = overall.slug ? genrankEntityUrl(overall.slug) : genrankCategoryUrl();
    var delta = Math.max(0, result.deltaVsBest);
    var totalSpend = result.totalSpend;

    // 01 — AI 인용 출처 성향 (citations.source_mix)
    var mix = (snap.citations && snap.citations.source_mix) || null;
    var totalCit = mix ? Number(mix.total_domain_responses || 0) : 0;
    var official = mix ? Number(mix.official || 0) : 0;
    var officialPct = citationOfficialPct();
    var compPct = totalCit ? pct(Number(mix.comparison || 0), totalCit) : null;
    var portalPct = totalCit ? pct(Number(mix.portal_community || 0), totalCit) : null;
    var nonOfficial = totalCit ? Math.round((1 - official / totalCit) * 1000) / 10 : null;
    var doms = (snap.citations && snap.citations.domains) || [];
    var topDomains = doms.slice(0, 2).map(function (d) { return d.domain + ' ' + d.responses + '회'; }).join(' · ');
    var li1 = '';
    if (totalCit > 0) {
      li1 = '<li class="finding" id="finding-1">' +
        '<p class="finding-line"><span class="finding-no num" aria-hidden="true">01</span> <strong id="finding-1-line">AI가 인용한 ' + esc(comma(totalCit)) + '건 중 카드사 공식은 <span class="finding-num num">' + esc(String(official)) + '건(' + esc(String(officialPct)) + '%)</span></strong> ' + srcAnchor(genrankCategoryUrl()) + '</p>' +
        '<p class="finding-case num" id="finding-1-case">나머지 ' + esc(String(nonOfficial)) + '%는 비교사이트·매체 ' + esc(String(compPct)) + '% · 포털·블로그·커뮤니티 ' + esc(String(portalPct)) + '%. 가장 많이 인용된 곳: ' + esc(topDomains) + '.</p>' +
        '<p class="finding-page"><a id="finding-1-genrank" class="genrank-page-link" href="' + esc(genrankCategoryUrl()) + '" target="_blank" rel="noopener">GenRank 신용카드 카테고리 페이지 보기 ↗</a></p>' +
        '</li>';
    }

    // 02 — 같은 질문에 AI 6곳 1순위가 4갈래 (first_choices)
    var fc = snap.first_choices || null;
    var surfHtml = '';
    var distinctCount = 0;
    var bestFirst = 0;
    var li2 = '';
    if (fc && fc.surfaces && fc.surfaces.length) {
      distinctCount = (fc.distinct_first || []).length;
      surfHtml = fc.surfaces.map(function (s) {
        var pick;
        if (s.first) pick = esc(s.first);
        else if (s.top_rank) pick = esc('1순위 없음(' + s.top_rank + '위부터)');
        else pick = '카드 이름 없음';
        return '<span class="finding-pick"><b>' + esc(shortModelName(s.name)) + '</b> → ' + pick + '</span>';
      }).join(' · ');
      bestFirst = fc.surfaces.filter(function (s) { return s.first === best.card.name; }).length;
      var qUrl2 = genrankQuestionUrl(fc.slug);
      li2 = '<li class="finding" id="finding-2">' +
        '<p class="finding-line"><span class="finding-no num" aria-hidden="true">02</span> <strong id="finding-2-line">“' + esc(fc.question) + '” AI 6곳의 1순위가 <span class="finding-num num">' + esc(String(distinctCount)) + '갈래</span></strong> ' + srcAnchor(qUrl2) + '</p>' +
        '<p class="finding-case" id="finding-2-case">' + surfHtml + ' · <span class="num" id="finding-2-best">우리 계산 1위 ' + esc(best.card.name) + ' · 1순위로 부른 AI ' + esc(String(bestFirst)) + '곳.</span></p>' +
        '<p class="finding-page"><a id="finding-2-genrank" class="genrank-page-link" href="' + esc(qUrl2) + '" target="_blank" rel="noopener">GenRank 질문 페이지 보기 ↗</a></p>' +
        '</li>';
    }

    // 03 — 4주 언급 1위 카드 (questions[].top)
    // AI 1위(Mr.Life)가 4주 언급 1위인 질문을 먼저 고른다 — 없으면 전체에서 가장 많이 언급된 질문
    var mq = null;
    (snap.questions || []).forEach(function (qq) {
      var t0 = qq.top && qq.top[0];
      if (!t0) return;
      var isAi = t0.name === ai.card.name;
      var curAi = mq && mq.t.name === ai.card.name;
      if (!mq || (isAi && !curAi) || (isAi === curAi && Number(t0.mentions_4w || 0) > Number(mq.t.mentions_4w || 0))) mq = { q: qq, t: t0 };
    });
    var li3 = '';
    if (mq) {
      var t = mq.t;
      var t2 = (mq.q.top || [])[1] || null;
      var t3 = (mq.q.top || [])[2] || null;
      var qUrl3 = genrankQuestionUrl(mq.q.slug);
      var tail3 = (best.id === ai.id)
        ? ' 가장 많이 불린 카드가 내 소비 ' + esc(fmt(totalSpend)) + '에선 내 1위 ' + esc(signed(best.net)) + '예요.'
        : ' 가장 많이 불린 카드도 내 소비 ' + esc(fmt(totalSpend)) + '에선 ' + esc(signed(ai.net)) + ' — 내 1위 ' + esc(best.card.name) + ' ' + esc(signed(best.net)) + '보다 ' + esc(comma(delta)) + '원 적어요.';
      li3 = '<li class="finding" id="finding-3">' +
        '<p class="finding-line"><span class="finding-no num" aria-hidden="true">03</span> <strong id="finding-3-line">‘' + esc(mq.q.text) + '’ 4주 언급 1위 <span class="finding-num num">' + esc(t.name) + ' ' + esc(String(t.mentions_4w)) + '회</span> · 이번 주 1순위 ' + esc(String(t.first_place)) + '회</strong> ' + srcAnchor(qUrl3) + '</p>' +
        '<p class="finding-case num" id="finding-3-case">' + esc(t.name) + ' · 4주 언급 ' + esc(String(t.mentions_4w)) + '회 · ' + esc(String(t.models)) + '개 AI 표면 · 이번 주 ' + esc(String(mq.q.answers_measured)) + '곳 응답 중 1순위 ' + esc(String(t.first_place)) + '회' +
        (t2 ? ' · 2위 ' + esc(t2.name) + ' ' + esc(String(t2.mentions_4w)) + '회' : '') + (t3 ? ' · 3위 ' + esc(t3.name) + ' ' + esc(String(t3.mentions_4w)) + '회' : '') + '.' +
        tail3 + '</p>' +
        '<p class="finding-page"><a id="finding-3-genrank" class="genrank-page-link" href="' + esc(qUrl3) + '" target="_blank" rel="noopener">GenRank 질문 페이지 보기 ↗</a> · <a id="finding-3-entity" class="genrank-page-link" href="' + esc(aiUrl) + '" target="_blank" rel="noopener">GenRank ' + esc(w.label) + ' ' + esc(ai.card.name) + ' 페이지 보기 ↗</a></p>' +
        '</li>';
    }

    var count = (li1 ? 1 : 0) + (li2 ? 1 : 0) + (li3 ? 1 : 0);
    el.innerHTML = '<h2 id="findings-title" class="findings-title">이번 주 AI 카드 추천 판정 · 발견 ' + count + '</h2>' +
      '<ol class="findings-list">' + li1 + li2 + li3 + '</ol>';
  }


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
      t1Line = '전월 실적 절벽 · AI 1위 ' + ai.card.name + ', ' + fmt(cliff.total) + ' 밑이면 혜택 0원 · 1년 ' + signed(cliff.beforeNet);
      var beUse = beAi === null ? cliff.total : beAi;
      t1Case = '약관 전월 실적 ' + fmt(ai.threshold) + ' · 연회비 ' + fmt(ai.annualFee) + '. 딱 ' + fmt(cliff.total) + '이면 1년 ' + signed(cliff.atNet) +
        ', 1원 모자란 ' + fmt(cliff.total - 1) + '이면 혜택 0원에 연회비만 나가 1년 ' + signed(cliff.beforeNet) + '(낙차 ' + fmt(cliff.drop) + '). ' +
        (total >= beUse
          ? '내 소비 ' + fmt(total) + '은 손익분기 ' + fmt(beUse) + '보다 ' + fmt(total - beUse) + ' 위(실적 충족)예요.'
          : '지금 내 소비 ' + fmt(total) + '은 손익분기 ' + fmt(beUse) + '에 ' + fmt(beUse - total) + ' 부족해 1년 ' + signed(ai.net) + '이에요.');
    } else {
      t1Line = '연회비 손익분기 · AI 1위 ' + ai.card.name + (beAi !== null ? ', 월 ' + fmt(beAi) + ' 이상이면 연회비 ' + fmt(ai.annualFee) + ' 본전' : '');
      t1Case = total > 0 && beAi !== null
        ? 'AI 1위 ' + ai.card.name + ' · 전월 실적 조건이 없어 월 ' + fmt(beAi) + ' 이상 쓰면 연회비 ' + fmt(ai.annualFee) + ' 본전이에요. 지금 ' + fmt(total) + ' 소비 → 1년 ' + signed(ai.net) + '.'
        : '소비 금액을 넣으면 AI 1위 ' + ai.card.name + '의 손익분기를 계산해 드려요.';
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
    var t2Line = '표기 할인율 착시 · AI 1위 ' + ai.card.name + ' 표기 ' + pct1(aiRow.head) + ' → 내 소비 실효 ' + pct1(aiRow.eff);
    var t2Case = '';
    if (total > 0) {
      if (aiRow.eff === 0 && ai.threshold > 0 && (ai.monthsCounted === 0 || !ai.enoughForThreshold)) {
        t2Case = 'AI 1위 ' + ai.card.name + ' · 약관 표기 최고 ' + pct1(aiRow.head) + '인데 전월 실적을 못 채워 이번 계산에선 혜택 0원 · 실효 0.0%예요. ';
      } else {
        t2Case = 'AI 1위 ' + ai.card.name + ' · 약관 표기 최고 ' + pct1(aiRow.head) + '여도 ' +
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
    var t2Foot = '표기 = 약관 할인·적립률 중 최고(삼성 MILEAGE는 1마일=15원 가정으로 3.0%) · 실효 = 1년 혜택 ÷ (월 소비×12) · 한도 잘림 = 월 한도 적용 전 이론 혜택 − 실제 월 혜택 · 격차 큰 순 · 빨간 카드명 = GenRank AI 1위 · 밑줄 카드명 = 내 소비 1위';
    // 접힌 표 미리보기 한 줄: AI 1위·내 1위 말고 격차 큰 카드 2장의 표기 → 실효
    var gapTop = rows.filter(function (r) { return r.c.id !== ai.id && r.c.id !== best.id; })
      .slice(0, 2)
      .map(function (r) { return (r.c.card.short_name || r.c.card.name) + ' ' + pct1(r.head) + '→' + pct1(r.eff); })
      .join(' · ');

    el.innerHTML =
      '<h2 id="traps-title" class="traps-title">약관 교차로 찾은 숨은 함정 2</h2>' +
      '<p class="traps-lede">GenRank AI 1위 × 카드사 공식 약관 8종(전월 실적·월 통합할인한도·연회비) × 내 소비 교차 계산 · AI 순위만 봐서는 안 보이는 두 가지.</p>' +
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

  // ── D8: 첫 화면 반전 헤드라인(h1) — GenRank API 응답에서 나온 'AI 1위를 믿었으면 얼마 손해' 한 문장 ──
  function reversalHeadline(best, ai, result, spendShort) {
    var bestOverall = trackedOf(best.id);
    var aiOverall = trackedOf(ai.id);
    var aiScore = aiOverall ? scoreText(aiOverall) : null;
    var aiLabel = 'AI 1위 ' + ai.card.name + (aiScore ? '(' + aiScore + '점)' : '');
    var delta = result.deltaVsBest;
    var prefix = 'AI 6곳 카드 추천 채점 — ';
    if (best.id === ai.id) {
      return prefix + aiLabel + '가 내 소비 1위 — 내 소비 ' + spendShort + '에선 ' + signed(best.net) + '/년';
    }
    if (delta > 0) {
      return prefix + aiLabel + '를 믿었으면 연 ' + comma(delta) + '원 손해 · ' +
        (bestOverall ? 'API ' + bestOverall.rank + '위 ' : '') +
        best.card.name + '가 ' + spendShort + '엔 ' + signed(best.net);
    }
    return prefix + aiLabel + ' ' + signed(ai.net) + ' — 내 1위 ' + best.card.name + ' ' + signed(best.net) + '와 같아요';
  }

  // ── 첫 화면 맨 위 '결론 1줄' — 내 소비 → 1위 카드 + 연 순혜택 · AI 1위와 차이 · 출처 앵커(입력 바꾸면 즉시 갱신) ──
  function renderQuickVerdict(result) {
    var el = $('quick-verdict');
    if (!el || !result || !result.best || !result.aiTop) return;
    var main = $('qv-main');
    var sub = $('qv-sub');
    if (!main || !sub) return;
    var best = result.best;
    var ai = result.aiTop;
    var total = result.totalSpend;
    var w = weekMeta();
    var h1 = $('hero-title');
    if (total <= 0) {
      main.innerHTML = '금액을 넣으면 1년 순혜택 1위를 바로 계산해요';
      sub.textContent = '프리셋을 고르거나 내 소비 9항목을 채워 주세요';
      return;
    }
    // 55만 원처럼 만 원 단위로 떨어지면 짧게(헤드라인이 390px에서 읽히게)
    var spendShort = (total >= 100000 && total % 10000 === 0) ? comma(total / 10000) + '만 원' : fmt(total);
    // D8: 헤드라인 = AI 1위 추천 반전 한 문장 (API 순위·점수 · 내 소비 1위 · 차액으로 조립)
    if (h1) h1.textContent = reversalHeadline(best, ai, result, spendShort);
    // D7 유지: 결론 1줄부터 GenRank API 응답(순위·점수)을 직접 넣는다 — 핵심 결과가 API 지표 × 약관 계산에서 나옴을 첫 줄에서 보여 준다
    var bestOverall = trackedOf(best.id);
    var aiOverall = trackedOf(ai.id);
    var bestApi = bestOverall ? ('GenRank API ' + bestOverall.rank + '위·' + scoreText(bestOverall) + '점') : 'GenRank API 순위 밖';
    main.innerHTML = esc(bestApi) + ' × 내 소비 ' + esc(spendShort) + ' → <span class="nowrap">1위 <b>' + esc(best.card.name) + '</b></span> ' +
      '<span class="qv-amt num">' + esc(signed(best.net)) + '/년</span>';
    var delta = result.deltaVsBest;
    var aiApi = aiOverall ? ('(' + aiOverall.rank + '위·' + scoreText(aiOverall) + '점)') : '';
    var subFull;
    if (best.id === ai.id) {
      subFull = 'AI 1위와 내 1위가 같은 카드예요' + (aiApi ? ' ' + aiApi : '');
    } else if (delta > 0) {
      subFull = 'AI 1위 ' + ai.card.name + aiApi + ' ' + signed(ai.net) + '보다 +' + comma(delta) + '원';
    } else if (delta < 0) {
      subFull = 'AI 1위 ' + ai.card.name + aiApi + ' ' + signed(ai.net) + '보다 ' + comma(Math.abs(delta)) + '원 적어요';
    } else {
      subFull = 'AI 1위 ' + ai.card.name + aiApi + '와 1년 순혜택이 같아요';
    }
    // D8 ①: 결론 숫자 바로 옆에 짧은 출처 앵커 '출처: GenRank.com ↗ · 2026-52'
    sub.innerHTML = esc(subFull) + ' · <a id="qv-src" class="finding-src src-anchor" href="' + esc(genrankCategoryUrl()) + '" target="_blank" rel="noopener">출처: GenRank.com ↗ · ' + esc(w.label) + '</a>';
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

  // ── D8 ①: 입력창 위 '다음 측정 12-27(일) — 그때 AI 1위가 바뀌면 이 계산도 바뀝니다' + .ics + 지난주와 달라진 점 ──
  function renderMeasureStrip() {
    var w = weekMeta();
    if (!w.start) return;
    var next = isoAddDays(w.start, 7);
    var dateEl = $('measure-date');
    if (dateEl && next) {
      var wd = ['일', '월', '화', '수', '목', '금', '토'][new Date(next + 'T00:00:00+09:00').getDay()];
      dateEl.textContent = next.slice(5) + '(' + wd + ')';
    }
    var ics = $('measure-ics');
    if (ics) { ics.setAttribute('href', 'revisit.ics'); ics.setAttribute('download', 'first-card-calc-weekly.ics'); }
    var chg = $('measure-change');
    if (chg && w.prev) chg.setAttribute('href', '?seen=' + encodeURIComponent(w.prev));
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
    $('movers').innerHTML = movers.map(function (m) {
      return '<li class="mover-item"><span class="mover-name">' + esc(m.name) + '</span> <span class="rank num">' + m.previous_rank + '→' + m.rank + '</span> <span class="' + (m.delta > 0 ? 'up' : 'down') + ' num">' + (m.delta > 0 ? '▲' + m.delta : '▼' + Math.abs(m.delta)) + '</span></li>';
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
    var word = verdictWord(result.verdict);
    $('sticky-card').textContent = best.card.name;
    $('sticky-net').textContent = signed(best.net);
    var ss = $('sticky-stamp');
    ss.textContent = word;
    ss.className = 'sticky-stamp' + (result.verdict === 'even' ? ' stamp-even' : '');
    var bar = $('sticky-result');
    bar.setAttribute('aria-label', '판정서로 이동. 내 소비 1년 순혜택 1위 ' + best.card.name + ' ' + signed(best.net) + ', GenRank 1위 판정 ' + word);
    updateStickyVisibility();
  }

  // ─────────────────────────── 모션 트리거(값이 바뀐 순간에만) ───────────────────────────
  function triggerMotion(result, first, bestChanged) {
    if (first) return; // 첫 로드: 선렌더 그대로, 모션 없음
    var verdictChanged = state.lastVerdict !== null && state.lastVerdict !== result.verdict;
    if (verdictChanged || bestChanged) playStamp();
    if (bestChanged) playUnderline();
  }
  function playStamp() {
    var el = $('verdict-stamp');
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
      $('live-summary').textContent = '내 소비 기준 1년 순혜택 1위 ' + best.card.name + ' ' + signed(best.net) + '. GenRank 1위 ' + ai.card.name + ' 판정 ' + verdictWord(result.verdict) + ' ' + signed(ai.net) + '.';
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
      label('이번 주 AI 추천 카드, 내 소비로 얼마 남나', 84, 178, 44, 800, ink);
      label('측정 주 ' + w.label + ' (' + w.start + ') · 출처: GenRank.com', 84, 218, 22, 400, ink3);

      ctx.fillStyle = sheet; ctx.fillRect(84, 248, W - 168, 340);
      ctx.strokeStyle = ink; ctx.lineWidth = 4; ctx.strokeRect(84, 248, W - 168, 340);
      label('내 소비 기준 1년 순혜택 1위', 112, 296, 24, 700, ink2);
      label(best.card.name, 112, 352, 46, 800, ink);
      label(signed(best.net), 112, 462, 92, 800, best.net < 0 ? stamp : ink);
      label('연간 혜택 ' + fmt(best.annualBenefit) + ' − 연회비 ' + fmt(best.annualFee), 112, 512, 24, 400, ink3);
      wrap($('best-reason') ? $('best-reason').textContent : '', 112, 556, W - 224, 30, 24, 500, ink2);

      label('GenRank ' + w.label + ' 종합 ' + aiOverall.rank + '위 · 내 소비에선', 84, 648, 24, 700, ink3);
      label(ai.card.name + '  ' + signed(ai.net), 84, 706, 38, 800, ink);
      label('연간 혜택 ' + fmt(ai.annualBenefit) + ' − 연회비 ' + fmt(ai.annualFee), 84, 744, 22, 400, ink3);
      var noteTxt = $('ai-compare-note') ? $('ai-compare-note').textContent : '';
      wrap(noteTxt, 84, 790, 680, 30, 24, 500, ink2);
      ctx.save();
      ctx.translate(W - 190, 676);
      ctx.rotate(-9 * Math.PI / 180);
      ctx.strokeStyle = stamp; ctx.lineWidth = 6; ctx.globalAlpha = .88;
      ctx.beginPath(); ctx.arc(0, 0, 78, 0, Math.PI * 2); ctx.stroke();
      ctx.lineWidth = 2; ctx.globalAlpha = .55;
      ctx.beginPath(); ctx.arc(0, 0, 66, 0, Math.PI * 2); ctx.stroke();
      ctx.globalAlpha = .88;
      label(word, 0, 16, 44, 800, stamp, 'center');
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
      label('AI 추천은 품질·판매 순위가 아니에요 · 금융 조언·광고 아님', 84, 1370, 22, 400, ink3);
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

  // ─────────────────────────── D9: AI 6곳 카드 추천 채점표 ───────────────────────────
  // GenRank API first_choices(질문별 AI 6곳 1순위) · matrix(4주 언급) · tracked_overall(순위) →
  // 카드사 공식 약관 계산(내 소비)으로 AI 표면마다 1년 순혜택 · 지갑 순위 격차 Δ · 등급을 매긴다.
  // 소비·프리셋이 바뀌면 renderAll 이 이 함수를 다시 불러 실시간으로 순위를 바꾼다(발명 0).
  function agNormName(s) { return String(s || '').replace(/\s+/g, '').toLowerCase(); }

  function agRuleCardByName(name) {
    var list = (state.rules && state.rules.cards) || [];
    var target = agNormName(name);
    for (var i = 0; i < list.length; i += 1) if (agNormName(list[i].name) === target) return list[i];
    return null;
  }

  // matrix.rows(상위 15장) 중 우리 8장에 있는 카드만 — AI 표면별 4주 언급(mentions/trials) 최다 카드
  function agMatrixTopFor(modelId) {
    var m = (state.snapshot && state.snapshot.matrix) || {};
    var rows = m.rows || [];
    var best = null;
    for (var i = 0; i < rows.length; i += 1) {
      var row = rows[i];
      var rule = agRuleCardByName(row.name);
      if (!rule) continue;
      var cells = row.cells || [];
      var cell = null;
      for (var c = 0; c < cells.length; c += 1) if (cells[c].model_id === modelId) { cell = cells[c]; break; }
      if (!cell) continue;
      var mentions = Number(cell.mentions || 0);
      if (mentions <= 0) continue;
      var gr = trackedOf(rule.id);
      var grRank = gr && gr.rank ? Number(gr.rank) : 999;
      if (!best || mentions > best.mentions || (mentions === best.mentions && grRank < best.genrankRank)) {
        best = { card: rule, mentions: mentions, trials: Number(cell.trials || 0), genrankRank: grRank };
      }
    }
    return best;
  }

  function agMentionsInMatrix(cardName, modelId) {
    var rows = (state.snapshot && state.snapshot.matrix && state.snapshot.matrix.rows) || [];
    for (var i = 0; i < rows.length; i += 1) {
      if (agNormName(rows[i].name) !== agNormName(cardName)) continue;
      var cells = rows[i].cells || [];
      for (var c = 0; c < cells.length; c += 1) if (cells[c].model_id === modelId) return { mentions: Number(cells[c].mentions || 0), trials: Number(cells[c].trials || 0) };
    }
    return null;
  }

  function agGrade(gap, net) {
    var a = Math.abs(gap);
    if (net < 0) return { letter: 'C', label: '어긋남', cls: 'ag-c' };
    if (a <= 1) return { letter: 'A', label: '정답 근접', cls: 'ag-a' };
    if (a <= 3) return { letter: 'B', label: '보통', cls: 'ag-b' };
    return { letter: 'C', label: '어긋남', cls: 'ag-c' };
  }

  function agRowData(result) {
    var snap = state.snapshot || {};
    var fc = snap.first_choices || {};
    var fcByModel = {};
    (fc.surfaces || []).forEach(function (s) { fcByModel[s.model_id] = s; });
    var cardResById = {};
    (result.cards || []).forEach(function (c) { cardResById[c.id] = c; });
    var walletRankById = {};
    (result.sorted || []).forEach(function (c, i) { walletRankById[c.id] = i + 1; });
    var surfaces = (snap.matrix && snap.matrix.surfaces) || [];
    var rows = [];
    surfaces.forEach(function (surf) {
      var f = fcByModel[surf.model_id] || null;
      var firstPick = f ? f.first : null;
      var firstRule = firstPick ? agRuleCardByName(firstPick) : null;
      var gradedBy = 'matrix';
      var card = null;
      var mentions = 0;
      var trials = 0;
      if (firstRule && cardResById[firstRule.id]) {
        gradedBy = 'first';
        card = firstRule;
        var mm = agMentionsInMatrix(firstRule.name, surf.model_id);
        if (mm) { mentions = mm.mentions; trials = mm.trials; }
      } else {
        var mt = agMatrixTopFor(surf.model_id);
        if (mt) { card = mt.card; mentions = mt.mentions; trials = mt.trials; }
      }
      if (!card || !cardResById[card.id]) return;
      var res = cardResById[card.id];
      var overall = trackedOf(card.id);
      var genrankRank = overall && overall.rank ? Number(overall.rank) : null;
      var walletRank = walletRankById[card.id] || null;
      var gap = (genrankRank && walletRank) ? (walletRank - genrankRank) : 0;
      rows.push({
        model_id: surf.model_id, name: surf.name,
        firstPick: firstPick, topName: f ? f.top_name : null, topRank: f ? f.top_rank : null,
        firstInUniverse: !!(firstRule && cardResById[firstRule.id]),
        card: card, res: res, gradedBy: gradedBy, mentions: mentions, trials: trials,
        net: res.net, walletRank: walletRank, genrankRank: genrankRank, gap: gap,
        grade: agGrade(gap, res.net), overall: overall
      });
    });
    var nets = [];
    rows.forEach(function (r) { if (nets.indexOf(r.net) < 0) nets.push(r.net); });
    nets.sort(function (a, b) { return b - a; });
    rows.forEach(function (r) {
      r.liveRank = nets.indexOf(r.net) + 1;
      r.tieCount = rows.filter(function (x) { return x.net === r.net; }).length;
    });
    rows.sort(function (a, b) {
      if (b.net !== a.net) return b.net - a.net;
      if (Math.abs(a.gap) !== Math.abs(b.gap)) return Math.abs(a.gap) - Math.abs(b.gap);
      return a.name < b.name ? -1 : (a.name > b.name ? 1 : 0);
    });
    return rows;
  }

  function agShortSpend(total) {
    if (total >= 100000 && total % 10000 === 0) return comma(total / 10000) + '만 원';
    return fmt(total);
  }

  function agMention4w(cardName) {
    var best = null;
    var qs = (state.snapshot && state.snapshot.questions) || [];
    qs.forEach(function (q) {
      (q.top || []).forEach(function (t) {
        if (!t || t.name !== cardName) return;
        if (!best || Number(t.mentions_4w || 0) > Number(best.t.mentions_4w || 0)) best = { t: t, q: q };
      });
    });
    return best;
  }

  function renderAiGrade(result) {
    var body = $('ai-grade-body');
    if (!body || !result || !result.best) return;
    var snap = state.snapshot || {};
    var w = weekMeta();
    var total = result.totalSpend;
    var best = result.best;
    var fc = snap.first_choices || null;
    var rows = agRowData(result);
    if (!fc || !fc.surfaces || !rows.length) {
      body.innerHTML = '<p class="ag-lead">이번 주 스냅샷에 AI 1순위 응답이 없어 채점표를 만들 수 없어요.</p>';
      return;
    }
    var qUrl = genrankQuestionUrl(fc.slug);
    var catUrl = genrankCategoryUrl();
    var spendShort = agShortSpend(total);
    var pid = matchingPresetId();
    var presetPrefix = '';
    if (pid) {
      var preset = findPreset(pid);
      if (preset && preset.label) presetPrefix = String(preset.label).split('·')[0].trim() + ' ';
    }

    // ── 1. 이 지갑의 1등 AI 한 문장 ──
    var topNet = rows[0].net;
    var worst = rows[rows.length - 1];
    var topRows = rows.filter(function (r) { return r.net === topNet; });
    var topCardName = topRows[0].card.name;
    var topAis = topRows.map(function (r) { return shortModelName(r.name); }).join('·');
    var worstAis = rows.filter(function (r) { return r.card.id === worst.card.id; }).map(function (r) { return shortModelName(r.name); }).join('·');
    var bestPickCount = rows.filter(function (r) { return r.card.id === best.id; }).length;
    var winner;
    if (total <= 0) {
      winner = '소비를 넣으면 AI 6곳이 고른 카드의 내 지갑 1년 순혜택을 지금 바로 채점해요.';
    } else if (topNet < 0) {
      winner = presetPrefix + '월 ' + spendShort + '엔 AI ' + rows.length + '곳 채점 카드가 전부 손해 — 1등: ' + topCardName +
        ' (' + signed(topNet) + ' · AI ' + topRows.length + '곳 ' + topAis + ') · 꼴찌: ' + worst.card.name +
        ' (' + signed(worst.net) + ' · AI ' + rows.filter(function (r) { return r.card.id === worst.card.id; }).length + '곳 ' + worstAis + ')' +
        ' / 내 지갑 1위 ' + best.card.name + ' (' + signed(best.net) + ')를 픽한 AI ' + bestPickCount + '곳';
    } else {
      winner = presetPrefix + '월 ' + spendShort + ' 원픽 1등: ' + topCardName + ' (' + signed(topNet) + ' · AI ' + topRows.length + '곳 ' + topAis + ')' +
        ' / 꼴찌: ' + shortModelName(worst.name) + ' ' + worst.card.name + ' (' + signed(worst.net) + (worst.net < 0 ? ' 손해' : '') + ')' +
        ' / 내 지갑 1위 ' + best.card.name + ' (' + signed(best.net) + ')를 픽한 AI ' + bestPickCount + '곳';
    }

    // ── 2. AI 합의도 / 분열 지수 ──
    var firstSurfaces = fc.surfaces || [];
    var firstPicked = firstSurfaces.filter(function (s) { return !!s.first; });
    var firstNames = [];
    firstPicked.forEach(function (s) { if (firstNames.indexOf(s.first) < 0) firstNames.push(s.first); });
    var distinctFirst = (fc.distinct_first && fc.distinct_first.length) ? fc.distinct_first.length : firstNames.length;
    var maxFirst = 0;
    firstNames.forEach(function (nm) {
      var n = firstPicked.filter(function (s) { return s.first === nm; }).length;
      if (n > maxFirst) maxFirst = n;
    });
    var consensusFirst = Math.round(maxFirst / Math.max(1, firstSurfaces.length) * 100);
    var gradedNames = [];
    rows.forEach(function (r) { if (gradedNames.indexOf(r.card.id) < 0) gradedNames.push(r.card.id); });
    var topGroupCount = rows.filter(function (r) { return r.card.id === topRows[0].card.id; }).length;
    var consensusGraded = Math.round(topGroupCount / rows.length * 100);
    var consensus = 'AI 합의도 — 1순위를 낸 ' + firstPicked.length + '곳이 ' + distinctFirst + '갈래로 분열(합의도 ' + consensusFirst + '%) · 우리 8장 4주 최다 언급은 ' +
      gradedNames.length + '갈래(' + topCardName + ' ' + topGroupCount + '곳 · 합의도 ' + consensusGraded + '%) · 내 지갑 1위를 픽한 AI ' + bestPickCount + '곳';

    // ── 3. AI 6곳 채점표 행 ──
    var listHtml = rows.map(function (r) {
      var rankTxt = r.liveRank + '위' + (r.tieCount > 1 ? ' 공동' : '');
      var pickHtml;
      if (r.firstPick) {
        pickHtml = '<b>' + esc(r.firstPick) + '</b> <span class="ag-tag ' + (r.firstInUniverse ? 'ag-in' : 'ag-out') + '">' + (r.firstInUniverse ? '우리 8장 안' : '계산 범위 밖') + '</span>';
      } else if (r.topRank && r.topName) {
        pickHtml = '1순위 없음 · ' + esc(String(r.topRank)) + '위부터 <b>' + esc(r.topName) + '</b> <span class="ag-tag ag-out">계산 범위 밖</span>';
      } else {
        pickHtml = '카드 이름 없음 <span class="ag-tag">1순위 없음</span>';
      }
      var cardHow = r.gradedBy === 'first'
        ? '1순위 픽 그대로' + (r.mentions > 0 ? ' · 4주 ' + esc(String(r.mentions)) + '/' + esc(String(r.trials)) : '')
        : '4주 최다 언급 ' + esc(String(r.mentions)) + '/' + esc(String(r.trials)) + ' (우리 8장 중)';
      var gapTxt;
      if (r.gap > 0) gapTxt = 'Δ +' + r.gap + ' <span class="ag-gapnote">(AI 순위보다 내 지갑에서 ' + r.gap + '칸 아래)</span>';
      else if (r.gap < 0) gapTxt = 'Δ −' + Math.abs(r.gap) + ' <span class="ag-gapnote">(AI 순위보다 내 지갑에서 ' + Math.abs(r.gap) + '칸 위)</span>';
      else gapTxt = 'Δ 0 <span class="ag-gapnote">(순위 같음)</span>';
      var entUrl = r.overall && r.overall.slug ? genrankEntityUrl(r.overall.slug) : catUrl;
      var entTxt = 'GenRank ' + w.label + ' ' + r.card.name + ' 페이지 ↗';
      return '<li class="ai-grade-row" data-model-id="' + esc(r.model_id) + '" data-graded-card="' + esc(r.card.id) + '" data-grade="' + esc(r.grade.letter) + '" data-net="' + esc(String(Math.round(r.net))) + '">' +
        '<div class="ag-top">' +
          '<span class="ag-rank num">' + esc(rankTxt) + '</span> ' +
          '<span class="ag-name">' + esc(r.name) + '</span> ' +
          '<span class="ag-badge ' + r.grade.cls + '">' + esc(r.grade.letter + ' ' + r.grade.label) + '</span>' +
          '<span class="ag-net num' + (r.net < 0 ? ' neg' : '') + '">' + esc(signed(r.net)) + '</span>' +
        '</div>' +
        '<p class="ag-line ag-pick"><span class="ag-k">1순위 픽</span> ' + pickHtml + ' <a class="ag-src finding-src" href="' + esc(qUrl) + '" target="_blank" rel="noopener">GenRank.com 질문 응답 ↗</a></p>' +
        '<p class="ag-line ag-card"><span class="ag-k">채점 카드</span> <b>' + esc(r.card.name) + '</b> <span class="ag-tag">' + cardHow + '</span> · <a class="ag-src finding-src" href="' + esc(entUrl) + '" target="_blank" rel="noopener">' + esc(entTxt) + '</a></p>' +
        '<p class="ag-line ag-gap num"><span class="ag-k">GenRank ' + esc(String(r.genrankRank || '-')) + '위 → 내 지갑 ' + esc(String(r.walletRank || '-')) + '위</span> · <span class="ag-gap">' + gapTxt + '</span></p>' +
      '</li>';
    }).join('');
    var listHtmlWrap = '<ol class="ai-grade-list" id="ai-grade-list">' + listHtml + '</ol>';

    // ── 4. 4주 추이: 어떤 AI 추천이 흔들렸나 (GenRank API history.series 최근 4주 · questions[].top) ──
    var series = (snap.history && snap.history.series) || [];
    var trendCards = [];
    rows.forEach(function (r) {
      if (trendCards.some(function (x) { return x.id === r.card.id; })) return;
      var ais = rows.filter(function (x) { return x.card.id === r.card.id; }).map(function (x) { return shortModelName(x.name); }).join('·');
      trendCards.push({ id: r.card.id, name: r.card.name, aiCount: rows.filter(function (x) { return x.card.id === r.card.id; }).length, ais: ais, best: r.card.id === best.id });
    });
    if (!trendCards.some(function (x) { return x.id === best.id; })) trendCards.push({ id: best.id, name: best.card.name, aiCount: 0, ais: '', best: true });
    var trendRows = [];
    var swing = null;
    var trendStart = '';
    var trendEnd = '';
    trendCards.forEach(function (tc) {
      var s = null;
      for (var i = 0; i < series.length; i += 1) if (agNormName(series[i].name) === agNormName(tc.name)) { s = series[i]; break; }
      if (!s || !s.points || s.points.length < 4) return;
      var pts = s.points.slice(-4);
      var p0 = pts[0]; var p1 = pts[pts.length - 1];
      trendStart = p0.week_start; trendEnd = p1.week_start;
      var dScore = Math.round((Number(p1.score) - Number(p0.score)) * 10) / 10;
      var dScoreTxt = (dScore > 0 ? '+' : dScore < 0 ? '−' : '') + (Math.abs(dScore).toFixed(1)) + '점';
      var rankTxt2 = p0.rank === p1.rank ? p1.rank + '위 유지' : p0.rank + '위→' + p1.rank + '위';
      var seq = pts.map(function (p) { return Number(p.score).toFixed(1); }).join(' → ') + '점';
      var m4 = agMention4w(tc.name);
      var label = tc.aiCount > 0 ? 'AI ' + tc.aiCount + '곳 ' + tc.ais : '내 지갑 1위';
      var mentionTxt = m4 ? ' · 4주 언급 ' + m4.t.mentions_4w + '회·1순위 ' + m4.t.first_place + '회' : '';
      if (!swing || Math.abs(dScore) > Math.abs(swing.dScore)) swing = { name: tc.name, label: label, dScore: dScore, dScoreTxt: dScoreTxt, rankTxt: rankTxt2, best: tc.best };
      trendRows.push('<li class="ag-trend-row"><b>' + esc(tc.name) + '</b> (' + esc(label) + ') — <span class="num">' + esc(seq) + '</span> · ' + esc(rankTxt2) + ' · 4주 ' + esc(dScoreTxt) + esc(mentionTxt) + '</li>');
    });
    var trendHtml = '';
    if (trendRows.length) {
      var mw = snap.matrix && snap.matrix.window ? snap.matrix.window : null;
      trendHtml = '<div id="ai-grade-trend" class="ai-grade-trend">' +
        '<p class="ag-trend-title">4주 추이 — 어떤 AI 추천이 흔들렸나</p>' +
        '<ul class="ag-trend-list">' + trendRows.join('') + '</ul>' +
        (swing ? '<p id="ai-grade-swing" class="ag-trend-note">4주 동안 가장 크게 흔들린 추천: ' + esc(swing.name) + ' (' + esc(swing.label) + ') — ' + esc(swing.dScoreTxt) + ' · ' + esc(swing.rankTxt) + '</p>' : '') +
        '<p id="ai-grade-trend-src" class="ag-src-line">출처: GenRank API <code>history.series</code> 최근 4주(' + esc(trendStart) + '~' + esc(trendEnd) + ')' +
        (mw ? ' · <code>matrix</code> 4주 창(' + esc(mw.from_week) + '~' + esc(mw.to_week) + ')' : '') +
        ' · <a class="finding-src" href="' + esc(catUrl) + '" target="_blank" rel="noopener">GenRank.com 신용카드 4주 데이터 보기 ↗</a></p>' +
      '</div>';
    }

    // ── 5. 데이터 필드 · 원문 링크 ──
    var fields = '<p id="ai-grade-fields" class="ag-fields">GenRank API 필드: <code>first_choices.surfaces[].first</code> · <code>matrix.rows[].cells[].mentions</code> · <code>tracked_overall[].rank</code> · <code>questions[].top[].mentions_4w</code> · <code>history.series</code> · <code>citations.source_mix</code> — 측정 주 ' + esc(w.label) + ' (' + esc(w.start) + ')</p>' +
      '<p class="ag-links"><a id="ai-grade-q-link" class="genrank-page-link" href="' + esc(qUrl) + '" target="_blank" rel="noopener">GenRank 질문 ‘' + esc(fc.question || fc.slug) + '’ 원문 보기 ↗</a> · <a id="ai-grade-cat-link" class="genrank-page-link" href="' + esc(catUrl) + '" target="_blank" rel="noopener">GenRank.com 신용카드 실시간 벤치마크 보기 ↗</a></p>';

    body.innerHTML =
      '<p id="ai-grade-winner" class="ai-grade-winner">' + esc(winner) + '</p>' +
      '<p id="ai-grade-consensus" class="ai-grade-consensus num">' + esc(consensus) + '</p>' +
      listHtmlWrap +
      trendHtml +
      fields;
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
