(function () {
  'use strict';

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function drawBars(svg, items, opts) {
    if (!svg) return;
    opts = opts || {};
    var W = 720, H = 230, padL = opts.padL || 150, padR = 90, padT = 18, padB = 18;
    var maxV = 1;
    items.forEach(function (it) { if (Math.abs(it.val) > maxV) maxV = Math.abs(it.val); });
    var rowH = (H - padT - padB) / Math.max(1, items.length);
    var out = [];
    items.forEach(function (it, i) {
      var y = padT + i * rowH + 6;
      var bh = Math.max(18, rowH - 14);
      var bw = Math.max(4, (Math.abs(it.val) / maxV) * (W - padL - padR));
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
    var W = 720, H = 240, padL = 74, padR = 24, padT = 20, padB = 34;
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
      var lbl = opts.yFmt ? opts.yFmt(gv) : Math.round(gv).toLocaleString();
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
  function bindCrmForm() {
    var form = document.querySelector('form[data-dc-post1218-crm="1"]');
    if (!form) return;
    var status = document.getElementById('dcCrmStatus');
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var hp = form.querySelector('input[name="website_hp"]');
      if (hp && hp.value) return;
      var emailEl = form.querySelector('input[type="email"]');
      var consentEl = form.querySelector('input[type="checkbox"][data-consent="1"]');
      var email = (emailEl ? emailEl.value : '').trim();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) {
        if (status) status.textContent = form.getAttribute('data-err-email') || 'Please enter a valid email.';
        return;
      }
      if (consentEl && !consentEl.checked) {
        if (status) status.textContent = form.getAttribute('data-err-consent') || 'Please confirm adult consent first.';
        return;
      }
      var div = form.getAttribute('data-div') || 'TOM';
      var seg = form.getAttribute('data-segment') || 'pseo_post1218';
      var lang = form.getAttribute('data-lang') || 'en';
      var okMsg = form.getAttribute('data-ok-msg') || 'Registered.';
      var nowIso = new Date().toISOString();
      var regOpts = {
        div: div,
        email: email,
        segment: seg,
        lang: lang,
        consent_at: nowIso,
        message: 'post1218_tool:' + seg
      };
      var btn = form.querySelector('button[type="submit"]');
      if (String(div).toUpperCase() === 'TOM') {
        try {
          if (window.__dcTomToolsBridge && typeof window.__dcTomToolsBridge.buildCrmSummary === 'function') {
            var tomSum = window.__dcTomToolsBridge.buildCrmSummary();
            if (tomSum) regOpts.tom_summary = tomSum;
          }
        } catch (_) {}
      }
      function renderToolStatus(colorHex, textCopy) {
        if (!status) return;
        status.style.display = 'block';
        status.style.color = colorHex;
        status.textContent = '';
        var sp = document.createElement('span');
        sp.textContent = textCopy + ' ';
        var a = document.createElement('a');
        a.href = '/assets/downloads/tom_sample_2p.pdf';
        a.target = '_blank';
        a.rel = 'noopener';
        a.style.color = '#0F2C22';
        a.style.fontWeight = '700';
        a.style.textDecoration = 'underline';
        a.textContent = 'Open Free 2-Page Crisis PDF Now \u2192';
        status.appendChild(sp);
        status.appendChild(a);
      }
      function handleToolResult(res) {
        if (btn) btn.disabled = false;
        var confirmed = Boolean(res && res.ok === true && !res.queued_for_sync && !res.local_fallback);
        var wStatus = confirmed && res.welcome_status ? String(res.welcome_status).toLowerCase() : '';
        var deliveryFailed = Boolean(confirmed && (res.email_delivery_failed || wStatus === 'retry_queued' || wStatus === 'failed'));
        if (!confirmed) {
          renderToolStatus('#991B1B', 'Could not confirm signup right now. Please try again in a moment, or open the free 2-page PDF directly below.');
          return;
        }
        if (String(div).toUpperCase() === 'TOM') {
          try { localStorage.setItem('tom_free_member_email', email.toLowerCase()); } catch (_) {}
        }
        form.setAttribute('data-submitted', '1');
        if (deliveryFailed) {
          renderToolStatus('#92400E', 'Your email is saved, but email delivery is temporarily delayed (auto-retry scheduled). Open the free 2-page PDF directly below.');
        } else if (wStatus === 'queued' || wStatus === 'deferred_cap') {
          renderToolStatus('#0F2C22', 'Saved. Your welcome email is being sent (allow 1-2 min) - you can also open the free 2-page PDF right now.');
        } else if (wStatus === 'sent' || wStatus === 'recently_registered' || (res.welcome_sent === true && !wStatus)) {
          renderToolStatus(
            '#065F46',
            wStatus === 'recently_registered'
              ? 'Already registered. Your risk-zone and semi-annual check-in alerts are active.'
              : 'Saved. Welcome email sent - risk-zone and semi-annual check-in alerts are active.'
          );
        } else {
          renderToolStatus('#92400E', 'Your email is saved, but email delivery is temporarily delayed (auto-retry scheduled). Open the free 2-page PDF directly below.');
        }
      }
      if (btn) btn.disabled = true;
      if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.registerMember === 'function') {
        if (status) {
          status.style.display = 'block';
          status.style.color = '#0F2C22';
          status.textContent = form.getAttribute('data-wait-msg') || 'Saving...';
        }
        window.DreamCompanyCRM.registerMember(regOpts).then(handleToolResult).catch(function () {
          handleToolResult({ ok: false, error: 'NETWORK_ERROR' });
        });
      } else {
        handleToolResult({ ok: false, error: 'CRM_UNAVAILABLE' });
      }
    });
  }

  function usd(n) { return (n < 0 ? '-' : '') + '$' + Math.round(Math.abs(n)).toLocaleString('en-US'); }
  function val(id, d) { var el = document.getElementById(id); return el ? (Number(el.value) || d) : d; }
  function set(id, t) { var el = document.getElementById(id); if (el) el.textContent = t; }

  function runCalc(slug, userTriggered) {
    var svg = document.getElementById('dcCalcSvg');
    if (slug === 'social-security-62-vs-67-vs-70-breakeven') {
      var fra = val('inA', 2800), gapMo = val('inB', 2000), yld = val('inC', 3.6) / 100;
      var m62 = fra * 0.70, m67 = fra, m70 = fra * 1.24;
      var bridge8 = m67 * 12 * 8;
      var be62_70 = Math.round(70 + (m62 * 96) / Math.max(1, (m70 - m62) * 12));
      var yrs = [], c62 = [], c70 = [];
      for (var a = 62; a <= 90; a += 2) {
        yrs.push('' + a);
        c62.push(Math.max(0, a - 62) * m62 * 12);
        c70.push(Math.max(0, a - 70) * m70 * 12);
      }
      set('k1', usd(m62) + '/mo vs ' + usd(m70) + '/mo');
      set('k2', 'Age ' + be62_70);
      set('k3', usd(gapMo * 36) + ' (3-yr SGOV sleeve)');
      set('dcNote', 'Waiting from 62 to 70 adds ' + usd((m70 - m62) * 12) + '/yr in inflation-adjusted lifetime income. Holding ' + usd(Math.min(bridge8, gapMo * 36)) + ' in short-term Treasuries at ' + (yld * 100).toFixed(1) + '% avoids forced equity sales during the bridge.');
      drawDualLine(svg, yrs, c70, c62, { minZero: true, yFmt: function (v) { return '$' + Math.round(v / 1000) + 'k'; } });
    } else if (slug === 'sgov-cash-sweep-drag-calculator') {
      var cash = val('inA', 120000), sweep = val('inB', 0.01) / 100, sgov = val('inC', 3.64) / 100;
      var y1 = cash * (sgov - sweep);
      var y5 = cash * (Math.pow(1 + sgov, 5) - Math.pow(1 + sweep, 5));
      var y10 = cash * (Math.pow(1 + sgov, 10) - Math.pow(1 + sweep, 10));
      set('k1', usd(y1) + '/yr');
      set('k2', usd(y5));
      set('k3', usd(y10));
      set('dcNote', 'Leaving ' + usd(cash) + ' in a ' + (sweep * 100).toFixed(2) + '% bank sweep instead of ' + (sgov * 100).toFixed(2) + '% short-term US Treasury bills costs roughly ' + usd(y1 / 12) + ' every single month.');
      drawBars(svg, [
        { label: '1-Year Lost Yield', val: y1, text: usd(y1), color: '#8F6828' },
        { label: '5-Year Lost Yield', val: y5, text: usd(y5), color: '#184C3B' },
        { label: '10-Year Lost Yield', val: y10, text: usd(y10), color: '#10202E' }
      ]);
    } else if (slug === 'retirement-healthcare-inflation-after-60') {
      var base = val('inA', 9600), home = val('inB', 4800), medInf = val('inC', 5.5) / 100;
      var yrs = [], medS = [], flatS = [];
      var cum10 = 0;
      for (var y = 0; y <= 15; y++) {
        var cur = base * Math.pow(1 + medInf, y) + home * Math.pow(1.03, y);
        if (y > 0 && y <= 10) cum10 += cur;
        yrs.push('Y' + y);
        medS.push(cur);
        flatS.push((base + home) * Math.pow(1.025, y));
      }
      set('k1', usd(base + home) + '/yr');
      set('k2', usd(medS[10]) + '/yr');
      set('k3', usd(cum10));
      set('dcNote', 'Healthcare and home repair costs after age 60 often climb faster than general CPI. By Year 10, projected annual outlays reach ' + usd(medS[10]) + ' vs ' + usd(flatS[10]) + ' under flat 2.5% inflation.');
      drawDualLine(svg, yrs, medS, flatS, { minZero: true, colorA: '#9B2C2C', colorB: '#4A5968', yFmt: function (v) { return '$' + Math.round(v / 1000) + 'k'; } });
    } else if (slug === 'safe-withdrawal-rate-crash-tester') {
      var port = val('inA', 1000000), rate = val('inB', 4.0) / 100, buf = val('inC', 24);
      var shock = [-0.28, -0.11, 0.19, 0.14, 0.10, 0.08, 0.09, 0.07, 0.08, 0.08];
      var bSh = [-0.14, -0.04, 0.15, 0.11, 0.09, 0.08, 0.08, 0.07, 0.08, 0.07];
      var draw0 = port * rate, u = port, c = Math.min(port * 0.4, draw0 * (buf / 12)), inv = port - c;
      var yrs = ['Y0'], uS = [port], bS = [port];
      for (var i = 0; i < 10; i++) {
        var dr = draw0 * Math.pow(1.025, i);
        u = Math.max(0, (u - dr) * (1 + shock[i]));
        c = c * 1.035;
        if (bSh[i] < 0 && c >= dr) { c -= dr; inv *= (1 + bSh[i]); }
        else { inv = Math.max(0, inv * (1 + bSh[i]) - dr); }
        yrs.push('Y' + (i + 1)); uS.push(u); bS.push(c + inv);
      }
      set('k1', usd(draw0) + '/yr');
      set('k2', usd(bS[10]));
      set('k3', (bS[10] >= uS[10] ? '+' : '') + usd(bS[10] - uS[10]));
      set('dcNote', 'At a ' + (rate * 100).toFixed(1) + '% initial draw with a ' + buf + '-month SGOV buffer, Year-10 ending capital is ' + usd(bS[10]) + ' compared to ' + usd(uS[10]) + ' without a cash sleeve.');
      drawDualLine(svg, yrs, bS, uS, { minZero: true, yFmt: function (v) { return '$' + Math.round(v / 1000) + 'k'; } });
    } else if (slug === 'roth-conversion-ladder-bracket-estimator') {
      var inc = val('inA', 98000), cap = val('inB', 206700), irmaa = val('inC', 212000);
      var headBr = Math.max(0, cap - inc);
      var headIr = Math.max(0, irmaa - inc);
      var safeConv = Math.min(headBr, headIr);
      set('k1', usd(headBr));
      set('k2', usd(headIr));
      set('k3', usd(safeConv));
      set('dcNote', 'Based on current MAGI of ' + usd(inc) + ', converting up to ' + usd(safeConv) + ' keeps income under both your selected tax bracket ceiling and the Medicare IRMAA tier cliff.');
      drawBars(svg, [
        { label: 'Current Taxable/MAGI', val: inc, text: usd(inc), color: '#4A5968' },
        { label: 'Safe Conversion Room', val: safeConv, text: usd(safeConv), color: '#184C3B' },
        { label: 'IRMAA Cliff Ceiling', val: irmaa, text: usd(irmaa), color: '#8F6828' }
      ]);
    } else if (slug === 'smh-xlv-drawdown-recovery-calculator') {
      var wSmh = val('inA', 35), wXlv = val('inB', 45), wSgov = Math.max(0, 100 - wSmh - wXlv);
      var norm = Math.max(1, wSmh + wXlv + wSgov);
      var dd = -((wSmh / norm) * 74.6 + (wXlv / norm) * 28.4 + (wSgov / norm) * 0.5) * 0.84;
      var recMo = Math.max(4, Math.round((wSmh / norm) * 48 + (wXlv / norm) * 16 + (wSgov / norm) * 1));
      set('k1', dd.toFixed(1) + '%');
      set('k2', recMo + ' months');
      set('k3', wSgov.toFixed(0) + '% SGOV cash');
      set('dcNote', 'Blending ' + wSmh + '% SMH + ' + wXlv + '% XLV + ' + wSgov + '% SGOV illustrates an estimated stress drawdown of ' + dd.toFixed(1) + '% vs S&P 500 historical -50.9% (56-month recovery).');
      drawBars(svg, [
        { label: '100% SMH (Tech Only)', val: 74.6, text: '-74.6%', color: '#9B2C2C' },
        { label: '100% S&P 500 Index', val: 50.9, text: '-50.9%', color: '#8F6828' },
        { label: 'Your Blended Sleeve', val: Math.abs(dd), text: dd.toFixed(1) + '%', color: '#184C3B' }
      ]);
    } else if (slug === 'pension-lump-sum-vs-annuity-calculator') {
      var lump = val('inA', 650000), annMo = val('inB', 3600), ret = val('inC', 5.0) / 100;
      var implied = (annMo * 12 / Math.max(1, lump)) * 100;
      var beYr = Math.round(lump / Math.max(1, annMo * 12));
      var yrs = [], lS = [], aS = [];
      var cur = lump, cumA = 0;
      for (var y = 0; y <= 24; y += 2) {
        yrs.push('Y' + y);
        lS.push(cur);
        aS.push(cumA);
        cur = Math.max(0, cur * Math.pow(1 + ret, 2) - annMo * 24);
        cumA += annMo * 24;
      }
      set('k1', implied.toFixed(2) + '%/yr');
      set('k2', 'Year ' + beYr);
      set('k3', usd(lS[lS.length - 1]) + ' left @ Y24');
      set('dcNote', 'The monthly pension implies a ' + implied.toFixed(2) + '% annual payout rate on ' + usd(lump) + '. Matching ' + usd(annMo) + '/mo at ' + (ret * 100).toFixed(1) + '% leaves ' + usd(lS[lS.length - 1]) + ' remaining at Year 24.');
      drawDualLine(svg, yrs, lS, aS, { minZero: true, yFmt: function (v) { return '$' + Math.round(v / 1000) + 'k'; } });
    } else if (slug === 'retire-at-58-aca-subsidy-bridge') {
      var bridgeNeed = val('inA', 64000), taxBal = val('inB', 420000), ageNow = Math.min(64, Math.max(50, val('inC', 58)));
      var yrsLeft = 65 - ageNow;
      var totalBridge = bridgeNeed * yrsLeft;
      var gap = Math.max(0, totalBridge - taxBal);
      set('k1', yrsLeft + ' years to 65');
      set('k2', usd(totalBridge));
      set('k3', gap === 0 ? 'Fully Covered' : usd(gap) + ' shortfall');
      set('dcNote', 'Bridging ' + yrsLeft + ' years before Medicare eligibility at age 65 requires ' + usd(totalBridge) + '. Taxable + SGOV principal draws help control MAGI for ACA healthcare planning.');
      drawBars(svg, [
        { label: '7-Yr Bridge Target', val: totalBridge, text: usd(totalBridge), color: '#10202E' },
        { label: 'Taxable + SGOV Pool', val: taxBal, text: usd(taxBal), color: '#184C3B' },
        { label: 'Additional Needed', val: gap, text: usd(gap), color: '#9B2C2C' }
      ]);
    } else if (slug === 'dividend-trap-vs-total-return-buffer') {
      var cap = val('inA', 500000), hiYld = val('inB', 9.0) / 100, navDrag = val('inC', 4.5) / 100;
      var yrs = ['Y0'], trapS = [cap], balS = [cap];
      var t = cap, b = cap;
      for (var y = 1; y <= 10; y++) {
        t = t * (1 - navDrag);
        b = b * 1.065 - (cap * 0.04);
        yrs.push('Y' + y); trapS.push(Math.max(0, t)); balS.push(Math.max(0, b));
      }
      set('k1', usd(t));
      set('k2', usd(b));
      set('k3', '+' + usd(b - t));
      set('dcNote', 'Chasing a ' + (hiYld * 100).toFixed(1) + '% yield with ' + (navDrag * 100).toFixed(1) + '% annual NAV decay erodes ' + usd(cap) + ' down to ' + usd(t) + ' over 10 years, vs ' + usd(b) + ' under balanced total-return draws.');
      drawDualLine(svg, yrs, balS, trapS, { minZero: true, yFmt: function (v) { return '$' + Math.round(v / 1000) + 'k'; } });
    } else if (slug === 'couple-retirement-longevity-gap-planner') {
      var ssA = val('inA', 2900), ssB = val('inB', 2100), spend = val('inC', 6500);
      var combined = ssA + ssB;
      var survivorSS = Math.max(ssA, ssB);
      var dropMo = combined - survivorSS;
      var survGapYr = Math.max(0, spend * 0.85 - survivorSS) * 12;
      set('k1', '-' + usd(dropMo) + '/mo');
      set('k2', usd(survGapYr) + '/yr');
      set('k3', usd(survGapYr * 3) + ' (3-yr reserve)');
      set('dcNote', 'When one spouse passes, the smaller Social Security check stops immediately (' + usd(dropMo) + '/mo drop) while single-filer tax brackets tighten. Ring-fencing ' + usd(survGapYr * 3) + ' protects the surviving spouse.');
      drawBars(svg, [
        { label: 'Couple Combined SS', val: combined, text: usd(combined) + '/mo', color: '#184C3B' },
        { label: 'Survivor Remaining SS', val: survivorSS, text: usd(survivorSS) + '/mo', color: '#8F6828' },
        { label: 'Monthly Income Drop', val: dropMo, text: '-' + usd(dropMo) + '/mo', color: '#9B2C2C' }
      ]);
    }
    try {
      if (typeof window !== 'undefined' && typeof CustomEvent === 'function') {
        window.dispatchEvent(new CustomEvent('dc:tom-tool-calculated', {
          detail: { group: 'B', slug: slug, userTriggered: Boolean(userTriggered) }
        }));
      }
    } catch (_ev) {}
  }

  document.addEventListener('DOMContentLoaded', function () {
    bindCrmForm();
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
