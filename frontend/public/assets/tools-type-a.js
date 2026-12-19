/* Dream Company Type-A Search Empty-House Calculators Engine v20261213 (Strict CSP, Zero Raw Hangul) */
(function () {
  'use strict';
  if (typeof document === 'undefined') return;
  var app = document.getElementById('dcTypeAToolApp');
  if (!app) return;
  var toolId = app.getAttribute('data-tool') || '';

  function byId(id) { return document.getElementById(id); }
  function num(id, def) {
    var el = byId(id);
    if (!el) return def;
    var v = parseFloat(el.value);
    return isNaN(v) ? def : v;
  }
  function val(id, def) {
    var el = byId(id);
    return el ? String(el.value || def) : def;
  }
  function setText(id, txt) {
    var el = byId(id);
    if (el) el.textContent = String(txt);
  }
  function usd(n) {
    var sign = n < 0 ? '-' : '';
    return sign + '$' + Math.round(Math.abs(n)).toLocaleString('en-US');
  }
  function man(n) {
    return Math.round(n).toLocaleString('ja-JP') + '\u4e07\u5186';
  }
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

  function normalCdf(z) {
    var t = 1 / (1 + 0.2316419 * Math.abs(z));
    var d = 0.3989422804 * Math.exp(-0.5 * z * z);
    var p = d * t * (0.31938153 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
    return z > 0 ? 1 - p : p;
  }

  function ordinal(n) {
    var r = Math.round(n);
    var s = ['th', 'st', 'nd', 'rd'];
    var v = r % 100;
    return r + (s[(v - 20) % 10] || s[v] || s[0]);
  }

  function cmToFtIn(cm) {
    var totalIn = cm / 2.54;
    var ft = Math.floor(totalIn / 12);
    var inch = +(totalIn - ft * 12).toFixed(1);
    if (inch >= 12) { ft += 1; inch = 0; }
    return ft + "' " + inch.toFixed(1) + '"';
  }

  // Reference height LMS tables (Age 2..18 yearly medians & SD for CDC 2000 & KDCA 2017)
  var CDC_BOYS = {
    2:[86.8,3.2], 3:[95.2,3.7], 4:[102.3,4.2], 5:[109.2,4.6], 6:[115.5,4.9], 7:[121.9,5.3],
    8:[128.0,5.7], 9:[133.3,6.1], 10:[138.4,6.4], 11:[143.5,6.9], 12:[149.1,7.6], 13:[156.2,8.3],
    14:[163.8,8.5], 15:[170.1,8.0], 16:[173.4,7.4], 17:[175.2,7.2], 18:[176.1,7.1]
  };
  var CDC_GIRLS = {
    2:[85.5,3.2], 3:[94.0,3.7], 4:[100.8,4.1], 5:[107.9,4.6], 6:[115.0,4.9], 7:[121.4,5.3],
    8:[127.5,5.7], 9:[133.0,6.2], 10:[138.2,6.7], 11:[144.0,7.1], 12:[151.2,7.1], 13:[157.1,6.7],
    14:[160.4,6.5], 15:[161.8,6.4], 16:[162.5,6.4], 17:[163.1,6.4], 18:[163.3,6.4]
  };
  var KDCA_BOYS = {
    3:[96.1,3.6], 4:[103.3,4.0], 5:[109.6,4.4], 6:[115.9,4.7], 7:[122.1,5.0], 8:[127.9,5.4],
    9:[133.4,5.8], 10:[138.8,6.2], 11:[144.7,6.9], 12:[151.4,7.8], 13:[158.6,8.0], 14:[165.0,7.3],
    15:[169.2,6.4], 16:[171.4,5.9], 17:[172.7,5.7], 18:[173.5,5.6]
  };
  var KDCA_GIRLS = {
    3:[95.1,3.5], 4:[102.2,3.9], 5:[108.4,4.3], 6:[114.7,4.6], 7:[120.8,4.9], 8:[126.7,5.3],
    9:[132.6,5.8], 10:[139.1,6.3], 11:[145.8,6.5], 12:[151.7,6.0], 13:[155.9,5.5], 14:[158.3,5.3],
    15:[159.5,5.2], 16:[160.0,5.2], 17:[160.4,5.2], 18:[160.7,5.2]
  };

  function interpRef(tbl, ageYr) {
    var keys = Object.keys(tbl).map(Number).sort(function (a, b) { return a - b; });
    var a = clamp(ageYr, keys[0], keys[keys.length - 1]);
    var lo = Math.floor(a);
    var hi = Math.ceil(a);
    if (!tbl[lo]) lo = keys[0];
    if (!tbl[hi]) hi = keys[keys.length - 1];
    var f = hi === lo ? 0 : (a - lo) / (hi - lo);
    return {
      m: tbl[lo][0] + (tbl[hi][0] - tbl[lo][0]) * f,
      sd: tbl[lo][1] + (tbl[hi][1] - tbl[lo][1]) * f
    };
  }

  function calcPercentile(tbl, ageYr, cm) {
    var r = interpRef(tbl, ageYr);
    var z = (cm - r.m) / r.sd;
    return { z: z, pct: clamp(+(normalCdf(z) * 100).toFixed(1), 0.2, 99.8), med: r.m, sd: r.sd };
  }

  // Preset chip buttons
  var presetBtns = app.querySelectorAll('[data-preset]');
  for (var i = 0; i < presetBtns.length; i++) {
    presetBtns[i].addEventListener('click', function () {
      var pairs = String(this.getAttribute('data-preset') || '').split(',');
      for (var j = 0; j < pairs.length; j++) {
        var kv = pairs[j].split('=');
        if (kv.length === 2) {
          var inp = byId(kv[0].trim());
          if (inp) inp.value = kv[1].trim();
        }
      }
      recalc(true);
    });
  }

  // Share button
  var shareBtn = byId('btnTypeAShare');
  if (shareBtn) {
    shareBtn.addEventListener('click', function () {
      var url = window.location.href.split('#')[0];
      var toast = byId('typeAShareToast');
      var doneMsg = shareBtn.getAttribute('data-copied-msg') || 'Link copied to clipboard.';
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).catch(function () {});
      }
      if (toast) {
        toast.textContent = doneMsg;
        toast.style.display = 'block';
      }
    });
  }

  function recalc(userTriggered) {
    if (toolId === 'tom-retire-62') {
      var bal = clamp(num('inBal', 850000), 50000, 10000000);
      var spend = clamp(num('inSpend', 58000), 12000, 400000);
      var ssAge = clamp(num('inSsAge', 67), 62, 70);
      var ssAnn = clamp(num('inSsAnn', 28000), 0, 120000);
      var bridgeYrs = Math.max(0, ssAge - 62);
      var bridgeNeed = spend * bridgeYrs;
      var sgov24 = spend * 2;
      var postSsDraw = Math.max(0, spend - ssAnn);
      var postRate = bal > 0 ? (postSsDraw / bal) * 100 : 0;
      var wr62 = bal > 0 ? (spend / bal) * 100 : 0;
      setText('outKpi1', usd(bridgeNeed));
      setText('outKpi2', usd(sgov24));
      setText('outKpi3', wr62.toFixed(2) + '% -> ' + postRate.toFixed(2) + '%');
      setText('outKpi4', bridgeYrs + ' yrs');
      setText('outSummary', 'Retiring at 62 with a ' + bridgeYrs + '-year Social Security bridge requires ' + usd(bridgeNeed) + ' before SS begins at age ' + ssAge + '. Ring-fencing ' + usd(sgov24) + ' (24 months of spending) in SGOV short Treasuries prevents forced equity liquidation if a -35% bear market strikes during years 1-2.');
    } else if (toolId === 'tom-rule-55') {
      var bal55 = clamp(num('inBal', 620000), 50000, 10000000);
      var age55 = clamp(num('inAge', 55), 55, 59);
      var draw55 = clamp(num('inDraw', 48000), 10000, 300000);
      var bridgeY = Math.max(0.5, 59.5 - age55);
      var totalDraw = draw55 * bridgeY;
      var penSaved = totalDraw * 0.10;
      var sgovBuf = draw55 * 2;
      var eqRemain = Math.max(0, bal55 - sgovBuf);
      setText('outKpi1', bridgeY.toFixed(1) + ' yrs');
      setText('outKpi2', usd(totalDraw));
      setText('outKpi3', usd(penSaved));
      setText('outKpi4', usd(sgovBuf));
      setText('outSummary', 'Leaving your current employer in or after the year you turn 55 avoids the 10% early-withdrawal penalty (' + usd(penSaved) + ' saved across ' + bridgeY.toFixed(1) + ' bridge years) ONLY if funds stay inside the current employer 401(k); rolling to an IRA before 59.5 forfeits Rule of 55. Pair a ' + usd(sgovBuf) + ' 24-month Treasury reserve with ' + usd(eqRemain) + ' in balanced growth/defensive sleeves.');
    } else if (toolId === 'tom-irmaa-63') {
      var filing = val('inFiling', 'mfj');
      var baseMagi = clamp(num('inMagi', 165000), 0, 2000000);
      var saleGain = clamp(num('inGain', 380000), 0, 5000000);
      var isPrimary = val('inPrimary', 'yes') === 'yes';
      var sec121 = isPrimary ? (filing === 'mfj' ? 500000 : 250000) : 0;
      var taxableGain = Math.max(0, saleGain - sec121);
      var totalMagi = baseMagi + taxableGain;
      var tiers = filing === 'mfj'
        ? [[212000, 0, 0], [266000, 74.0, 13.7], [334000, 185.0, 35.3], [400000, 295.9, 57.0], [750000, 406.9, 78.6], [1e12, 443.9, 85.8]]
        : [[106000, 0, 0], [133000, 74.0, 13.7], [167000, 185.0, 35.3], [200000, 295.9, 57.0], [500000, 406.9, 78.6], [1e12, 443.9, 85.8]];
      var tierIdx = 0;
      for (var t = 0; t < tiers.length; t++) {
        if (totalMagi <= tiers[t][0]) { tierIdx = t; break; }
      }
      var mult = filing === 'mfj' ? 2 : 1;
      var monthlyAdd = (tiers[tierIdx][1] + tiers[tierIdx][2]) * mult;
      var annualAdd = monthlyAdd * 12;
      setText('outKpi1', usd(taxableGain));
      setText('outKpi2', usd(totalMagi));
      setText('outKpi3', tierIdx === 0 ? 'Tier 0 ($0 IRMAA)' : ('Tier ' + tierIdx + ' (+' + usd(monthlyAdd) + '/mo)'));
      setText('outKpi4', usd(annualAdd) + '/yr');
      setText('outSummary', 'After Section 121 primary-home exclusion (' + usd(sec121) + '), taxable gain is ' + usd(taxableGain) + ', bringing 2-year lookback MAGI to ' + usd(totalMagi) + '. Estimated 1-year Medicare Part B + Part D IRMAA surcharge is ' + usd(annualAdd) + ' (for ' + mult + (mult === 2 ? ' spouses' : ' person') + '). Note: A one-time property sale does not qualify for Form SSA-44 relief, so staging Roth/SGOV withdrawals helps avoid crossing a cliff by $1.');
    } else if (toolId === 'tom-crash-y1') {
      var p0 = clamp(num('inBal', 1000000), 100000, 10000000);
      var draw = clamp(num('inDraw', 50000), 10000, 400000);
      var dropPct = clamp(num('inDrop', 35), 15, 55) / 100;
      var bufMos = clamp(num('inBuf', 24), 0, 36);
      var sgovAmt = Math.min(p0 * 0.45, draw * (bufMos / 12));
      var eqNoBuf = p0 * (1 - dropPct) - draw;
      var sharesSoldNoBuf = draw / (1 - dropPct);
      var eqWithBuf = (p0 - sgovAmt) * (1 - dropPct * 0.58) + Math.max(0, sgovAmt - draw) * 1.033;
      var gap10Yr = (eqWithBuf - eqNoBuf) * Math.pow(1.07, 9);
      setText('outKpi1', usd(sgovAmt));
      setText('outKpi2', usd(Math.max(0, eqNoBuf)));
      setText('outKpi3', usd(Math.max(0, eqWithBuf)));
      setText('outKpi4', '+' + usd(Math.max(0, gap10Yr)));
      setText('outSummary', 'A -' + Math.round(dropPct * 100) + '% Year-1 crash with zero cash buffer forces selling ' + usd(sharesSoldNoBuf) + ' of pre-crash equity value just to raise ' + usd(draw) + '. Holding a ' + bufMos + '-month SGOV cushion (' + usd(sgovAmt) + ') with SMH x XLV defensive ballast preserves an estimated ' + usd(Math.max(0, gap10Yr)) + ' more over the following decade.');
    } else if (toolId === 'kfg-pct-drop') {
      var sex = val('inSex', 'M');
      var tbl = sex === 'F' ? CDC_GIRLS : CDC_BOYS;
      var age1 = clamp(num('inAge1', 7.0), 2, 16);
      var h1 = clamp(num('inH1', 48.0), 30, 78) * 2.54;
      var age2 = clamp(num('inAge2', 8.0), age1 + 0.25, 17.5);
      var h2 = clamp(num('inH2', 49.4), 30, 80) * 2.54;
      var p1 = calcPercentile(tbl, age1, h1);
      var p2 = calcPercentile(tbl, age2, h2);
      var deltaPct = +(p2.pct - p1.pct).toFixed(1);
      var yrs = Math.max(0.25, age2 - age1);
      var velIn = +(((h2 - h1) / 2.54) / yrs).toFixed(2);
      var velCm = +((h2 - h1) / yrs).toFixed(1);
      var flag = (deltaPct <= -15 || velIn < 1.8) ? 'Discuss at Well-Child Visit' : (deltaPct <= -8 ? 'Monitor in 6 Months' : 'Steady Channel Tracking');
      setText('outKpi1', ordinal(p1.pct) + ' -> ' + ordinal(p2.pct));
      setText('outKpi2', (deltaPct >= 0 ? '+' : '') + deltaPct.toFixed(1) + ' pts');
      setText('outKpi3', velIn.toFixed(2) + ' in/yr (' + velCm.toFixed(1) + ' cm/yr)');
      setText('outKpi4', flag);
      setText('outSummary', 'Across ' + yrs.toFixed(2) + ' years, US CDC standing height moved from the ' + ordinal(p1.pct) + ' to ' + ordinal(p2.pct) + ' percentile (' + (deltaPct >= 0 ? '+' : '') + deltaPct.toFixed(1) + ' pts) at an annualized pace of ' + velIn.toFixed(2) + ' in/yr. Pediatricians typically evaluate downward crossing of 2+ major percentile lines or pre-pubertal pace below 1.8-2.0 in/yr.');
    } else if (toolId === 'kfg-referral') {
      var sexR = val('inSex', 'M');
      var tblR = sexR === 'F' ? CDC_GIRLS : CDC_BOYS;
      var ageR = clamp(num('inAge', 8), 4, 15);
      var hInR = clamp(num('inHeightIn', 47.0), 34, 72);
      var velR = clamp(num('inVel', 1.7), 0.5, 5.5);
      var dadIn = clamp(num('inDad', 70), 58, 82);
      var momIn = clamp(num('inMom', 64), 54, 76);
      var resR = calcPercentile(tblR, ageR, hInR * 2.54);
      var mphIn = sexR === 'F' ? ((dadIn + momIn - 5) / 2) : ((dadIn + momIn + 5) / 2);
      var adultMedIn = (sexR === 'F' ? 163.3 : 176.1) / 2.54;
      var mphZ = (mphIn - adultMedIn) / (sexR === 'F' ? 2.5 : 2.8);
      var flags = [];
      if (resR.pct < 3.0) flags.push('Below 3rd US CDC percentile');
      if (velR < 2.0 && ageR <= 11) flags.push('Annual velocity under 2.0 in/yr');
      if ((mphZ - resR.z) >= 1.8) flags.push('Tracking >1.8 SD below family target');
      var verdict = flags.length >= 2 ? 'Strong Basis to Ask Pediatrician' : (flags.length === 1 ? 'Worth Reviewing at Next Checkup' : 'Within Typical Family Range');
      setText('outKpi1', ordinal(resR.pct) + ' Pct');
      setText('outKpi2', cmToFtIn(mphIn * 2.54));
      setText('outKpi3', flags.length + ' of 3 criteria');
      setText('outKpi4', verdict);
      setText('outSummary', 'US CDC percentile: ' + ordinal(resR.pct) + ' | Mid-Parental Target: ' + cmToFtIn(mphIn * 2.54) + ' (+/-3.3 in). ' + (flags.length ? ('Objective flags noted: ' + flags.join('; ') + '. Bring 2-3 dated measurements to your pediatrician.') : 'No major referral flags triggered; continue calm 6-month morning barefoot wall checks.'));
    } else if (toolId === 'kfg-3-formulas') {
      var sex3 = val('inSex', 'M');
      var tbl3 = sex3 === 'F' ? CDC_GIRLS : CDC_BOYS;
      var age3 = clamp(num('inAge', 9), 4, 16);
      var hCm3 = clamp(num('inHIn', 52.5), 36, 75) * 2.54;
      var dadCm = clamp(num('inDad', 70), 58, 82) * 2.54;
      var momCm = clamp(num('inMom', 64), 54, 76) * 2.54;
      var mphCm = sex3 === 'F' ? ((dadCm + momCm - 13) / 2) : ((dadCm + momCm + 13) / 2);
      var p3 = calcPercentile(tbl3, age3, hCm3);
      var adultTbl = tbl3[18];
      var cdcProjCm = adultTbl[0] + p3.z * adultTbl[1];
      // Khamis-Roche style weighted blend of current stature Z + mid-parental stature (non-radiographic estimate)
      var krWeight = clamp(0.45 + (age3 - 4) * 0.035, 0.45, 0.85);
      var krCm = cdcProjCm * krWeight + mphCm * (1 - krWeight);
      setText('outKpi1', cmToFtIn(mphCm) + ' (' + mphCm.toFixed(1) + ' cm)');
      setText('outKpi2', cmToFtIn(cdcProjCm) + ' (' + cdcProjCm.toFixed(1) + ' cm)');
      setText('outKpi3', cmToFtIn(krCm) + ' (' + krCm.toFixed(1) + ' cm)');
      setText('outKpi4', Math.abs(cdcProjCm - mphCm).toFixed(1) + ' cm spread');
      setText('outSummary', '1) Mid-Parental Genetics: ' + cmToFtIn(mphCm) + ' | 2) Current US CDC ' + ordinal(p3.pct) + ' Curve Projection: ' + cmToFtIn(cdcProjCm) + ' | 3) Khamis-Roche Weighted Blend: ' + cmToFtIn(krCm) + '. When Curve and Genetics differ by >5 cm, wrist bone-age time-lag (Delta-t) clarifies whether the child is an early or late bloomer.');
    } else if (toolId === 'kfg-who-cdc') {
      var sexW = val('inSex', 'M');
      var lenIn = clamp(num('inLen', 34.2), 29, 39);
      var lenCm = lenIn * 2.54;
      var standCm = lenCm - 0.7; // Official WHO->CDC recumbent-to-standing 0.7 cm transition step
      var whoM = sexW === 'F' ? 86.4 : 87.8;
      var whoSd = 3.2;
      var cdcM = sexW === 'F' ? 85.5 : 86.8;
      var cdcSd = 3.2;
      var whoPct = clamp(+(normalCdf((lenCm - whoM) / whoSd) * 100).toFixed(1), 0.5, 99.5);
      var cdcPct = clamp(+(normalCdf((standCm - cdcM) / cdcSd) * 100).toFixed(1), 0.5, 99.5);
      var shift = +(cdcPct - whoPct).toFixed(1);
      setText('outKpi1', ordinal(whoPct));
      setText('outKpi2', ordinal(cdcPct));
      setText('outKpi3', (shift >= 0 ? '+' : '') + shift.toFixed(1) + ' pts');
      setText('outKpi4', standCm.toFixed(1) + ' cm (' + cmToFtIn(standCm) + ')');
      setText('outSummary', 'At age 24 months, US pediatric clinics switch from lying-down WHO length (' + lenCm.toFixed(1) + ' cm, ' + ordinal(whoPct) + ' WHO) to standing US CDC height (~0.7 cm shorter at ' + standCm.toFixed(1) + ' cm, ' + ordinal(cdcPct) + ' CDC). A 1-6 point apparent shift at the 2-year checkup is a normal chart-transition artifact, not a growth stall.');
    } else if (toolId === 'kfk-yearly-trend') {
      var sexK = val('inSex', 'M');
      var tblK = sexK === 'F' ? KDCA_GIRLS : KDCA_BOYS;
      var a1 = clamp(num('inA1', 7), 3, 16);
      var h1k = clamp(num('inH1', 122.0), 85, 185);
      var a2 = clamp(num('inA2', 8), a1 + 0.3, 17);
      var h2k = clamp(num('inH2', 127.6), 85, 190);
      var a3 = clamp(num('inA3', 9), a2 + 0.3, 18);
      var h3k = clamp(num('inH3', 132.4), 85, 195);
      var r1 = calcPercentile(tblK, a1, h1k);
      var r2 = calcPercentile(tblK, a2, h2k);
      var r3 = calcPercentile(tblK, a3, h3k);
      var v12 = +((h2k - h1k) / (a2 - a1)).toFixed(1);
      var v23 = +((h3k - h2k) / (a3 - a2)).toFixed(1);
      var dPct = +(r3.pct - r1.pct).toFixed(1);
      setText('outKpi1', r1.pct.toFixed(1) + ' -> ' + r3.pct.toFixed(1));
      setText('outKpi2', (dPct >= 0 ? '+' : '') + dPct.toFixed(1) + 'p');
      setText('outKpi3', v12.toFixed(1) + ' -> ' + v23.toFixed(1) + ' cm/yr');
      setText('outKpi4', v23 < 4.5 ? '\uad00\ucc30 \ud544\uc694 (<4.5cm)' : (v23 > 7.5 ? '\uae09\uac00\uc18d \uc810\uac80 (>7.5cm)' : '\uc548\uc815 \uad6c\uac04'));
      // Render clean live inline SVG trend chart
      var svgMount = byId('kfkTrendSvgMount');
      if (svgMount) {
        var pts = [[a1, r1.pct], [a2, r2.pct], [a3, r3.pct]];
        var xs = [70, 220, 370];
        var ys = pts.map(function (pt) { return +(145 - (pt[1] / 100) * 115).toFixed(1); });
        var poly = xs[0] + ',' + ys[0] + ' ' + xs[1] + ',' + ys[1] + ' ' + xs[2] + ',' + ys[2];
        svgMount.innerHTML =
          '<svg viewBox="0 0 440 175" width="100%" height="175" role="img" aria-label="KDCA Percentile Trend Chart" xmlns="http://www.w3.org/2000/svg">' +
          '<rect x="40" y="20" width="370" height="125" fill="#FCFBF8" stroke="#E2DCD0" stroke-width="1"/>' +
          '<line x1="40" y1="87.5" x2="410" y2="87.5" stroke="#94A3B8" stroke-width="1" stroke-dasharray="4,4"/>' +
          '<text x="34" y="34" font-size="11" fill="#64748B" text-anchor="end">100</text>' +
          '<text x="34" y="91" font-size="11" fill="#64748B" text-anchor="end">50</text>' +
          '<text x="34" y="146" font-size="11" fill="#64748B" text-anchor="end">0</text>' +
          '<polyline fill="none" stroke="#0F2C22" stroke-width="3" points="' + poly + '"/>' +
          '<circle cx="' + xs[0] + '" cy="' + ys[0] + '" r="5.5" fill="#0F2C22"/>' +
          '<circle cx="' + xs[1] + '" cy="' + ys[1] + '" r="5.5" fill="#0F2C22"/>' +
          '<circle cx="' + xs[2] + '" cy="' + ys[2] + '" r="6" fill="#B45309"/>' +
          '<text x="' + xs[0] + '" y="' + (ys[0] - 10) + '" font-size="11" font-weight="700" fill="#0F2C22" text-anchor="middle">' + r1.pct.toFixed(1) + '</text>' +
          '<text x="' + xs[1] + '" y="' + (ys[1] - 10) + '" font-size="11" font-weight="700" fill="#0F2C22" text-anchor="middle">' + r2.pct.toFixed(1) + '</text>' +
          '<text x="' + xs[2] + '" y="' + (ys[2] - 10) + '" font-size="11" font-weight="700" fill="#B45309" text-anchor="middle">' + r3.pct.toFixed(1) + '</text>' +
          '<text x="' + xs[0] + '" y="164" font-size="11" fill="#334155" text-anchor="middle">' + a1.toFixed(1) + 'y</text>' +
          '<text x="' + xs[1] + '" y="164" font-size="11" fill="#334155" text-anchor="middle">' + a2.toFixed(1) + 'y</text>' +
          '<text x="' + xs[2] + '" y="164" font-size="11" fill="#334155" text-anchor="middle">' + a3.toFixed(1) + 'y</text>' +
          '</svg>';
      }
    } else if (toolId === 'kfk-bone-age-gap') {
      var sexB = val('inSex', 'M');
      var tblB = sexB === 'F' ? KDCA_GIRLS : KDCA_BOYS;
      var ageB = clamp(num('inAge', 9.5), 4, 16);
      var hB = clamp(num('inH', 135.5), 90, 185);
      var dadB = clamp(num('inDad', 175), 150, 200);
      var momB = clamp(num('inMom', 161), 140, 185);
      var baOld = clamp(num('inBaOld', 10.1), 3, 17);
      var elapsedMos = clamp(num('inDeltaMos', 6), 0, 24);
      var baNow = +(baOld + elapsedMos / 12).toFixed(2);
      var gap = +(baNow - ageB).toFixed(2);
      var mphB = sexB === 'F' ? ((dadB + momB - 13) / 2) : ((dadB + momB + 13) / 2);
      var resBa = calcPercentile(tblB, clamp(baNow, 3, 18), hB);
      var adultB = tblB[18];
      var adjAdult = adultB[0] + resBa.z * adultB[1];
      setText('outKpi1', baNow.toFixed(2) + ' yr');
      setText('outKpi2', (gap >= 0 ? '+' : '') + gap.toFixed(2) + ' yr');
      setText('outKpi3', mphB.toFixed(1) + ' cm');
      setText('outKpi4', adjAdult.toFixed(1) + ' cm');
    } else if (toolId === 'gba-age60-durability') {
      var asset60 = clamp(num('inAsset', 2000), 300, 30000); // 万円
      var drawMo = clamp(num('inDrawMo', 10), 2, 100);
      var retPct = clamp(num('inRet', 4.0), 0, 9) / 100;
      var sgovYrs = clamp(num('inBufYrs', 2), 0, 5);
      var annDraw = drawMo * 12;
      var balBase = asset60;
      var yrsBase = 0;
      while (balBase > 0 && yrsBase < 45) {
        var rStep = yrsBase === 0 ? -0.30 : retPct;
        balBase = balBase * (1 + rStep) - annDraw;
        yrsBase += 1;
      }
      var bufAmt = Math.min(asset60 * 0.4, annDraw * sgovYrs);
      var eqAmt = asset60 - bufAmt;
      var yrsBuf = 0;
      var bBuf = bufAmt;
      var bEq = eqAmt;
      while ((bBuf + bEq) > 0 && yrsBuf < 45) {
        var rEq = yrsBuf === 0 ? -0.18 : retPct;
        bEq = bEq * (1 + rEq);
        if (yrsBuf === 0 && bBuf >= annDraw) {
          bBuf = (bBuf - annDraw) * 1.02;
        } else {
          var rem = Math.max(0, annDraw - bBuf);
          bBuf = Math.max(0, bBuf - annDraw) * 1.02;
          bEq -= rem;
        }
        yrsBuf += 1;
      }
      setText('outKpi1', man(bufAmt));
      setText('outKpi2', (60 + yrsBase) + '\u6b73 (' + yrsBase + '\u5e74)');
      setText('outKpi3', (60 + yrsBuf) + '\u6b73 (' + yrsBuf + '\u5e74)');
      setText('outKpi4', '+' + Math.max(0, yrsBuf - yrsBase) + '\u5e74\u5ef6\u547d');
    } else if (toolId === 'gba-nisa-order') {
      var nisaAmt = clamp(num('inNisa', 1800), 100, 3600);
      var tokAmt = clamp(num('inTok', 1200), 100, 10000);
      var gainRate = clamp(num('inGainRate', 40), 5, 80) / 100;
      var annNeed = clamp(num('inNeed', 120), 20, 600);
      // Compare taking from Tokutei first (preserve tax-free compounding in NISA) vs NISA first over 10 yrs at 5%
      var n1 = nisaAmt, t1 = tokAmt, tax1 = 0;
      var n2 = nisaAmt, t2 = tokAmt, tax2 = 0;
      for (var y = 0; y < 10; y++) {
        n1 *= 1.05; t1 *= 1.05;
        n2 *= 1.05; t2 *= 1.05;
        // Strategy A: Tokutei first
        var fromT1 = Math.min(t1, annNeed);
        tax1 += fromT1 * gainRate * 0.20315;
        t1 -= fromT1;
        n1 -= Math.max(0, annNeed - fromT1);
        // Strategy B: NISA first
        var fromN2 = Math.min(n2, annNeed);
        n2 -= fromN2;
        var fromT2 = Math.max(0, annNeed - fromN2);
        tax2 += fromT2 * gainRate * 0.20315;
        t2 -= fromT2;
      }
      var netA = Math.max(0, n1 + t1 * (1 - gainRate * 0.20315) - tax1 * 0.1);
      var netB = Math.max(0, n2 + t2 * (1 - gainRate * 0.20315) - tax2 * 0.1);
      var diff = Math.max(0, netA - netB);
      setText('outKpi1', man(netA));
      setText('outKpi2', man(netB));
      setText('outKpi3', '+' + man(diff));
      setText('outKpi4', '20.315% \u975e\u8ab2\u7a0e\u52b9\u679c');
    } else if (toolId === 'gba-age55-lump') {
      var cap = clamp(num('inCap', 1500), 100, 10000);
      var splitY = clamp(num('inSplit', 3), 1, 5);
      var mix = val('inMix', 'barbell');
      var dd = mix === 'sp500' ? 0.509 : (mix === 'smh' ? 0.746 : 0.278);
      var recLump = mix === 'sp500' ? 56 : (mix === 'smh' ? 89 : 19);
      var worstLump = cap * dd;
      var worstSplit = cap * dd * (0.45 + 0.55 / splitY);
      var recSplit = Math.round(recLump * (0.55 + 0.45 / splitY));
      setText('outKpi1', '-' + man(worstLump));
      setText('outKpi2', '-' + man(worstSplit));
      setText('outKpi3', recLump + '\u30f6\u6708 -> ' + recSplit + '\u30f6\u6708');
      setText('outKpi4', man(cap / splitY) + '/\u5e74');
    }
    try {
      if (typeof window !== 'undefined' && typeof CustomEvent === 'function') {
        window.dispatchEvent(new CustomEvent('dc:tom-tool-calculated', {
          detail: { group: 'C', toolId: toolId, userTriggered: Boolean(userTriggered) }
        }));
      }
    } catch (_ev) {}
  }

  var inputs = app.querySelectorAll('input, select');
  for (var k = 0; k < inputs.length; k++) {
    inputs[k].addEventListener('input', function () { recalc(true); });
    inputs[k].addEventListener('change', function () { recalc(true); });
  }
  recalc(false);
})();
