(function () {
  'use strict';

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function fmtUsd(n) {
    var sign = n < 0 ? '-' : '';
    return sign + '$' + Math.round(Math.abs(n)).toLocaleString('en-US');
  }
  function val(id, d) {
    var el = document.getElementById(id);
    if (!el) return d;
    var n = Number(el.value);
    return isFinite(n) ? n : d;
  }
  function sval(id, d) {
    var el = document.getElementById(id);
    return el ? String(el.value || d) : d;
  }
  function set(id, t) {
    var el = document.getElementById(id);
    if (el) el.textContent = t;
  }

  function drawBars(svg, items, opts) {
    if (!svg) return;
    opts = opts || {};
    var W = 720, H = 230, padL = opts.padL || 170, padR = 110, padT = 18, padB = 18;
    var maxV = 1;
    items.forEach(function (it) { if (Math.abs(it.val) > maxV) maxV = Math.abs(it.val); });
    var rowH = (H - padT - padB) / Math.max(1, items.length);
    var out = [];
    items.forEach(function (it, i) {
      var y = padT + i * rowH + 6;
      var bh = Math.max(20, rowH - 14);
      var bw = Math.max(6, (Math.abs(it.val) / maxV) * (W - padL - padR));
      var col = it.color || '#184C3B';
      out.push('<text x="' + (padL - 10) + '" y="' + (y + bh * 0.65).toFixed(1) + '" text-anchor="end" font-size="13" font-weight="600" fill="#10202E">' + esc(it.label) + '</text>');
      out.push('<rect x="' + padL + '" y="' + y.toFixed(1) + '" width="' + (W - padL - padR) + '" height="' + bh.toFixed(1) + '" rx="4" fill="#EFECE5"/>');
      out.push('<rect x="' + padL + '" y="' + y.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + bh.toFixed(1) + '" rx="4" fill="' + col + '"/>');
      out.push('<text x="' + (padL + bw + 8).toFixed(1) + '" y="' + (y + bh * 0.65).toFixed(1) + '" font-size="13" font-weight="700" fill="#10202E">' + esc(it.text) + '</text>');
    });
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    svg.innerHTML = out.join('');
  }

  function drawDualLine(svg, xLabels, sA, sB, opts) {
    if (!svg) return;
    opts = opts || {};
    var W = 720, H = 240, padL = 78, padR = 24, padT = 20, padB = 34;
    var all = sA.concat(sB || []);
    var minV = opts.minZero ? 0 : Math.min.apply(null, all) * 0.94;
    var maxV = Math.max.apply(null, all.concat([1])) * 1.08;
    if (maxV <= minV) maxV = minV + 10;
    var n = Math.max(2, xLabels.length);
    function xAt(i) { return padL + (i / (n - 1)) * (W - padL - padR); }
    function yAt(v) { return H - padB - ((v - minV) / (maxV - minV)) * (H - padT - padB); }
    var out = [];
    for (var g = 0; g <= 4; g++) {
      var gv = minV + ((maxV - minV) / 4) * g, gy = yAt(gv).toFixed(1);
      out.push('<line x1="' + padL + '" y1="' + gy + '" x2="' + (W - padR) + '" y2="' + gy + '" stroke="#E7E2D8" stroke-width="1"/>');
      var lbl = opts.yFmt ? opts.yFmt(gv) : fmtUsd(gv);
      out.push('<text x="' + (padL - 8) + '" y="' + (Number(gy) + 4) + '" text-anchor="end" font-size="11" fill="#4A5968">' + esc(lbl) + '</text>');
    }
    xLabels.forEach(function (xl, i) {
      if (xLabels.length <= 12 || i % 2 === 0 || i === xLabels.length - 1) {
        out.push('<text x="' + xAt(i).toFixed(1) + '" y="' + (H - 10) + '" text-anchor="middle" font-size="11" fill="#4A5968">' + esc(xl) + '</text>');
      }
    });
    if (sB && sB.length) {
      out.push('<polyline fill="none" stroke="' + (opts.colorB || '#9B2C2C') + '" stroke-width="2.5" stroke-dasharray="6,4" points="' + sB.map(function (v, i) { return xAt(i).toFixed(1) + ',' + yAt(v).toFixed(1); }).join(' ') + '"/>');
    }
    out.push('<polyline fill="none" stroke="' + (opts.colorA || '#184C3B') + '" stroke-width="3.2" points="' + sA.map(function (v, i) { return xAt(i).toFixed(1) + ',' + yAt(v).toFixed(1); }).join(' ') + '"/>');
    sA.forEach(function (v, i) {
      out.push('<circle cx="' + xAt(i).toFixed(1) + '" cy="' + yAt(v).toFixed(1) + '" r="3.5" fill="' + (opts.colorA || '#184C3B') + '"/>');
    });
    svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    svg.innerHTML = out.join('');
  }

  function runCalc(slug, userTriggered) {
    var svg = document.getElementById('dcCalcSvg');

    if (slug === 'roth-conversion-ladder-62') {
      var tradBal = Math.max(50000, val('inA', 750000));
      var annConv = Math.max(10000, val('inB', 65000));
      var effRate = Math.max(10, Math.min(37, val('inC', 18))) / 100;
      var yrs = 11; // ages 62 to 72 (11 tax years before age 73 RMD)
      var totalConv = Math.min(tradBal, annConv * yrs);
      var estTaxNow = totalConv * effRate;
      // Simplified RMD reduction estimate at age 73 (IRS Uniform Lifetime divisor 26.5)
      var tradLeftNoConv = tradBal * Math.pow(1.055, yrs);
      var tradLeftWithConv = Math.max(0, tradBal - totalConv) * Math.pow(1.055, yrs);
      var rmdNo = tradLeftNoConv / 26.5;
      var rmdWith = tradLeftWithConv / 26.5;
      var rmdDrop = Math.max(0, rmdNo - rmdWith);
      set('k1', fmtUsd(totalConv));
      set('k2', fmtUsd(estTaxNow));
      set('k3', fmtUsd(rmdDrop) + '/yr lower');
      set('dcNote', 'Converting ' + fmtUsd(annConv) + '/yr from age 62 through 72 shifts ' + fmtUsd(totalConv) + ' out of Traditional IRA taxation before age-73 RMDs begin. Each rung makes converted principal available tax-free after its 5-year holding rule (first rung ready at age 67), trimming projected Year-1 RMD from ' + fmtUsd(rmdNo) + ' to ' + fmtUsd(rmdWith) + '.');
      drawBars(svg, [
        { label: 'Age-73 RMD (No Ladder)', val: rmdNo, text: fmtUsd(rmdNo) + '/yr', color: '#9B2C2C' },
        { label: 'Age-73 RMD (With Ladder)', val: Math.max(500, rmdWith), text: fmtUsd(rmdWith) + '/yr', color: '#184C3B' },
        { label: 'Est. Tax Paid (11 yrs)', val: estTaxNow / yrs, text: fmtUsd(estTaxNow / yrs) + '/yr avg', color: '#8F6828' }
      ]);

    } else if (slug === 'social-security-62-vs-67-breakeven') {
      var pia67 = Math.max(800, val('inA', 3000));
      var cola = Math.max(0, Math.min(6, val('inB', 2.5))) / 100;
      var lifeAge = Math.max(72, Math.min(100, val('inC', 86)));
      var mo62 = pia67 * 0.70; // SSA statutory 30% reduction for 60 months early (born 1960+)
      var ages = [], cum62 = [], cum67 = [];
      var t62 = 0, t67 = 0, breakAge = 0;
      for (var a = 62; a <= lifeAge; a++) {
        var factor = Math.pow(1 + cola, a - 62);
        t62 += mo62 * 12 * factor;
        if (a >= 67) {
          t67 += pia67 * 12 * factor;
        }
        ages.push(String(a));
        cum62.push(Math.round(t62));
        cum67.push(Math.round(t67));
        if (!breakAge && t67 >= t62 && a >= 67) {
          breakAge = a;
        }
      }
      var diffAtLife = t67 - t62;
      set('k1', fmtUsd(mo62) + ' vs ' + fmtUsd(pia67));
      set('k2', breakAge ? ('Age ' + breakAge) : ('After ' + lifeAge));
      set('k3', (diffAtLife >= 0 ? '+' : '') + fmtUsd(diffAtLife));
      set('dcNote', 'Claiming at 62 locks in a 30% permanent reduction (' + fmtUsd(mo62) + '/mo vs ' + fmtUsd(pia67) + '/mo at FRA 67, born 1960+). With a ' + (cola * 100).toFixed(1) + '% COLA assumption, waiting until 67 catches up around age ' + (breakAge || (lifeAge + '+')) + ' and adds ' + fmtUsd(diffAtLife) + ' by age ' + lifeAge + ', plus a 42.9% higher survivor base.');
      drawDualLine(svg, ages, cum67, cum62, {
        minZero: true,
        colorA: '#184C3B',
        colorB: '#8F6828',
        yFmt: function (v) { return '$' + Math.round(v / 1000) + 'k'; }
      });

    } else if (slug === 'irmaa-2026-bracket-cliff') {
      var magi = Math.max(0, val('inA', 210000));
      var extraInc = Math.max(0, val('inB', 15000));
      var status = sval('inC', 'mfj');
      var totalMagi = magi + extraInc;
      // Official CMS 2026 IRMAA Brackets (2024 MAGI lookback)
      // Standard 2026 Part B = $202.90/mo; Part D IRMAA surcharges = 0, 14.50, 37.50, 60.40, 83.30, 91.00
      var tiers = status === 'single'
        ? [
            { max: 109000, partB: 202.90, partD: 0.00, name: 'Tier 0 (Standard)' },
            { max: 137000, partB: 284.10, partD: 14.50, name: 'Tier 1 IRMAA' },
            { max: 171000, partB: 405.80, partD: 37.50, name: 'Tier 2 IRMAA' },
            { max: 205000, partB: 527.50, partD: 60.40, name: 'Tier 3 IRMAA' },
            { max: 500000, partB: 649.20, partD: 83.30, name: 'Tier 4 IRMAA' },
            { max: 99999999, partB: 689.90, partD: 91.00, name: 'Tier 5 IRMAA' }
          ]
        : [
            { max: 218000, partB: 202.90, partD: 0.00, name: 'Tier 0 (Standard)' },
            { max: 274000, partB: 284.10, partD: 14.50, name: 'Tier 1 IRMAA' },
            { max: 342000, partB: 405.80, partD: 37.50, name: 'Tier 2 IRMAA' },
            { max: 410000, partB: 527.50, partD: 60.40, name: 'Tier 3 IRMAA' },
            { max: 750000, partB: 649.20, partD: 83.30, name: 'Tier 4 IRMAA' },
            { max: 99999999, partB: 689.90, partD: 91.00, name: 'Tier 5 IRMAA' }
          ];
      function findTier(inc) {
        for (var i = 0; i < tiers.length; i++) {
          if (inc <= tiers[i].max) return { idx: i, t: tiers[i] };
        }
        return { idx: tiers.length - 1, t: tiers[tiers.length - 1] };
      }
      var baseT = findTier(magi);
      var newT = findTier(totalMagi);
      var people = status === 'mfj' ? 2 : 1;
      var baseSurYr = ((baseT.t.partB - 202.90) + baseT.t.partD) * 12 * people;
      var newSurYr = ((newT.t.partB - 202.90) + newT.t.partD) * 12 * people;
      var nextCliff = newT.idx < tiers.length - 1 ? tiers[newT.idx].max : 0;
      var roomToNext = nextCliff ? Math.max(0, nextCliff - totalMagi) : 0;
      var cliffTriggered = newT.idx > baseT.idx;

      set('k1', newT.t.name);
      set('k2', fmtUsd(newSurYr) + '/yr');
      set('k3', nextCliff ? (fmtUsd(roomToNext) + ' buffer') : 'Top Tier');
      set('dcNote', (cliffTriggered ? 'ALERT: Adding ' + fmtUsd(extraInc) + ' crosses an IRMAA cliff (' + baseT.t.name + ' -> ' + newT.t.name + '), raising combined 2026 Part B + Part D surcharges from ' + fmtUsd(baseSurYr) + '/yr to ' + fmtUsd(newSurYr) + '/yr (' + people + (people === 2 ? ' spouses' : ' filer') + ').' : 'Combined MAGI of ' + fmtUsd(totalMagi) + ' stays inside ' + newT.t.name + ' (surcharge ' + fmtUsd(newSurYr) + '/yr). You have ' + fmtUsd(roomToNext) + ' left before crossing the ' + fmtUsd(nextCliff) + ' cliff.'));
      drawBars(svg, [
        { label: 'Before Extra Income', val: Math.max(100, baseSurYr), text: fmtUsd(baseSurYr) + '/yr', color: '#4A5968' },
        { label: 'With Extra Income', val: Math.max(100, newSurYr), text: fmtUsd(newSurYr) + '/yr', color: cliffTriggered ? '#9B2C2C' : '#184C3B' },
        { label: '2026 Standard Part B', val: 202.90 * 12 * people, text: fmtUsd(202.90 * 12 * people) + '/yr base', color: '#8F6828' }
      ]);

    } else if (slug === '4-percent-rule-bear-market-start') {
      var port = Math.max(100000, val('inA', 1000000));
      var wRate = Math.max(2, Math.min(8, val('inB', 4.0))) / 100;
      var y1Drop = Math.max(5, Math.min(55, val('inC', 28))) / 100;
      var annDraw = port * wRate;
      var rets = [-y1Drop, -0.06, 0.14, 0.12, 0.09, 0.07, 0.07, 0.07, 0.07, 0.07];
      // Path A: 100% equities (forced selling during Year 1-2 bear market)
      // Path B: 24-month SGOV cash cushion (~3.64% yield), equities untouched during Years 1-2
      var bNo = port;
      var cashB = Math.min(port * 0.25, annDraw * 2);
      var eqB = port - cashB;
      var yrs = ['Y0'], sNo = [Math.round(port)], sBuf = [Math.round(port)];
      for (var y = 0; y < rets.length; y++) {
        var drawY = annDraw * Math.pow(1.03, y);
        bNo = Math.max(0, bNo * (1 + rets[y]) - drawY);
        eqB = eqB * (1 + rets[y]);
        cashB = cashB * 1.0364;
        if (rets[y] < 0 && cashB >= drawY) {
          cashB -= drawY;
        } else if (rets[y] < 0 && cashB > 0) {
          var rem = drawY - cashB;
          cashB = 0;
          eqB = Math.max(0, eqB - rem);
        } else {
          eqB = Math.max(0, eqB - drawY);
          // Refill cushion gently in positive years up to 2x draw
          var targetCash = drawY * 2;
          if (cashB < targetCash && eqB > targetCash) {
            var topUp = Math.min(targetCash - cashB, eqB * 0.05);
            cashB += topUp;
            eqB -= topUp;
          }
        }
        yrs.push('Y' + (y + 1));
        sNo.push(Math.round(bNo));
        sBuf.push(Math.round(eqB + cashB));
      }
      var endNo = sNo[sNo.length - 1];
      var endBuf = sBuf[sBuf.length - 1];
      var saved = endBuf - endNo;
      set('k1', fmtUsd(endBuf));
      set('k2', fmtUsd(endNo));
      set('k3', (saved >= 0 ? '+' : '') + fmtUsd(saved));
      set('dcNote', 'Starting a ' + (wRate * 100).toFixed(1) + '% (' + fmtUsd(annDraw) + '/yr) withdrawal plan into a -' + Math.round(y1Drop * 100) + '% Year-1 crash locks in permanent share depletion without a cash buffer. Spending a 24-month SGOV reserve during down years preserves ' + fmtUsd(saved) + ' more portfolio value by Year 10.');
      drawDualLine(svg, yrs, sBuf, sNo, {
        minZero: true,
        colorA: '#184C3B',
        colorB: '#9B2C2C',
        yFmt: function (v) { return '$' + Math.round(v / 1000) + 'k'; }
      });

    } else if (slug === 'treasury-ladder-vs-sgov-yield') {
      var cash = Math.max(10000, val('inA', 150000));
      var tbillY = Math.max(0.5, Math.min(8, val('inB', 3.85))) / 100;
      var stateTax = Math.max(0, Math.min(14, val('inC', 6.5))) / 100;
      var fedTax = 0.22;
      // Direct T-Bill Ladder: 0.00% ER, ~5 days/yr reinvestment friction (0.05% drag)
      // SGOV ETF: 0.09% ER, ~96% state-tax-exempt Treasury interest, T+1 daily liquidity
      // High-Yield Bank Savings: taxable at BOTH federal + state
      var sgovNetY = Math.max(0, tbillY - 0.0009);
      var ladderNetY = Math.max(0, tbillY - 0.0005);
      var bankY = Math.max(0, tbillY - 0.0035);
      var afterLadder = cash * ladderNetY * (1 - fedTax);
      var afterSgov = cash * sgovNetY * (1 - fedTax - stateTax * 0.04);
      var afterBank = cash * bankY * (1 - fedTax - stateTax);
      var stateTaxSaved = afterSgov - afterBank;
      var erGap = Math.abs(afterLadder - afterSgov);
      set('k1', fmtUsd(afterSgov) + '/yr');
      set('k2', fmtUsd(afterLadder) + '/yr');
      set('k3', '+' + fmtUsd(Math.max(0, stateTaxSaved)) + ' vs HYSA');
      set('dcNote', 'On ' + fmtUsd(cash) + ' in a ' + (stateTax * 100).toFixed(1) + '% state-tax bracket, both a direct Treasury ladder (' + fmtUsd(afterLadder) + '/yr after-tax) and SGOV (' + fmtUsd(afterSgov) + '/yr after-tax, 0.09% ER) avoid state income tax on Treasury interest. The net gap between DIY ladder and daily-liquid SGOV is only ' + fmtUsd(erGap) + '/yr.');
      drawBars(svg, [
        { label: 'Direct T-Bill Ladder', val: afterLadder, text: fmtUsd(afterLadder) + '/yr net', color: '#10202E' },
        { label: 'SGOV (0.09% ER, T+1)', val: afterSgov, text: fmtUsd(afterSgov) + '/yr net', color: '#184C3B' },
        { label: 'Taxable Bank HYSA', val: afterBank, text: fmtUsd(afterBank) + '/yr net', color: '#8F6828' }
      ]);
    }
    try {
      if (typeof window !== 'undefined' && typeof CustomEvent === 'function') {
        window.dispatchEvent(new CustomEvent('dc:tom-tool-calculated', {
          detail: { group: 'A', slug: slug, userTriggered: Boolean(userTriggered) }
        }));
      }
    } catch (_ev) {}
  }

  document.addEventListener('DOMContentLoaded', function () {
    var root = document.getElementById('dcCalcRoot');
    if (!root) return;
    var slug = root.getAttribute('data-calc-id');
    ['inA', 'inB', 'inC'].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) {
        el.addEventListener('input', function () { runCalc(slug, true); });
        el.addEventListener('change', function () { runCalc(slug, true); });
      }
    });
    runCalc(slug, false);
  });
})();
