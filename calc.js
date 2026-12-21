/* 첫 카드 손익계산서 — 순수 계산 함수.
 *
 * data/card-rules.json 의 규칙(연회비·전월실적·구간별 월 한도·항목별 할인/적립률)을
 * 사용자의 월 소비에 적용해 카드별 '월 혜택 → 연간 혜택 → 연회비 차감 = 연간 순혜택'을
 * 원(₩) 단위로 계산한다.
 *
 * 브라우저에서는 window.FirstCardCalc, Node 에서는 module.exports 로도 쓸 수 있다.
 */
(function (root) {
  'use strict';

  function sumCategory(spend, categories) {
    var total = 0;
    for (var i = 0; i < categories.length; i += 1) {
      total += Number(spend[categories[i]] || 0);
    }
    return total;
  }

  function tierCap(tiers, eligibleSpend) {
    if (!tiers || !tiers.length) return null;
    for (var i = 0; i < tiers.length; i += 1) {
      var t = tiers[i];
      var maxOk = t.max === null || t.max === undefined || eligibleSpend <= t.max;
      if (eligibleSpend >= t.min && maxOk) return Number(t.cap || 0);
    }
    return 0;
  }

  function computeGroup(group, spend, eligibleSpend, performanceMet, assumptions) {
    var rawSum = 0;
    var lines = [];
    var rules = group.rules || [];
    for (var i = 0; i < rules.length; i += 1) {
      var rule = rules[i];
      var base = sumCategory(spend, rule.categories || []);
      var share = rule.assumed_share === undefined ? 1 : Number(rule.assumed_share);
      var amount = 0;
      var kind = rule.kind || 'percent';
      if (kind === 'per_liter') {
        var price = Number(rule.assumed_price_per_liter || assumptions.fuel_price_per_liter || 1700);
        var liters = (base * share) / price;
        amount = liters * Number(rule.won_per_liter || 0);
      } else if (kind === 'tiered_benefit') {
        var firstRate = Number(rule.first_rate || 0);
        var firstCap = Number(rule.first_cap || 0);
        var thenRate = Number(rule.then_rate || 0);
        var capReachedAt = firstRate > 0 ? firstCap / firstRate : 0;
        var firstPart = Math.min(base * firstRate, firstCap);
        var remainder = Math.max(0, base - capReachedAt);
        amount = firstPart + remainder * thenRate;
      } else {
        amount = base * Number(rule.rate || 0) * share;
      }
      var ruleCap = rule.monthly_cap === undefined || rule.monthly_cap === null ? null : Number(rule.monthly_cap);
      var afterRuleCap = ruleCap === null ? amount : Math.min(amount, ruleCap);
      rawSum += afterRuleCap;
      lines.push({
        label: rule.label,
        base: Math.round(base),
        rate: rule.rate === undefined ? null : rule.rate,
        share: share,
        kind: kind,
        amount: Math.round(afterRuleCap),
        rawAmount: Math.round(amount),
        ruleCap: ruleCap,
        ruleCapApplied: ruleCap !== null && amount > ruleCap,
        perTxCap: rule.per_tx_cap === undefined ? null : Number(rule.per_tx_cap),
        wonPerLiter: rule.won_per_liter === undefined ? null : Number(rule.won_per_liter),
        pricePerLiter: kind === 'per_liter' ? Number(rule.assumed_price_per_liter || assumptions.fuel_price_per_liter || 1700) : null,
        firstRate: rule.first_rate === undefined ? null : Number(rule.first_rate),
        firstCap: rule.first_cap === undefined ? null : Number(rule.first_cap),
        thenRate: rule.then_rate === undefined ? null : Number(rule.then_rate),
        note: rule.note || ''
      });
    }
    var cap = null;
    if (group.cap_tiers) cap = tierCap(group.cap_tiers, eligibleSpend);
    else if (group.monthly_cap !== undefined && group.monthly_cap !== null) cap = Number(group.monthly_cap);
    var afterCap = cap === null ? rawSum : Math.min(rawSum, cap);
    var gated = group.gated !== false;
    var paid = !gated || performanceMet;
    var amountFinal = paid ? afterCap : 0;
    return {
      id: group.id,
      label: group.label,
      gated: gated,
      paid: paid,
      raw: Math.round(rawSum),
      cap: cap,
      capApplied: cap !== null && rawSum > cap,
      amount: Math.round(amountFinal),
      lines: lines,
      note: group.note || ''
    };
  }

  function computeCard(card, spend, opts) {
    var assumptions = (opts && opts.assumptions) || {};
    var mode = (opts && opts.performance) || 'yes';
    var perf = card.performance || { threshold: 0, excluded_categories: [] };
    var threshold = Number(perf.threshold || 0);
    var excluded = perf.excluded_categories || [];
    var totalSpend = 0;
    var keys = Object.keys(spend || {});
    for (var i = 0; i < keys.length; i += 1) totalSpend += Number(spend[keys[i]] || 0);
    var excludedSpend = sumCategory(spend, excluded);
    var eligibleSpend = totalSpend - excludedSpend;

    var enough = threshold === 0 ? true : eligibleSpend >= threshold;
    var monthsCounted;
    if (threshold === 0) {
      monthsCounted = 12;
    } else if (!enough) {
      monthsCounted = 0;
    } else if (mode === 'no') {
      monthsCounted = 0;
    } else if (mode === 'half') {
      monthsCounted = 6;
    } else {
      monthsCounted = 12;
    }
    var performanceMet = threshold === 0 ? true : (enough && mode !== 'no');

    var groups = card.groups || [];
    var breakdown = [];
    var monthlyBenefit = 0;
    for (var g = 0; g < groups.length; g += 1) {
      var res = computeGroup(groups[g], spend, eligibleSpend, performanceMet, assumptions);
      breakdown.push(res);
      monthlyBenefit += res.amount;
    }
    monthlyBenefit = Math.round(monthlyBenefit);
    var annualBenefit = monthlyBenefit * monthsCounted;
    var annualFee = Number(card.annual_fee || 0);
    var net = annualBenefit - annualFee;
    return {
      id: card.id,
      card: card,
      totalSpend: totalSpend,
      eligibleSpend: eligibleSpend,
      excludedSpend: excludedSpend,
      threshold: threshold,
      enoughForThreshold: enough,
      performanceMet: performanceMet,
      monthsCounted: monthsCounted,
      monthlyBenefit: monthlyBenefit,
      annualBenefit: annualBenefit,
      annualFee: annualFee,
      net: net,
      monthlyNetAverage: Math.round(net / 12),
      breakdown: breakdown
    };
  }

  function computeAll(rules, spend, performanceMode, options) {
    options = options || {};
    var assumptions = Object.assign({}, (rules.meta && rules.meta.assumptions) || {}, options.assumptions || {});
    var cards = (rules.cards || []).map(function (card) {
      return computeCard(card, spend, { assumptions: assumptions, performance: performanceMode || 'yes' });
    });
    var rankByCard = options.genrankRankById || {};
    cards.forEach(function (c) {
      c.genrankRank = rankByCard[c.id] === undefined ? null : rankByCard[c.id];
    });
    var sorted = cards.slice().sort(function (a, b) {
      if (b.net !== a.net) return b.net - a.net;
      if (b.annualBenefit !== a.annualBenefit) return b.annualBenefit - a.annualBenefit;
      var ra = a.genrankRank === null ? 999 : a.genrankRank;
      var rb = b.genrankRank === null ? 999 : b.genrankRank;
      return ra - rb;
    });
    var best = sorted[0] || null;
    var aiTop = null;
    for (var i = 0; i < cards.length; i += 1) {
      if (cards[i].genrankRank === 1) { aiTop = cards[i]; break; }
    }
    if (!aiTop && options.aiTopId) {
      aiTop = cards.filter(function (c) { return c.id === options.aiTopId; })[0] || null;
    }
    if (!aiTop) aiTop = best;
    var verdict = 'even';
    if (aiTop) verdict = aiTop.net > 0 ? 'gain' : (aiTop.net < 0 ? 'loss' : 'even');
    var totalSpend = 0;
    var spendKeys = Object.keys(spend || {});
    for (var s = 0; s < spendKeys.length; s += 1) totalSpend += Number(spend[spendKeys[s]] || 0);
    return {
      cards: cards,
      sorted: sorted,
      best: best,
      bestId: best ? best.id : null,
      aiTop: aiTop,
      aiTopId: aiTop ? aiTop.id : null,
      verdict: verdict,
      deltaVsBest: (best && aiTop) ? (best.net - aiTop.net) : 0,
      totalSpend: totalSpend,
      performanceMode: performanceMode || 'yes',
      assumptions: assumptions
    };
  }

  var api = { computeCard: computeCard, computeAll: computeAll, tierCap: tierCap };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.FirstCardCalc = api;
})(typeof window !== 'undefined' ? window : globalThis);
