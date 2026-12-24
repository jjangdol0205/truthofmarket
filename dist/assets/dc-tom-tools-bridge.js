/* TruthOfMarket /tools/* Local Personalized Email & $12 Simulator Bridge (Strict CSP, Zero-Data-Leakage, 100% ASCII) */
(function (global) {
  'use strict';
  if (typeof global === 'undefined' || typeof global.document === 'undefined') return;

  var doc = global.document;

  function isToolsPath() {
    try {
      var pn = String((global.location && global.location.pathname) || '').toLowerCase();
      return pn === '/tools' || pn.indexOf('/tools/') === 0;
    } catch (_e) {
      return false;
    }
  }

  function cleanText(raw) {
    return String(raw === undefined || raw === null ? '' : raw).replace(/\s+/g, ' ').trim();
  }

  function getText(id) {
    var el = doc.getElementById(id);
    return el ? cleanText(el.textContent) : '';
  }

  function getNum(id, fallback) {
    var el = doc.getElementById(id);
    if (!el) return fallback;
    var n = parseFloat(el.value);
    return isFinite(n) ? n : fallback;
  }

  function fmtUsd(n) {
    var v = Math.round(Math.abs(Number(n) || 0));
    return (Number(n) < 0 ? '-$' : '$') + v.toLocaleString('en-US');
  }

  function parseDollarAmount(txt) {
    var m = String(txt || '').replace(/,/g, '').match(/-?\$?\s*(\d+(?:\.\d+)?)/);
    if (!m) return 0;
    var val = parseFloat(m[1]);
    return String(txt || '').indexOf('-') >= 0 ? -val : val;
  }

  function getToolSlug() {
    var calcRoot = doc.getElementById('dcCalcRoot');
    if (calcRoot && calcRoot.getAttribute('data-calc-id')) {
      return cleanText(calcRoot.getAttribute('data-calc-id'));
    }
    var typeA = doc.getElementById('dcTypeAToolApp');
    if (typeA && typeA.getAttribute('data-tool')) {
      var mapC = {
        'tom-crash-y1': 'first-year-crash-survival',
        'tom-irmaa-63': 'medicare-irmaa-property-sale-63',
        'tom-retire-62': 'retire-at-62-401k-withdrawal',
        'tom-rule-55': 'rule-of-55-401k-bridge'
      };
      var tid = cleanText(typeA.getAttribute('data-tool'));
      if (mapC[tid]) return mapC[tid];
    }
    if (doc.getElementById('dcSeasonalToolApp') && doc.getElementById('rmdAge')) {
      return 'rmd-sgov-buffer';
    }
    try {
      var pn = String((global.location && global.location.pathname) || '').toLowerCase();
      var m = pn.match(/^\/tools\/([a-z0-9-]+?)(?:\.html)?\/?$/);
      if (m && m[1] !== 'index') return m[1];
    } catch (_p) {}
    return '';
  }

  function readLocalSnapshot(slug) {
    if (slug === 'rmd-sgov-buffer') {
      return {
        rmdAge: getNum('rmdAge', 73),
        rmdAnnual: getText('outRmdAnnual'),
        bufferStatus: getText('outBufferStatus'),
        targetLabel: getText('outTargetLabel'),
        targetAmt: getText('outTarget24')
      };
    }
    if (slug === 'first-year-crash-survival' || slug === 'medicare-irmaa-property-sale-63' || slug === 'retire-at-62-401k-withdrawal' || slug === 'rule-of-55-401k-bridge') {
      return {
        inBal: getNum('inBal', 0),
        inDraw: getNum('inDraw', 0),
        inDrop: getNum('inDrop', 35),
        inBuf: getNum('inBuf', 24),
        inSpend: getNum('inSpend', 58000),
        inSsAge: getNum('inSsAge', 67),
        inAge: getNum('inAge', 55),
        k1: getText('outKpi1'),
        k2: getText('outKpi2'),
        k3: getText('outKpi3'),
        k4: getText('outKpi4'),
        summary: getText('outSummary')
      };
    }
    return {
      inA: getNum('inA', 0),
      inB: getNum('inB', 0),
      inC: getNum('inC', 0),
      k1: getText('k1'),
      k2: getText('k2'),
      k3: getText('k3'),
      note: getText('dcNote')
    };
  }

  function buildBridgeCopy(slug, snap) {
    if (!slug || !snap) return null;

    if (slug === '4-percent-rule-bear-market-start') {
      var wRate = Number(snap.inB || 4.0);
      var y1Drop = Math.round(Number(snap.inC || 28));
      var savedNum = parseDollarAmount(snap.k3);
      var isRisk = (wRate >= 4.0 || y1Drop >= 25 || savedNum >= 50000);
      return {
        state: isRisk ? 'risk' : 'calm',
        emailBadge: isRisk
          ? ('YOUR CRASH RESULT: ' + snap.k3 + ' AT STAKE')
          : ('YOUR CRASH RESULT: ' + snap.k3 + ' PROTECTED'),
        emailCopy: isRisk
          ? ('In your -' + y1Drop + '% Year-1 test at a ' + wRate.toFixed(1) + '% draw, a 24-month SGOV reserve preserved ' + snap.k3 + ' over 10 years. Get the weekday Morning Bell SMH x XLV stress score so you see drawdowns building early.')
          : ('Your ' + wRate.toFixed(1) + '% draw held up with ' + snap.k3 + ' preserved by Year 10. Use the free Morning Bell weekday temperature note to track equity risk and refill cash in calm markets.'),
        simBadge: 'EXTEND YOUR ' + wRate.toFixed(1) + '% CRASH TEST TO 30 YEARS',
        simCopy: 'Run your ' + fmtUsd(snap.inA || 1000000) + ' portfolio across full 30-year 2000, 2008, and 2022 bear-market timelines privately on your own PC. Save the $12 Offline HTML Simulator once with zero recurring fee.'
      };
    }

    if (slug === 'irmaa-2026-bracket-cliff') {
      var crossed = String(snap.note || '').indexOf('ALERT:') === 0;
      var surNum = parseDollarAmount(snap.k2);
      var isRiskI = crossed || surNum > 0;
      return {
        state: isRiskI ? 'risk' : 'calm',
        emailBadge: isRiskI
          ? ('YOUR IRMAA RESULT: ' + snap.k1 + ' (' + snap.k2 + ')')
          : ('YOUR IRMAA RESULT: ' + snap.k1 + ' (' + snap.k3 + ')'),
        emailCopy: isRiskI
          ? ('Your scenario places Medicare Part B and Part D surcharges at ' + snap.k2 + ' in ' + snap.k1 + '. Join the free Morning Bell weekday note for cash-bucket rules that help stage taxable withdrawals.')
          : ('Your combined MAGI stays inside ' + snap.k1 + ' with ' + snap.k3 + ' before the next cliff. Follow the free Morning Bell weekday note to monitor market swings before realizing gains or conversions.'),
        simBadge: 'PLAN AROUND YOUR ' + snap.k1.toUpperCase() + ' CLIFF',
        simCopy: 'Map 30 years of withdrawals, SGOV cash buffers, and Social Security timing on your own device without uploading tax figures. One-time $12 offline HTML file, no subscription.'
      };
    }

    if (slug === 'roth-conversion-ladder-62') {
      var effRate = Number(snap.inC || 18);
      var convNum = parseDollarAmount(snap.k1);
      var isRiskR = effRate >= 22 || convNum >= 400000;
      return {
        state: isRiskR ? 'risk' : 'calm',
        emailBadge: 'YOUR ROTH LADDER: ' + snap.k3 + ' AT AGE 73',
        emailCopy: 'Shifting ' + snap.k1 + ' before age 73 trims projected Year-1 RMDs (' + snap.k3 + '). Receive the free Morning Bell weekday temperature note so you can spot market pullbacks for annual conversions.',
        simBadge: 'PAIR YOUR ' + snap.k1 + ' LADDER WITH 30-YR MATH',
        simCopy: 'Combine your 11-year Roth conversion pace with a 30-year withdrawal and crash-buffer simulation privately on your own computer. One-time $12 offline HTML Simulator.'
      };
    }

    if (slug === 'social-security-62-vs-67-breakeven') {
      var diffNum = parseDollarAmount(snap.k3);
      var isRiskS = diffNum > 0;
      return {
        state: isRiskS ? 'risk' : 'calm',
        emailBadge: 'YOUR BREAK-EVEN: ' + snap.k2 + ' (' + snap.k3 + ')',
        emailCopy: 'Waiting until 67 breaks even at ' + snap.k2 + ' and changes lifetime payout by ' + snap.k3 + ', provided your portfolio survives the 5-year bridge. Get the weekday Morning Bell stress reading to guard your bridge years.',
        simBadge: 'MODEL YOUR AGE 62 TO 67 BRIDGE OFFLINE',
        simCopy: 'Test how your portfolio handles 5 years of higher withdrawals before Social Security begins at 67, including a Year-1 market drop. Save the private $12 HTML Simulator once.'
      };
    }

    if (slug === 'treasury-ladder-vs-sgov-yield') {
      var savedHysa = parseDollarAmount(snap.k3);
      var isRiskT = savedHysa >= 500;
      return {
        state: isRiskT ? 'risk' : 'calm',
        emailBadge: 'YOUR CASH EDGE: ' + snap.k3 + ' PER YEAR',
        emailCopy: 'Keeping your reserve in short Treasuries yields ' + snap.k1 + ' after taxes (' + snap.k3 + '). Get the free Morning Bell weekday note for short-Treasury rate cues alongside SMH x XLV equity risk readings.',
        simBadge: 'PUT YOUR ' + fmtUsd(snap.inA || 150000) + ' RESERVE INTO A 30-YR PLAN',
        simCopy: 'See how a dedicated Treasury cash sleeve pairs with equity withdrawals during multi-year bear markets. Run full 30-year offline stress checks on your PC with the $12 HTML Simulator.'
      };
    }

    if (slug === 'safe-withdrawal-rate-crash-tester') {
      var swrRate = Number(snap.inB || 4.0);
      var swrBuf = Math.round(Number(snap.inC || 24));
      var isRiskSwr = swrRate >= 4.0 || swrBuf < 24;
      return {
        state: isRiskSwr ? 'risk' : 'calm',
        emailBadge: isRiskSwr
          ? ('YOUR SWR TEST: ' + snap.k3 + ' BUFFER EDGE')
          : ('YOUR SWR TEST: ' + snap.k2 + ' AT YEAR 10'),
        emailCopy: isRiskSwr
          ? ('At a ' + swrRate.toFixed(1) + '% draw with a ' + swrBuf + '-month reserve, Year-10 capital ends at ' + snap.k2 + ' (' + snap.k3 + ' vs no buffer). Get the weekday Morning Bell stress score to protect early retirement withdrawals.')
          : ('Your ' + swrRate.toFixed(1) + '% draw with ' + swrBuf + ' months of SGOV cash holds ' + snap.k2 + ' at Year 10 (' + snap.k3 + ' ahead). Follow the free Morning Bell weekday note to monitor market stress before refilling cash.'),
        simBadge: 'EXTEND YOUR ' + swrRate.toFixed(1) + '% DRAW TO 30 YEARS',
        simCopy: 'This chart models 10 years. Test your ' + swrRate.toFixed(1) + '% withdrawal rate and ' + swrBuf + '-month SGOV cushion across full 30-year historical crashes privately on your PC for $12 one-time.'
      };
    }

    if (slug === 'smh-xlv-drawdown-recovery-calculator') {
      var wSmh = Math.round(Number(snap.inA || 35));
      var wXlv = Math.round(Number(snap.inB || 45));
      var wSgov = Math.max(0, 100 - wSmh - wXlv);
      var ddAbs = Math.abs(parseDollarAmount(snap.k1));
      var isRiskMix = ddAbs >= 30 || wSgov < 15;
      return {
        state: isRiskMix ? 'risk' : 'calm',
        emailBadge: isRiskMix
          ? ('YOUR MIX RISK: ' + snap.k1 + ' (' + snap.k2 + ')')
          : ('YOUR MIX PROFILE: ' + snap.k1 + ' (' + snap.k3 + ')'),
        emailCopy: isRiskMix
          ? ('Your ' + wSmh + '/' + wXlv + '/' + wSgov + ' mix carries a ' + snap.k1 + ' stress drawdown and ' + snap.k2 + ' recovery estimate. Get the weekday Morning Bell SMH x XLV temperature note to watch overheating before drops hit.')
          : ('Your blended sleeve limits stress drawdown to ' + snap.k1 + ' with ' + snap.k2 + ' recovery and ' + snap.k3 + '. Follow the calm weekday Morning Bell note to keep growth and healthcare weights steady.'),
        simBadge: 'TEST YOUR ' + wSmh + '/' + wXlv + '/' + wSgov + ' MIX WITH WITHDRAWALS',
        simCopy: 'See how your exact SMH, XLV, and SGOV weights hold up when monthly retirement withdrawals continue through a bear market. Save the offline $12 HTML Simulator to your device.'
      };
    }

    if (slug === 'social-security-62-vs-67-vs-70-breakeven') {
      return {
        state: 'calm',
        emailBadge: 'YOUR SS RESULT: BREAK-EVEN ' + snap.k2,
        emailCopy: 'Delaying from 62 to 70 shifts your monthly check (' + snap.k1 + '), with a ' + snap.k2 + ' break-even and ' + snap.k3 + '. Get the free Morning Bell weekday note to monitor equity risk during your bridge years.',
        simBadge: 'BUILD YOUR DELAY-TO-70 BRIDGE OFFLINE',
        simCopy: 'Compare Social Security claiming at 62, 67, or 70 alongside 30 years of portfolio withdrawals and crash buffers. One-time $12 offline HTML tool, zero login.'
      };
    }

    if (slug === 'sgov-cash-sweep-drag-calculator') {
      var lostY1 = parseDollarAmount(snap.k1);
      var isRiskDrag = lostY1 >= 1500;
      return {
        state: isRiskDrag ? 'risk' : 'calm',
        emailBadge: 'YOUR SWEEP DRAG: ' + snap.k1 + ' LOST',
        emailCopy: 'Leaving idle cash in a low bank sweep gives up ' + snap.k1 + ' now and ' + snap.k3 + ' over 10 years. Join the free Morning Bell weekday note for short-Treasury reserve benchmarks and calm equity risk cues.',
        simBadge: 'TURN YOUR ' + snap.k3 + ' DRAG INTO A BUFFER',
        simCopy: 'Model how moving idle cash into a 24-month Treasury reserve strengthens 30-year retirement survival. Download the private $12 Offline HTML Simulator to test your exact numbers.'
      };
    }

    if (slug === 'retirement-healthcare-inflation-after-60') {
      var medInf = Number(snap.inC || 5.5);
      var cum10 = parseDollarAmount(snap.k3);
      var isRiskHc = medInf >= 5.0 || cum10 >= 150000;
      return {
        state: isRiskHc ? 'risk' : 'calm',
        emailBadge: 'YOUR 10-YR OUTLAY: ' + snap.k3 + ' (' + snap.k2 + ' AT Y10)',
        emailCopy: 'Medical and home outlays climb from ' + snap.k1 + ' to ' + snap.k2 + ' by Year 10 (' + snap.k3 + ' cumulative). Get the free Morning Bell weekday note for cash-bucket rules that shield surprise bills from bear markets.',
        simBadge: 'STRESS-TEST ' + snap.k3 + ' IN RISING COSTS',
        simCopy: 'Layer rising healthcare inflation on top of 30-year retirement withdrawals and crash buffers privately on your own PC. One-time $12 offline HTML app.'
      };
    }

    if (slug === 'roth-conversion-ladder-bracket-estimator') {
      var safeNum = parseDollarAmount(snap.k3);
      var isRiskBr = safeNum <= 15000;
      return {
        state: isRiskBr ? 'risk' : 'calm',
        emailBadge: isRiskBr
          ? ('TIGHT HEADROOM: ' + snap.k3 + ' SAFE ROOM')
          : ('YOUR SAFE CONVERSION ROOM: ' + snap.k3),
        emailCopy: isRiskBr
          ? ('You have ' + snap.k3 + ' of room before crossing your tax ceiling or Medicare IRMAA cliff. Join the weekday Morning Bell note to watch market pullbacks when lower-price Roth conversions go further.')
          : ('Your inputs leave ' + snap.k3 + ' of conversion room under both your tax bracket and IRMAA threshold. Follow the free Morning Bell note to watch equity stress before executing annual conversions.'),
        simBadge: 'PAIR ' + snap.k3 + ' CONVERSIONS WITH 30-YR MATH',
        simCopy: 'Test how pre-RMD withdrawals and Roth conversions work alongside a 24-month SGOV cash cushion offline. Save the private HTML Simulator once for $12.'
      };
    }

    if (slug === 'pension-lump-sum-vs-annuity-calculator') {
      var impRate = parseDollarAmount(snap.k1);
      var leftY24 = parseDollarAmount(snap.k3);
      var isRiskPen = impRate >= 6.0 || leftY24 <= 0;
      return {
        state: isRiskPen ? 'risk' : 'calm',
        emailBadge: 'PENSION CHECK: ' + snap.k1 + ' (' + snap.k3 + ')',
        emailCopy: isRiskPen
          ? ('Matching a ' + snap.k1 + ' implied pension payout shows ' + snap.k3 + ' under steady returns, so an early bear market can strain a lump sum fast. Get the weekday Morning Bell stress score before making a permanent election.')
          : ('Your lump-sum test shows a ' + snap.k1 + ' implied payout with ' + snap.k2 + ' break-even and ' + snap.k3 + '. Follow the free Morning Bell weekday note to monitor equity risk and Treasury cushion rules.'),
        simBadge: 'CRASH-TEST YOUR LUMP SUM OFFLINE',
        simCopy: 'Steady-return charts hide early bear markets. Stress-test your lump sum against 2000, 2008, and 2022 crashes privately on your own computer with the $12 Offline HTML Simulator.'
      };
    }

    if (slug === 'retire-at-58-aca-subsidy-bridge') {
      var hasGap = String(snap.k3 || '').toLowerCase().indexOf('shortfall') >= 0;
      return {
        state: hasGap ? 'risk' : 'calm',
        emailBadge: hasGap
          ? ('BRIDGE GAP: ' + snap.k3 + ' BEFORE AGE 65')
          : ('YOUR BRIDGE: ' + snap.k2 + ' (' + snap.k3 + ')'),
        emailCopy: hasGap
          ? ('Funding ' + snap.k1 + ' requires ' + snap.k2 + ', leaving ' + snap.k3 + ' beyond your taxable pool. Get the free Morning Bell weekday note for cash-reserve and withdrawal cues that help protect ACA MAGI.')
          : ('Your taxable and SGOV pool covers the ' + snap.k2 + ' bridge across ' + snap.k1 + '. Use the free Morning Bell weekday note to watch equity stress while spending cash first.'),
        simBadge: 'MAP YOUR ' + snap.k1.toUpperCase() + ' BRIDGE + 30-YR PLAN',
        simCopy: 'Run your pre-Medicare bridge alongside 30-year retirement withdrawals and crash buffers with zero account figures uploaded. One-time $12 offline HTML Simulator.'
      };
    }

    if (slug === 'dividend-trap-vs-total-return-buffer') {
      var gapDiv = parseDollarAmount(snap.k3);
      var isRiskDiv = gapDiv > 0;
      return {
        state: isRiskDiv ? 'risk' : 'calm',
        emailBadge: 'NAV DECAY CHECK: ' + snap.k3 + ' GAP OVER 10 YRS',
        emailCopy: 'In your test, chasing high yield eroded principal to ' + snap.k1 + ' versus ' + snap.k2 + ' with balanced total-return draws (' + snap.k3 + ' spread). Get the free Morning Bell SMH x XLV note to track balance without yield traps.',
        simBadge: 'COMPARE TOTAL-RETURN DRAWS OVER 30 YRS',
        simCopy: 'Stress-test a balanced equity and SGOV cash-buffer withdrawal plan across 30 years offline. Save the private HTML Simulator once for $12, zero subscription.'
      };
    }

    if (slug === 'couple-retirement-longevity-gap-planner') {
      var gapYr = parseDollarAmount(snap.k2);
      var isRiskCpl = gapYr > 0;
      return {
        state: isRiskCpl ? 'risk' : 'calm',
        emailBadge: 'SURVIVOR GAP: ' + snap.k1 + ' (' + snap.k2 + ')',
        emailCopy: 'When one check stops, household Social Security drops by ' + snap.k1 + ' and creates a ' + snap.k2 + ' annual gap (' + snap.k3 + '). Get the free Morning Bell weekday note to keep your couple reserve resilient.',
        simBadge: 'PROTECT THE SURVIVING SPOUSE OFFLINE',
        simCopy: 'Model the surviving-spouse income drop and single-filer tax shift across 30 years of market crashes on your own PC. Download the private $12 HTML Simulator once.'
      };
    }

    if (slug === 'first-year-crash-survival') {
      var dropC = Math.round(Number(snap.inDrop || 35));
      var bufC = Math.round(Number(snap.inBuf || 24));
      var isRiskY1 = dropC >= 30 || bufC < 24;
      return {
        state: isRiskY1 ? 'risk' : 'calm',
        emailBadge: 'YOUR YEAR-1 CRASH TEST: ' + snap.k4 + ' SAVED',
        emailCopy: 'A -' + dropC + '% Year-1 drop shows why a ' + bufC + '-month SGOV reserve (' + snap.k1 + ') preserves ' + snap.k4 + ' over 10 years. Get the weekday Morning Bell SMH x XLV stress note before drawdowns begin.',
        simBadge: 'RUN THIS -' + dropC + '% CRASH OVER 30 YEARS',
        simCopy: 'Extend your Year-1 crash check to a full 30-year withdrawal timeline with custom cash buffers and Social Security start dates. One-time $12 private HTML file.'
      };
    }

    if (slug === 'medicare-irmaa-property-sale-63') {
      var isTierZero = String(snap.k3 || '').indexOf('Tier 0') === 0;
      return {
        state: isTierZero ? 'calm' : 'risk',
        emailBadge: isTierZero
          ? ('PROPERTY SALE RESULT: ' + snap.k3)
          : ('PROPERTY SALE IRMAA: ' + snap.k4),
        emailCopy: isTierZero
          ? ('Your modeled sale stays inside ' + snap.k3 + ' (' + snap.k4 + '). Get the free Morning Bell weekday note to monitor market stress and time future withdrawals cleanly.')
          : ('With ' + snap.k1 + ' taxable gain, your 2-year lookback lands in ' + snap.k3 + ' (' + snap.k4 + '). Join the free Morning Bell weekday note for cash-bucket rules that help avoid stacking extra capital gains on top.'),
        simBadge: 'STAGE YOUR SALE PROCEEDS OFFLINE',
        simCopy: 'Model how to park sale proceeds into an SGOV cash runway and balanced equity sleeves across 30 retirement years without sharing figures online. One-time $12 HTML app.'
      };
    }

    if (slug === 'retire-at-62-401k-withdrawal') {
      var wrStart = parseDollarAmount(String(snap.k3 || '').split('->')[0]);
      var bridgeYrs = Math.max(0, Number(snap.inSsAge || 67) - 62);
      var isRisk62 = wrStart >= 5.0 || bridgeYrs >= 5;
      return {
        state: isRisk62 ? 'risk' : 'calm',
        emailBadge: 'YOUR AGE-62 BRIDGE: ' + snap.k1 + ' (' + snap.k3 + ')',
        emailCopy: isRisk62
          ? ('Your pre-Social Security draw rate starts high (' + snap.k3 + ') across ' + snap.k4 + ', needing ' + snap.k2 + ' in SGOV cash. Get the free Morning Bell weekday note to track equity drawdowns during your bridge.')
          : ('Your plan calls for ' + snap.k1 + ' before Social Security begins and ' + snap.k2 + ' in short Treasuries. Follow the calm weekday Morning Bell note for market temperature and cash-cushion cues.'),
        simBadge: 'TEST YOUR AGE-62 BRIDGE OVER 30 YEARS',
        simCopy: 'Check how your 401(k) survives early withdrawals plus a bear market before Social Security kicks in. Save the private $12 Offline HTML Simulator to your PC or tablet.'
      };
    }

    if (slug === 'rule-of-55-401k-bridge') {
      var yrs55 = parseDollarAmount(snap.k1);
      var isRisk55 = yrs55 >= 3.0;
      return {
        state: isRisk55 ? 'risk' : 'calm',
        emailBadge: 'RULE OF 55 RESULT: ' + snap.k3 + ' PENALTY SAVED',
        emailCopy: 'Keeping funds in your current 401(k) saves ' + snap.k3 + ' across ' + snap.k1 + ' while needing ' + snap.k4 + ' in short-term cash. Get the weekday Morning Bell stress note to shield your bridge from early crashes.',
        simBadge: 'CRASH-TEST YOUR ' + snap.k1.toUpperCase() + ' BRIDGE OFFLINE',
        simCopy: 'Combine your Rule-of-55 bridge draws with 30-year sequence-risk stress tests on your own computer. One-time $12 offline HTML tool, zero login.'
      };
    }

    if (slug === 'rmd-sgov-buffer') {
      var isShortfall = String(snap.bufferStatus || '').toLowerCase().indexOf('shortfall') >= 0;
      var ageR = Math.round(Number(snap.rmdAge || 73));
      return {
        state: isShortfall ? 'risk' : 'calm',
        emailBadge: 'YOUR RMD BUFFER: ' + snap.bufferStatus.toUpperCase(),
        emailCopy: isShortfall
          ? ('Your age-' + ageR + ' RMD is ' + snap.rmdAnnual + '/yr and your cash reserve shows ' + snap.bufferStatus + ' against your ' + snap.targetLabel + ' (' + snap.targetAmt + '). Get the weekday Morning Bell stress note so you can build cash before bear markets force sales.')
          : ('Your age-' + ageR + ' RMD (' + snap.rmdAnnual + '/yr) is covered (' + snap.bufferStatus + '). Follow the free Morning Bell weekday temperature note to monitor equity stress and refill your SGOV sleeve on schedule.'),
        simBadge: 'SIMULATE YOUR ' + snap.rmdAnnual + '/YR RMD FOR 30 YRS',
        simCopy: 'Take your age-' + ageR + ' RMD and 3-bucket cash runway offline to stress-test multi-year bear markets privately on your own PC. One-time $12 HTML Simulator, no subscription.'
      };
    }

    return null;
  }

  function findEmailTarget() {
    var crmBox = doc.querySelector('section.crm-box');
    if (crmBox) return { mountParent: crmBox, highlightEl: crmBox };
    var signupBox = doc.querySelector('section.signup-box');
    if (signupBox) return { mountParent: signupBox, highlightEl: signupBox };
    var form = doc.querySelector('form[data-dc-pseo-signup]');
    if (form) {
      var card = form.closest ? form.closest('section.card, section') : form.parentElement;
      if (card) return { mountParent: card, highlightEl: card };
    }
    return null;
  }

  function findSim12Target() {
    var spot = doc.querySelector('.spotlight-card');
    if (spot) {
      var inner = spot.querySelector('div');
      return { mountParent: inner || spot, highlightEl: spot };
    }
    var whop12 = doc.querySelector('a[href*="plan_hCBWEBBRq7WwD"]');
    if (!whop12) return null;
    var rmdCard = whop12.closest ? whop12.closest('section[aria-label="Standalone Offline Retirement Simulator"]') : null;
    if (rmdCard) return { mountParent: rmdCard, highlightEl: rmdCard };
    var rowDiv = whop12.parentElement;
    if (rowDiv) return { mountParent: rowDiv, highlightEl: rowDiv };
    return null;
  }

  function renderBridgeNode(target, kind, state, badgeText, copyText) {
    if (!target || !target.mountParent) return;
    var parent = target.mountParent;
    var existing = doc.querySelector('[data-dc-bridge="' + kind + '"]');
    if (!existing) {
      existing = doc.createElement('div');
      existing.className = 'dc-tool-bridge';
      existing.setAttribute('data-dc-bridge', kind);
      existing.setAttribute('role', 'status');
      existing.setAttribute('aria-live', 'polite');

      var badgeEl = doc.createElement('div');
      badgeEl.className = 'dc-tool-bridge-badge';
      existing.appendChild(badgeEl);

      var copyEl = doc.createElement('p');
      copyEl.className = 'dc-tool-bridge-copy';
      existing.appendChild(copyEl);

      var privEl = doc.createElement('p');
      privEl.className = 'dc-tool-bridge-privacy';
      privEl.textContent = kind === 'email'
        ? 'Calculated locally. If you request your email summary, only your rounded scenario inputs are saved to send it.'
        : 'Calculated locally in your browser. No account or brokerage login required.';
      existing.appendChild(privEl);

      parent.insertBefore(existing, parent.firstChild);
    }

    existing.setAttribute('data-bridge-state', state);
    var b = existing.querySelector('.dc-tool-bridge-badge');
    var c = existing.querySelector('.dc-tool-bridge-copy');
    if (b) b.textContent = badgeText;
    if (c) c.textContent = copyText;

    if (target.highlightEl) {
      target.highlightEl.classList.add('dc-bridge-highlighted');
      target.highlightEl.setAttribute('data-bridge-highlight', state);
    }
  }

  function formatScenarioTag(summary) {
    if (!summary || typeof summary !== 'object') return '';
    var parts = [];
    if (typeof summary.portfolio_usd === 'number' && summary.portfolio_usd >= 10000) {
      parts.push('$' + Math.round(summary.portfolio_usd).toLocaleString('en-US'));
    }
    if (typeof summary.withdrawal_rate_pct === 'number' && summary.withdrawal_rate_pct > 0) {
      parts.push(summary.withdrawal_rate_pct.toFixed(1) + '% draw');
    } else if (typeof summary.monthly_withdrawal_usd === 'number' && summary.monthly_withdrawal_usd >= 100) {
      parts.push('$' + Math.round(summary.monthly_withdrawal_usd).toLocaleString('en-US') + '/mo');
    }
    if (typeof summary.smh_pct === 'number' && typeof summary.xlv_pct === 'number' && typeof summary.sgov_pct === 'number') {
      parts.push(summary.smh_pct + '/' + summary.xlv_pct + '/' + summary.sgov_pct + ' mix');
    } else if (typeof summary.cash_buffer_months === 'number' && summary.cash_buffer_months > 0 && parts.length < 2) {
      parts.push(summary.cash_buffer_months + '-mo buffer');
    }
    return parts.slice(0, 2).join(' | ');
  }

  function syncEditorMemoHeading() {
    try {
      if (!isToolsPath()) return;
      var slug = getToolSlug();
      if (!slug) return;
      var emailTarget = findEmailTarget();
      if (!emailTarget || !emailTarget.mountParent) return;
      var crmSummary = buildCrmSummary();
      var scenarioTag = formatScenarioTag(crmSummary);
      var boxEl = emailTarget.mountParent;
      var formHeading = boxEl.querySelector('h2, h3');
      if (formHeading) {
        formHeading.textContent = scenarioTag
          ? ('Email yourself a 2000/2008/2022 crash-buffer note for your ' + scenarioTag + ' scenario')
          : 'Email yourself a 2000/2008/2022 crash-buffer note for your scenario';
      }
      var submitBtn = boxEl.querySelector('form button[type="submit"]');
      if (submitBtn && !submitBtn.disabled) {
        submitBtn.textContent = scenarioTag
          ? ('Email My ' + scenarioTag + ' Note \u2192')
          : 'Email My Crash-Buffer Note \u2192';
      }
    } catch (_u) {}
  }

  function applyLocalBridge() {
    if (!isToolsPath()) return;
    var slug = getToolSlug();
    if (!slug) return;
    var snap = readLocalSnapshot(slug);
    var copy = buildBridgeCopy(slug, snap);
    if (!copy) return;

    var crmSummary = buildCrmSummary();
    var scenarioTag = formatScenarioTag(crmSummary);

    var emailTarget = findEmailTarget();
    var simTarget = findSim12Target();
    if (emailTarget) {
      var emailCopyWithPers = copy.emailCopy;
      if (emailCopyWithPers.indexOf('personalized to your scenario inputs') < 0) {
        emailCopyWithPers = emailCopyWithPers + ' Request a free stress-test summary personalized to your scenario inputs' + (scenarioTag ? (' (' + scenarioTag + ')') : '') + '.';
      }
      renderBridgeNode(emailTarget, 'email', copy.state, copy.emailBadge, emailCopyWithPers);
      syncEditorMemoHeading();
    }
    if (simTarget) {
      renderBridgeNode(simTarget, 'sim12', copy.state, copy.simBadge, copy.simCopy);
    }
  }

  function ensureToolPdfPreviewThumb() {
    try {
      if (!isToolsPath()) return;
      var form = doc.querySelector('form[data-dc-pseo-signup="1"]');
      if (!form || !form.parentElement) return;
      var box = form.closest('[data-dc-editor-memo-form="1"]') || form.parentElement;
      if (box.querySelector('[data-tom-tool-pdf-preview="1"]')) return;
      var fig = doc.createElement('figure');
      fig.className = 'tom-tool-pdf-preview';
      fig.setAttribute('data-tom-tool-pdf-preview', '1');
      var img = doc.createElement('img');
      img.src = '/assets/previews/tom-sample-2p-p1.webp';
      img.alt = 'Actual Page 1 of The Calm Retirement Blueprint 2-page free PDF';
      img.width = 792;
      img.height = 1107;
      img.loading = 'eager';
      img.decoding = 'async';
      var cap = doc.createElement('figcaption');
      cap.className = 'tom-tool-pdf-preview-meta';
      var st = doc.createElement('strong');
      st.textContent = 'The Calm Retirement Blueprint (Free 2-Page Excerpt)';
      var sp = doc.createElement('span');
      sp.textContent = 'Actual Page 1 of the free 2-page PDF. Includes 2000, 2008, and 2022 drawdown tables and a brokerage limit-order checklist.';
      cap.appendChild(st);
      cap.appendChild(sp);
      fig.appendChild(img);
      fig.appendChild(cap);
      form.parentElement.insertBefore(fig, form);
    } catch (_pErr) {}
  }

  function bindBridge() {
    if (!isToolsPath()) return;
    ensureToolPdfPreviewThumb();
    var slug = getToolSlug();
    if (!slug) return;

    setTimeout(syncEditorMemoHeading, 60);

    var userHasInteracted = false;

    function onUserTrigger() {
      userHasInteracted = true;
      setTimeout(applyLocalBridge, 0);
    }

    global.addEventListener('dc:tom-tool-calculated', function (ev) {
      if (ev && ev.detail && ev.detail.userTriggered === true) {
        userHasInteracted = true;
        applyLocalBridge();
      } else if (userHasInteracted) {
        applyLocalBridge();
      }
    });

    // Fallback DOM interaction listeners strictly scoped to calculator container (never fires on initial load)
    var calcScope = doc.getElementById('dcCalcRoot') || doc.getElementById('dcTypeAToolApp') || doc.getElementById('dcSeasonalToolApp');
    if (calcScope) {
      var ctrls = calcScope.querySelectorAll('input:not([type="email"]):not([name="website_hp"]), select');
      for (var i = 0; i < ctrls.length; i++) {
        if (ctrls[i].closest && ctrls[i].closest('form[data-dc-pseo-signup], form[data-dc-post1218-crm]')) continue;
        ctrls[i].addEventListener('input', onUserTrigger);
        ctrls[i].addEventListener('change', onUserTrigger);
      }
      var presets = calcScope.querySelectorAll('[data-preset], [data-rmd-preset], button[data-calc-run]');
      for (var j = 0; j < presets.length; j++) {
        presets[j].addEventListener('click', onUserTrigger);
      }
    }
  }

  if (isToolsPath()) {
    if (doc.readyState === 'loading') {
      doc.addEventListener('DOMContentLoaded', bindBridge);
    } else {
      bindBridge();
    }
  }

  function numOrNull(v, minV, maxV, decimals) {
    var n = Number(v);
    if (!isFinite(n) || n < minV || n > maxV) return null;
    if (decimals === 1) return Math.round(n * 10) / 10;
    return Math.round(n);
  }

  function buildCrmSummary() {
    if (!isToolsPath()) return null;
    var slug = getToolSlug();
    if (!slug || !/^[a-z0-9-]{2,64}$/.test(slug)) return null;
    var snap = readLocalSnapshot(slug);
    var copy = buildBridgeCopy(slug, snap);
    var fg = (global && global.__dcTomLatestFg) ? global.__dcTomLatestFg : {};
    var riskState = (copy && (copy.state === 'risk' || copy.state === 'calm')) ? copy.state : '';

    var port = null;
    var moDraw = null;
    var wRate = null;
    var horYrs = null;
    var bufMo = null;
    var smhPct = null;
    var xlvPct = null;
    var sgovPct = null;
    var weakKey = 'steady_baseline';

    if (slug === '4-percent-rule-bear-market-start') {
      port = numOrNull(snap.inA, 10000, 50000000, 0);
      wRate = numOrNull(snap.inB, 0.5, 25.0, 1);
      if (port !== null && wRate !== null) moDraw = numOrNull((port * (wRate / 100)) / 12, 100, 250000, 0);
      bufMo = 24;
      horYrs = 10;
      weakKey = (wRate !== null && wRate >= 4.5) ? 'high_draw_rate' : (riskState === 'risk' ? 'sequence_crash' : 'steady_baseline');
    } else if (slug === 'safe-withdrawal-rate-crash-tester') {
      port = numOrNull(snap.inA, 10000, 50000000, 0);
      wRate = numOrNull(snap.inB, 0.5, 25.0, 1);
      if (port !== null && wRate !== null) moDraw = numOrNull((port * (wRate / 100)) / 12, 100, 250000, 0);
      bufMo = numOrNull(snap.inC, 0, 120, 0);
      horYrs = 10;
      weakKey = (bufMo !== null && bufMo < 24)
        ? 'thin_cash_buffer'
        : ((wRate !== null && wRate >= 4.5) ? 'high_draw_rate' : (riskState === 'risk' ? 'sequence_crash' : 'steady_baseline'));
    } else if (slug === 'first-year-crash-survival') {
      port = numOrNull(snap.inBal, 10000, 50000000, 0);
      moDraw = numOrNull(Number(snap.inDraw || 0) / 12, 100, 250000, 0);
      if (port && snap.inDraw > 0) wRate = numOrNull((Number(snap.inDraw) / port) * 100, 0.5, 25.0, 1);
      bufMo = numOrNull(snap.inBuf, 0, 120, 0);
      horYrs = 10;
      weakKey = (bufMo !== null && bufMo < 24) ? 'thin_cash_buffer' : 'sequence_crash';
    } else if (slug === 'smh-xlv-drawdown-recovery-calculator') {
      smhPct = numOrNull(snap.inA, 0, 100, 0);
      xlvPct = numOrNull(snap.inB, 0, 100, 0);
      if (smhPct !== null && xlvPct !== null) {
        sgovPct = numOrNull(Math.max(0, 100 - smhPct - xlvPct), 0, 100, 0);
      }
      weakKey = (smhPct !== null && smhPct >= 55)
        ? 'tech_concentration'
        : ((sgovPct !== null && sgovPct < 15) ? 'thin_cash_buffer' : 'steady_baseline');
    } else if (slug === 'sgov-cash-sweep-drag-calculator' || slug === 'treasury-ladder-vs-sgov-yield') {
      port = numOrNull(snap.inA, 10000, 50000000, 0);
      weakKey = riskState === 'risk' ? 'sweep_cash_drag' : 'steady_baseline';
    } else if (slug === 'irmaa-2026-bracket-cliff' || slug === 'medicare-irmaa-property-sale-63' || slug === 'roth-conversion-ladder-bracket-estimator') {
      weakKey = riskState === 'risk' ? 'irmaa_tax_cliff' : 'steady_baseline';
    } else if (slug === 'roth-conversion-ladder-62') {
      port = numOrNull(snap.inA, 10000, 50000000, 0);
      horYrs = 11;
      weakKey = riskState === 'risk' ? 'irmaa_tax_cliff' : 'rmd_forced_sale';
    } else if (slug === 'rmd-sgov-buffer') {
      port = numOrNull(getNum('rmdBalance', 0), 10000, 50000000, 0);
      var rmdAnn = parseDollarAmount(snap.rmdAnnual);
      var spendMo = getNum('rmdMonthlySpend', 0);
      moDraw = numOrNull(spendMo > 0 ? spendMo : (rmdAnn / 12), 100, 250000, 0);
      if (port && rmdAnn > 0) wRate = numOrNull((rmdAnn / port) * 100, 0.5, 25.0, 1);
      bufMo = numOrNull(getNum('rmdHorizonMonths', 24), 0, 120, 0);
      weakKey = riskState === 'risk' ? 'rmd_forced_sale' : 'steady_baseline';
    } else if (slug === 'social-security-62-vs-67-breakeven') {
      horYrs = numOrNull(Math.max(1, Number(snap.inC || 85) - 62), 1, 60, 0);
      weakKey = 'ss_timing_gap';
    } else if (slug === 'social-security-62-vs-67-vs-70-breakeven') {
      moDraw = numOrNull(snap.inB, 100, 250000, 0);
      bufMo = 36;
      horYrs = 8;
      weakKey = 'ss_timing_gap';
    } else if (slug === 'retire-at-62-401k-withdrawal') {
      port = numOrNull(snap.inBal, 10000, 50000000, 0);
      moDraw = numOrNull(Number(snap.inSpend || 0) / 12, 100, 250000, 0);
      if (port && snap.inSpend > 0) wRate = numOrNull((Number(snap.inSpend) / port) * 100, 0.5, 25.0, 1);
      horYrs = numOrNull(Math.max(1, Number(snap.inSsAge || 67) - 62), 1, 60, 0);
      weakKey = riskState === 'risk' ? 'ss_timing_gap' : 'steady_baseline';
    } else if (slug === 'rule-of-55-401k-bridge') {
      port = numOrNull(snap.inBal, 10000, 50000000, 0);
      moDraw = numOrNull(Number(snap.inDraw || 0) / 12, 100, 250000, 0);
      if (port && snap.inDraw > 0) wRate = numOrNull((Number(snap.inDraw) / port) * 100, 0.5, 25.0, 1);
      horYrs = numOrNull(Math.max(1, Math.round(59.5 - Number(snap.inAge || 55))), 1, 60, 0);
      weakKey = riskState === 'risk' ? 'sequence_crash' : 'steady_baseline';
    } else if (slug === 'retire-at-58-aca-subsidy-bridge') {
      port = numOrNull(snap.inB, 10000, 50000000, 0);
      moDraw = numOrNull(Number(snap.inA || 0) / 12, 100, 250000, 0);
      horYrs = numOrNull(Math.max(1, 65 - Number(snap.inC || 58)), 1, 60, 0);
      weakKey = riskState === 'risk' ? 'healthcare_inflation' : 'steady_baseline';
    } else if (slug === 'retirement-healthcare-inflation-after-60') {
      moDraw = numOrNull((Number(snap.inA || 0) + Number(snap.inB || 0)) / 12, 100, 250000, 0);
      horYrs = 15;
      weakKey = 'healthcare_inflation';
    } else if (slug === 'pension-lump-sum-vs-annuity-calculator') {
      port = numOrNull(snap.inA, 10000, 50000000, 0);
      moDraw = numOrNull(snap.inB, 100, 250000, 0);
      if (port && moDraw) wRate = numOrNull(((moDraw * 12) / port) * 100, 0.5, 25.0, 1);
      horYrs = 24;
      weakKey = riskState === 'risk' ? 'high_draw_rate' : 'steady_baseline';
    } else if (slug === 'dividend-trap-vs-total-return-buffer') {
      port = numOrNull(snap.inA, 10000, 50000000, 0);
      wRate = 4.0;
      if (port) moDraw = numOrNull((port * 0.04) / 12, 100, 250000, 0);
      horYrs = 10;
      weakKey = riskState === 'risk' ? 'high_draw_rate' : 'steady_baseline';
    } else if (slug === 'couple-retirement-longevity-gap-planner') {
      moDraw = numOrNull(snap.inC, 100, 250000, 0);
      bufMo = 36;
      weakKey = riskState === 'risk' ? 'ss_timing_gap' : 'steady_baseline';
    }

    return {
      source: 'tools_calculator',
      tool_slug: slug,
      portfolio_usd: port,
      monthly_withdrawal_usd: moDraw,
      withdrawal_rate_pct: wRate,
      horizon_years: horYrs,
      cash_buffer_months: bufMo,
      smh_pct: smhPct,
      xlv_pct: xlvPct,
      sgov_pct: sgovPct,
      objective: '',
      comfort: '',
      tech_mix: '',
      risk_state: riskState,
      weak_point_key: weakKey,
      fg_score: typeof fg.score === 'number' ? numOrNull(fg.score, 0, 100, 1) : null,
      fg_label: String(fg.label_en || ''),
      fg_as_of: String(fg.as_of_date || '')
    };
  }

  global.__dcTomToolsBridge = {
    getToolSlug: getToolSlug,
    buildBridgeCopy: buildBridgeCopy,
    buildCrmSummary: buildCrmSummary,
    isToolsPath: isToolsPath
  };
})(typeof window !== 'undefined' ? window : this);
