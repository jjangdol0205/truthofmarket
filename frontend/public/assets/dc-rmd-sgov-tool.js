/* Truth of Market — 2026 US RMD (Age 73-85) SGOV 3-Bucket Cash-Buffer & Sequence-Risk Engine (Strict CSP, 100% ASCII) */
(function () {
  'use strict';

  function buildCleanShareUrl(rawUrl, extraParams) {
    var base = String(rawUrl || (window.location.origin + window.location.pathname));
    var u = new URL(base);
    ['internal_check', 'owner_device', 'internal_test', 'smoke_test', 'nocache'].forEach(function (k) {
      u.searchParams.delete(k);
    });
    if (extraParams && typeof extraParams === 'object') {
      Object.keys(extraParams).forEach(function (k) {
        if (extraParams[k] !== undefined && extraParams[k] !== null && extraParams[k] !== '') {
          u.searchParams.set(k, String(extraParams[k]));
        }
      });
    }
    var vid = '';
    try {
      if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.getOrCreateVisitorProfile === 'function') {
        vid = window.DreamCompanyCRM.getOrCreateVisitorProfile().visitor_id || '';
      } else {
        vid = localStorage.getItem('dc_visitor_id') || '';
        if (!vid) {
          vid = 'v_' + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
          localStorage.setItem('dc_visitor_id', vid);
        }
      }
    } catch (_) {}
    if (vid) u.searchParams.set('ref', vid);
    if (!u.searchParams.get('utm_source')) u.searchParams.set('utm_source', 'referral');
    if (!u.searchParams.get('utm_medium')) u.searchParams.set('utm_medium', 'share');
    return u.toString();
  }
  window.__dcBuildCleanShareUrl = buildCleanShareUrl;

  function triggerOneTouchShare(div, title, text, shareUrl, toastEl, copiedMsg) {
    var cleanUrl = buildCleanShareUrl(shareUrl);
    if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.trackFunnelEvent === 'function') {
      window.DreamCompanyCRM.trackFunnelEvent(div, 'share_click', { event_meta: 'rmd_3bucket_share_card' });
    }
    function showToast(msg) {
      if (!toastEl) return;
      toastEl.textContent = msg;
      toastEl.style.display = 'block';
    }
    if (navigator.share) {
      navigator.share({ title: title, text: text, url: cleanUrl }).then(function () {
        showToast(copiedMsg);
      }).catch(function () {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(cleanUrl).then(function () { showToast(copiedMsg); }).catch(function () { showToast(cleanUrl); });
        } else {
          showToast(cleanUrl);
        }
      });
    } else if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(cleanUrl).then(function () { showToast(copiedMsg); }).catch(function () { showToast(cleanUrl); });
    } else {
      showToast(cleanUrl);
    }
    return cleanUrl;
  }

  // Official IRS Publication 590-B Appendix B, Table III (Uniform Lifetime Table, effective 2022+)
  var IRS_TABLE_III = {
    72: 27.4, 73: 26.5, 74: 25.5, 75: 24.6, 76: 23.7, 77: 22.9, 78: 22.0, 79: 21.1,
    80: 20.2, 81: 19.4, 82: 18.5, 83: 17.7, 84: 16.8, 85: 16.0, 86: 15.2, 87: 14.4,
    88: 13.7, 89: 12.9, 90: 12.2, 91: 11.5, 92: 10.8, 93: 10.1, 94: 9.5, 95: 8.9
  };

  // Historical equity sleeve drawdown references (2000-2025 total-return crisis peaks)
  var EQUITY_PROFILES = {
    conservative: { label: 'Low-Variance Study (35% SMH / 65% XLV)', smhFrac: 0.35, xlvFrac: 0.65, equityDd: 0.245 },
    balanced:     { label: 'Balanced Study (50% SMH / 50% XLV)',     smhFrac: 0.50, xlvFrac: 0.50, equityDd: 0.278 },
    growth:       { label: 'Growth Study (65% SMH / 35% XLV)',       smhFrac: 0.65, xlvFrac: 0.35, equityDd: 0.362 }
  };

  function fmtUsd(n) {
    var val = Math.round(Number(n) || 0);
    return (val < 0 ? '-$' : '$') + Math.abs(val).toLocaleString('en-US');
  }

  function setText(id, txt) {
    var el = document.getElementById(id);
    if (el) el.textContent = txt;
  }

  function setWidth(id, pct) {
    var el = document.getElementById(id);
    if (el) el.style.width = Math.max(0, Math.min(100, pct)).toFixed(1) + '%';
  }

  function renderScheduleTable(startAge, startBalance, assumedReturnPct) {
    var tbody = document.getElementById('rmdScheduleBody');
    if (!tbody) return;
    tbody.textContent = '';
    var bal = Math.max(0, startBalance);
    var r = (assumedReturnPct || 5.0) / 100;
    var cumRmd = 0;

    for (var age = 73; age <= 85; age++) {
      var div = IRS_TABLE_III[age];
      var rate = 100 / div;
      var rmd = bal / div;
      cumRmd += rmd;
      var tr = document.createElement('tr');
      if (age === startAge) {
        tr.className = 'rmd-row-active';
      }
      var cells = [
        'Age ' + age + (age === startAge ? ' (You)' : ''),
        div.toFixed(1),
        rate.toFixed(2) + '%',
        fmtUsd(bal),
        fmtUsd(rmd),
        fmtUsd(rmd / 12) + '/mo',
        fmtUsd(cumRmd)
      ];
      cells.forEach(function (val, idx) {
        var td = document.createElement('td');
        td.textContent = val;
        if (idx === 0 || idx === 4) td.style.fontWeight = '700';
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
      // Roll balance forward for illustrative table (after RMD withdrawal + steady illustrative return)
      bal = Math.max(0, (bal - rmd) * (1 + r));
    }
  }

  function calc(userTriggered) {
    var ageEl = document.getElementById('rmdAge');
    var balEl = document.getElementById('rmdBalance');
    var spendEl = document.getElementById('rmdMonthlySpend');
    var cashEl = document.getElementById('rmdCurrentCash');
    var yldEl = document.getElementById('rmdSgovYield');
    var horizonEl = document.getElementById('rmdHorizonMonths');
    var splitEl = document.getElementById('rmdEquitySplit');

    var age = Math.max(72, Math.min(95, parseInt(ageEl ? ageEl.value : '73', 10) || 73));
    var bal = Math.max(0, parseFloat(balEl ? balEl.value : '1000000') || 0);
    var spend = Math.max(0, parseFloat(spendEl ? spendEl.value : '4000') || 0);
    var cash = Math.max(0, parseFloat(cashEl ? cashEl.value : '96000') || 0);
    var yld = Math.max(0, Math.min(10, parseFloat(yldEl ? yldEl.value : '4.2') || 4.2));
    var horizonMonths = Math.max(12, Math.min(48, parseInt(horizonEl ? horizonEl.value : '24', 10) || 24));
    var splitKey = (splitEl && EQUITY_PROFILES[splitEl.value]) ? splitEl.value : 'balanced';
    var profile = EQUITY_PROFILES[splitKey];

    var div = IRS_TABLE_III[age] || 26.5;
    var rmdAnnual = bal / div;
    var rmdMonthly = rmdAnnual / 12;
    var rmdPct = bal > 0 ? (100 / div) : 0;

    // Effective monthly cash-flow need is max(household monthly withdrawal, monthly RMD)
    var effectiveMonthlyDraw = Math.max(spend, rmdMonthly);
    var targetBuffer = effectiveMonthlyDraw * horizonMonths;
    var target24 = spend * 24;
    var gap = targetBuffer - cash;
    var annualCashInterest = cash * (yld / 100);
    var coverageMonths = effectiveMonthlyDraw > 0 ? (cash / effectiveMonthlyDraw) : 0;

    // Backward-compatible KPI outputs
    setText('outDivisor', div.toFixed(1) + ' (' + rmdPct.toFixed(2) + '%)');
    setText('outRmdAnnual', fmtUsd(rmdAnnual));
    setText('outRmdMonthly', fmtUsd(rmdMonthly) + ' / mo');
    setText('outTarget24', fmtUsd(targetBuffer));
    setText('outTargetLabel', horizonMonths + '-Month SGOV Target');
    setText('outBufferStatus', gap <= 0
      ? ('Covered +' + fmtUsd(-gap) + ' surplus (' + coverageMonths.toFixed(1) + ' mos)')
      : ('Shortfall ' + fmtUsd(gap) + ' (' + coverageMonths.toFixed(1) + ' mos funded)'));
    setText('outSgovInterest', fmtUsd(annualCashInterest) + ' / yr');

    // 3-Bucket Allocation Math (SGOV Cash Buffer + XLV Healthcare + SMH Semiconductors)
    var sgovBucket = Math.min(bal, targetBuffer);
    var remainingEquity = Math.max(0, bal - sgovBucket);
    var xlvBucket = remainingEquity * profile.xlvFrac;
    var smhBucket = remainingEquity * profile.smhFrac;

    var sgovPct = bal > 0 ? (sgovBucket / bal) * 100 : 0;
    var xlvPct = bal > 0 ? (xlvBucket / bal) * 100 : 0;
    var smhPct = bal > 0 ? (smhBucket / bal) * 100 : 0;

    setText('outBucketSgov', fmtUsd(sgovBucket) + ' (' + sgovPct.toFixed(1) + '%)');
    setText('outBucketXlv', fmtUsd(xlvBucket) + ' (' + xlvPct.toFixed(1) + '%)');
    setText('outBucketSmh', fmtUsd(smhBucket) + ' (' + smhPct.toFixed(1) + '%)');
    setText('outBucketProfileNote', profile.label + ' with ' + horizonMonths + ' months of ring-fenced short-term Treasury runway.');

    setWidth('barSegSgov', sgovPct);
    setWidth('barSegXlv', xlvPct);
    setWidth('barSegSmh', smhPct);

    // Forced-Selling Sequence-of-Returns Stress Comparison
    var lossSpy = bal * 0.509;
    var lossSmh = bal * 0.746;
    var compositeDd = bal > 0 ? ((remainingEquity * profile.equityDd) / bal) : profile.equityDd;
    var loss3Bucket = remainingEquity * profile.equityDd;
    var cushionSavedVsSpy = Math.max(0, lossSpy - loss3Bucket);
    var forcedSellAvoided = effectiveMonthlyDraw * horizonMonths;

    setText('stressSpyDrop', '-' + fmtUsd(lossSpy).slice(1) + ' (-50.9%)');
    setText('stressSpyTrough', fmtUsd(bal - lossSpy));
    setText('stressSmhDrop', '-' + fmtUsd(lossSmh).slice(1) + ' (-74.6%)');
    setText('stressSmhTrough', fmtUsd(bal - lossSmh));
    setText('stress3bDrop', '-' + fmtUsd(loss3Bucket).slice(1) + ' (-' + (compositeDd * 100).toFixed(1) + '%)');
    setText('stress3bTrough', fmtUsd(bal - loss3Bucket));
    setText('stress3bSummary',
      'Historical Peak-to-Trough Cushion vs. 100% S&P 500: +' + fmtUsd(cushionSavedVsSpy) +
      ' preserved on paper, with ' + fmtUsd(forcedSellAvoided) +
      ' (' + horizonMonths + ' months) funded from SGOV instead of selling depressed shares.'
    );

    // Visual drawdown bars (normalized against -74.6% max)
    setWidth('ddBarSpy', (50.9 / 75) * 100);
    setWidth('ddBarSmh', (74.6 / 75) * 100);
    setWidth('ddBar3b', ((compositeDd * 100) / 75) * 100);

    // Dynamic 13-Row Age 73-85 Schedule
    renderScheduleTable(age, bal, 5.0);

    try {
      if (typeof window !== 'undefined' && typeof CustomEvent === 'function') {
        window.dispatchEvent(new CustomEvent('dc:tom-tool-calculated', {
          detail: { group: 'D', slug: 'rmd-sgov-buffer', userTriggered: Boolean(userTriggered) }
        }));
      }
    } catch (_ev) {}
  }

  document.addEventListener('DOMContentLoaded', function () {
    ['rmdAge', 'rmdBalance', 'rmdMonthlySpend', 'rmdCurrentCash', 'rmdSgovYield', 'rmdHorizonMonths', 'rmdEquitySplit'].forEach(function (id) {
      var el = document.getElementById(id);
      if (el) {
        el.addEventListener('input', function () { calc(true); });
        el.addEventListener('change', function () { calc(true); });
      }
    });

    var presets = document.querySelectorAll('[data-rmd-preset]');
    presets.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var bVal = btn.getAttribute('data-rmd-preset');
        var sVal = btn.getAttribute('data-spend-preset');
        var cVal = btn.getAttribute('data-cash-preset');
        var balEl = document.getElementById('rmdBalance');
        var spendEl = document.getElementById('rmdMonthlySpend');
        var cashEl = document.getElementById('rmdCurrentCash');
        if (balEl && bVal) balEl.value = bVal;
        if (spendEl && sVal) spendEl.value = sVal;
        if (cashEl && cVal) cashEl.value = cVal;
        calc(true);
      });
    });

    var btn = document.getElementById('btnTomSeasonalShare');
    if (btn) {
      btn.addEventListener('click', function () {
        var rmdTxt = (document.getElementById('outRmdAnnual') || {}).textContent || '';
        triggerOneTouchShare(
          'TOM',
          '2026 US RMD (Age 73-85) & SGOV 3-Bucket Cash-Buffer Calculator | Truth of Market',
          '2026 IRS Pub 590-B RMD check (' + rmdTxt + ') + SGOV/XLV/SMH 3-Bucket sequence-risk buffer:',
          'https://truthofmarket.com/tools/rmd-sgov-buffer',
          document.getElementById('tomSeasonalShareToast'),
          'Clean referral link copied! Share with your spouse or family.'
        );
      });
    }
    calc(false);
  });
})();
