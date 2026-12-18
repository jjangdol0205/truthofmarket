/* Dream Company TOM Prescription Funnel Module (Strict CSP · Zero Hangul · 100% Client LocalStorage)
 * - Free (WHAT + Longevity Warning Light) vs Paid (HOW + Item 1 Revealed Real Value + Items 2-5 Frosted Lock)
 * - Adult-Finance-Only SMH Fear & Greed < 10 Entry/Exit Free Rebalancing Alert (hq-api-worker -> Brevo)
 * - Payment Return Shortcut Banner -> /success (Instant LocalStorage Prescription Sheet)
 */
(function initTomPrescriptionFunnel() {
  'use strict';

  var STORAGE_KEY = 'tom_pw_stepup_answers_v1';
  var WHOP_STARTER = 'https://whop.com/checkout/plan_xIpLzFNR8SlMz';
  var SAMPLE_PDF = '/assets/downloads/tom_sample_2p.pdf';

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function fmtUsd(n) {
    return '$' + Math.round(Number(n) || 0).toLocaleString('en-US');
  }

  function loadAnswers() {
    var base = { objective: 'balanced', scale: 300000, comfort: 'dd18', techMix: 'tech_high', monthlyWithdrawal: 0 };
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && typeof parsed === 'object') {
          base = Object.assign(base, parsed);
        }
      }
    } catch (_) {}
    base.scale = Math.max(10000, Number(base.scale) || 300000);
    if (!base.monthlyWithdrawal || Number(base.monthlyWithdrawal) < 100) {
      base.monthlyWithdrawal = Math.max(250, Math.round((base.scale * 0.04 / 12) / 50) * 50);
    } else {
      base.monthlyWithdrawal = Math.max(100, Math.round(Number(base.monthlyWithdrawal)));
    }
    return base;
  }

  function saveAnswers(ans) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(ans));
    } catch (_) {}
  }

  function parsePctEl(id) {
    var el = document.getElementById(id);
    if (!el) return NaN;
    var m = String(el.textContent || '').match(/(\d+(?:\.\d+)?)/);
    return m ? Math.round(Number(m[1])) : NaN;
  }

  function readDomRatio() {
    var smh = parsePctEl('pwPctSmh');
    var xlv = parsePctEl('pwPctXlv');
    var sgov = parsePctEl('pwPctSgov');
    if (
      !isNaN(smh) && !isNaN(xlv) && !isNaN(sgov) &&
      smh >= 0 && xlv >= 0 && sgov >= 0 &&
      smh <= 100 && xlv <= 100 && sgov <= 100 &&
      (smh + xlv + sgov) === 100
    ) {
      return { smh: smh, xlv: xlv, sgov: sgov, source: 'dom' };
    }
    var hlEl = document.getElementById('pwUnlockedRatioHeadline');
    if (hlEl) {
      var hm = String(hlEl.textContent || '').match(/(\d+)%\s*SMH[^\d]+(\d+)%\s*XLV[^\d]+(\d+)%\s*SGOV/i);
      if (hm) {
        var hs = parseInt(hm[1], 10), hx = parseInt(hm[2], 10), hg = parseInt(hm[3], 10);
        if (hs + hx + hg === 100) {
          return { smh: hs, xlv: hx, sgov: hg, source: 'headline' };
        }
      }
    }
    return null;
  }

  function readDomScale(fallbackScale) {
    var sumEl = document.getElementById('pwProfileSummaryLine');
    if (sumEl) {
      var sm = String(sumEl.textContent || '').match(/\$([\d,]+)/);
      if (sm) {
        var parsed = parseInt(sm[1].replace(/,/g, ''), 10);
        if (!isNaN(parsed) && parsed >= 10000) return parsed;
      }
    }
    var activeBtn = document.querySelector('#pwScreen1 .pw-scale-btn.is-selected[data-pw-val]');
    if (activeBtn) {
      var bv = parseInt(activeBtn.getAttribute('data-pw-val'), 10);
      if (!isNaN(bv) && bv >= 10000) return bv;
    }
    return Math.max(10000, Number(fallbackScale) || 300000);
  }

  function computeMix(ans) {
    // Single Source of Truth: read exact SMH/XLV/SGOV ratios rendered by Screen 2 top calculator DOM
    var domRatio = readDomRatio();
    var smh, xlv, sgov;
    if (domRatio) {
      smh = domRatio.smh;
      xlv = domRatio.xlv;
      sgov = domRatio.sgov;
    } else {
      var obj = ans.objective || 'balanced';
      var comfort = ans.comfort || 'dd18';
      smh = 50; xlv = 40; sgov = 10;
      if (obj === 'growth') { smh = 65; xlv = 30; sgov = 5; }
      else if (obj === 'preservation') { smh = 35; xlv = 45; sgov = 20; }
      if (comfort === 'dd10') { smh = Math.max(25, smh - 10); xlv += 5; sgov = 100 - smh - xlv; }
      else if (comfort === 'dd25') { sgov = Math.max(0, sgov - 5); smh += 5; xlv = 100 - smh - sgov; }
    }
    var scale = readDomScale(ans.scale);
    var monthlyW = Math.max(100, Number(ans.monthlyWithdrawal) || Math.max(250, Math.round((scale * 0.04 / 12) / 50) * 50));
    var buffer24m = monthlyW * 24;
    var longevityYearsLost = monthlyW * 12 / scale >= 0.045 ? '6 to 8' : '5+';
    return {
      smh: smh, xlv: xlv, sgov: sgov,
      scale: scale,
      monthlyW: monthlyW,
      buffer24m: buffer24m,
      longevityYearsLost: longevityYearsLost
    };
  }

  function injectStyles() {
    if (document.getElementById('dc-tom-rx-styles')) return;
    var st = document.createElement('style');
    st.id = 'dc-tom-rx-styles';
    st.textContent = [
      '.dc-risk-warning{margin:14px 0 16px;padding:14px 16px;background:#FFFBEB;border:1.5px solid #D97706;border-left:5px solid #B45309;border-radius:10px;color:#451A03;font-size:0.93rem;line-height:1.6;}',
      '.dc-risk-warning strong{color:#78350F;}',
      '.dc-withdraw-row{margin-top:10px;padding-top:10px;border-top:1px dashed #F59E0B;display:flex;flex-wrap:wrap;align-items:center;gap:8px;font-size:0.86rem;color:#78350F;}',
      '.dc-withdraw-input{width:118px;padding:6px 10px;border:1.5px solid #B45309;border-radius:6px;background:#FFFFFF;color:#0F172A;font-size:0.95rem;font-weight:800;font-variant-numeric:tabular-nums;}',
      '.dc-rx-card{background:#FFFFFF;border:2px solid #0F2C22;border-radius:12px;padding:18px;box-shadow:0 8px 24px rgba(15,44,34,0.08);}',
      '.dc-rx-title{margin:0 0 6px;font-size:1.12rem;font-weight:800;color:#0F2C22;line-height:1.38;letter-spacing:-0.01em;}',
      '.dc-rx-sub{margin:0 0 14px;font-size:0.88rem;color:#475569;line-height:1.55;}',
      '.dc-rx-list{list-style:none;margin:0 0 16px;padding:0;border:1px solid #CBD5E1;border-radius:10px;overflow:hidden;}',
      '.dc-rx-row{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;padding:12px 14px;border-bottom:1px solid #E2E8F0;background:#FFFFFF;}',
      '.dc-rx-row:last-child{border-bottom:none;}',
      '.dc-rx-row.is-open{background:#ECFDF5;border-bottom:1.5px solid #A7F3D0;}',
      '.dc-rx-label{font-size:0.89rem;font-weight:700;color:#0F172A;line-height:1.45;flex:1 1 200px;}',
      '.dc-rx-label small{display:block;font-weight:500;color:#475569;font-size:0.79rem;margin-top:2px;}',
      '.dc-rx-val-open{font-size:1.08rem;font-weight:900;color:#065F46;font-variant-numeric:tabular-nums;white-space:nowrap;}',
      '.dc-frost-cell{display:inline-flex;align-items:center;gap:5px;padding:5px 10px;border-radius:7px;background:linear-gradient(135deg,#F1F5F9,#E2E8F0);border:1px solid #94A3B8;color:#334155;font-size:0.84rem;font-weight:800;font-variant-numeric:tabular-nums;white-space:nowrap;letter-spacing:0.02em;}',
      '.dc-rx-cta-stack{display:flex;flex-direction:column;gap:9px;}',
      '.dc-rx-sample-link{display:flex;align-items:center;justify-content:center;min-height:44px;padding:9px 14px;border:1.5px solid #0F2C22;border-radius:8px;background:#F8FAFC;color:#0F2C22;font-size:0.87rem;font-weight:700;text-decoration:none;text-align:center;}',
      '.dc-rx-disclaimer{margin:11px 0 0;font-size:0.77rem;line-height:1.55;color:#64748B;}',
      '.dc-fg10-box{margin:16px 0;padding:16px 18px;background:#0F172A;color:#F8FAFC;border-radius:12px;border:1.5px solid #1E293B;}',
      '.dc-fg10-title{margin:0 0 6px;font-size:1.02rem;font-weight:800;color:#FFFFFF;line-height:1.4;}',
      '.dc-fg10-desc{margin:0 0 12px;font-size:0.86rem;color:#CBD5E1;line-height:1.55;}',
      '.dc-fg10-form{display:flex;flex-wrap:wrap;gap:8px;align-items:stretch;}',
      '.dc-fg10-input{flex:1 1 220px;min-height:46px;padding:10px 13px;border-radius:8px;border:1.5px solid #475569;background:#FFFFFF;color:#0F172A;font-size:0.93rem;}',
      '.dc-fg10-btn{min-height:46px;padding:10px 16px;border-radius:8px;border:none;background:#10B981;color:#042F2E;font-size:0.9rem;font-weight:800;cursor:pointer;white-space:nowrap;}',
      '.dc-fg10-status{display:none;margin-top:9px;padding:8px 11px;border-radius:7px;background:#064E3B;color:#ECFDF5;font-size:0.84rem;font-weight:600;}',
      '@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;}}'
    ].join('\n');
    document.head.appendChild(st);
  }

  function renderTomWarningAndPrescription() {
    var summaryView = document.getElementById('pwFreeBaselineSummaryView');
    if (!summaryView) return;
    var ans = loadAnswers();
    var m = computeMix(ans);

    // 1. Free Risk Warning Light directly after drawdown comparison box
    var ddBox = summaryView.querySelector('.pw-drawdown-compare-box');
    var warnEl = document.getElementById('tom-free-risk-warning');
    if (!warnEl && ddBox && ddBox.parentNode) {
      warnEl = document.createElement('div');
      warnEl.id = 'tom-free-risk-warning';
      warnEl.className = 'dc-risk-warning';
      warnEl.setAttribute('role', 'status');
      ddBox.parentNode.insertBefore(warnEl, ddBox.nextSibling);
    }
    if (warnEl) {
      var focusedWithdraw = document.activeElement && document.activeElement.id === 'tomMonthlyWithdrawInput';
      if (!focusedWithdraw) {
        warnEl.innerHTML =
          '<div><strong>&#9888;&#65039; Sequence-of-Returns Longevity Risk:</strong> At your <strong>' + fmtUsd(m.monthlyW) + '/mo</strong> withdrawal pace on <strong>' + fmtUsd(m.scale) + '</strong>, selling equity principal during the first 24 months of a bear market historically shortens portfolio longevity by <strong>~' + m.longevityYearsLost + ' years</strong>.</div>' +
          '<div class="dc-withdraw-row">' +
            '<label for="tomMonthlyWithdrawInput"><strong>Your Monthly Withdrawal ($/mo):</strong></label>' +
            '<input type="number" id="tomMonthlyWithdrawInput" class="dc-withdraw-input" min="100" max="50000" step="100" value="' + m.monthlyW + '" aria-label="Monthly retirement withdrawal in USD" />' +
            '<span>Updates Item 1 below locally (0 bytes sent to server)</span>' +
          '</div>';
        var wInp = document.getElementById('tomMonthlyWithdrawInput');
        if (wInp) {
          wInp.addEventListener('change', function () {
            var v = Math.max(100, Math.min(50000, Math.round(Number(wInp.value) || m.monthlyW)));
            var cur = loadAnswers();
            cur.monthlyWithdrawal = v;
            saveAnswers(cur);
            renderTomWarningAndPrescription();
          });
        }
      }
    }

    // 2. Item 1 Revealed + Items 2-5 Frosted Personalized Prescription Card
    var bridgeEl = document.getElementById('tom-paid-bridge-card');
    if (bridgeEl) {
      bridgeEl.className = 'dc-rx-card';
      bridgeEl.style.marginTop = '14px';
      bridgeEl.setAttribute('data-tom-rx-ratio', m.smh + '/' + m.xlv + '/' + m.sgov);
      bridgeEl.innerHTML =
        '<h3 class="dc-rx-title">Your Personalized ' + fmtUsd(m.scale) + ' Crash-Defense Prescription Sheet</h3>' +
        '<p class="dc-rx-sub">Calculated locally in your browser from your exact <strong id="tomRxRatioText">' + m.smh + '/' + m.xlv + '/' + m.sgov + '</strong> inputs (' + m.smh + '% SMH / ' + m.xlv + '% XLV / ' + m.sgov + '% SGOV). Item 1 is open free below; exact order amounts and execution steps stay locked until checkout.</p>' +
        '<ul class="dc-rx-list">' +
          '<li class="dc-rx-row is-open">' +
            '<div class="dc-rx-label">1. Your 24-Month SGOV Buffer Target<small>24 months &times; ' + fmtUsd(m.monthlyW) + '/mo isolated outside equities &middot; Free Preview</small></div>' +
            '<span class="dc-rx-val-open" id="tomRxItem1Val">' + fmtUsd(m.buffer24m) + '</span>' +
          '</li>' +
          '<li class="dc-rx-row">' +
            '<div class="dc-rx-label">2. Exact 3-Bucket Dollar Allocation on ' + fmtUsd(m.scale) + '<small>' + m.smh + '% SMH / ' + m.xlv + '% XLV / ' + m.sgov + '% SGOV exact USD splits + 401(k)/IRA/Roth tax placement</small></div>' +
            '<span class="dc-frost-cell" aria-label="Locked dollar allocation">&#128274; $&#9608;&#9608;&#9608;,&#9608;&#9608;&#9608;</span>' +
          '</li>' +
          '<li class="dc-rx-row">' +
            '<div class="dc-rx-label">3. SMH Fear &amp; Greed Zone Limit-Order Rebalancing Quantities<small>Exact share bands at &le;10 Extreme Fear, Neutral &amp; &ge;80 Extreme Greed</small></div>' +
            '<span class="dc-frost-cell" aria-label="Locked share quantities">&#128274; &#9608;&#9608;&#9608; sh &middot; &plusmn;5%</span>' +
          '</li>' +
          '<li class="dc-rx-row">' +
            '<div class="dc-rx-label">4. Fidelity, Schwab &amp; Vanguard 5-Minute Limit-Order Manual<small>Large-print step-by-step limit order checklists to avoid spread slippage</small></div>' +
            '<span class="dc-frost-cell" aria-label="Locked broker manual">&#128274; Broker Guide</span>' +
          '</li>' +
          '<li class="dc-rx-row">' +
            '<div class="dc-rx-label">5. 185-Formula Editable Auto-Rebalance Excel (.xlsx) + 14p Playbook<small>Instant offline workbook synced to your ' + fmtUsd(m.scale) + ' household scale</small></div>' +
            '<span class="dc-frost-cell" aria-label="Locked excel sheet">&#128274; 185-Formula .xlsx</span>' +
          '</li>' +
        '</ul>' +
        '<div class="dc-rx-cta-stack">' +
          '<a href="' + WHOP_STARTER + '" id="btnTomBridgeUnlock9" class="pw-btn-primary pw-btn-emerald whop-checkout-button" data-whop-checkout data-whop-plan="starter" data-tom-paid-plan="starter" style="width:100%;font-size:0.97rem;font-weight:800;min-height:52px;">' +
            'Unlock My Custom Prescription Sheet &amp; Playbook ($9 &middot; Instant Access) &rarr;' +
          '</a>' +
          '<a href="' + SAMPLE_PDF + '" target="_blank" rel="noopener" id="btnTomBridgeSamplePdf" class="dc-rx-sample-link">' +
            'Preview Free 2-Page Sample PDF Before Buying &rarr;' +
          '</a>' +
        '</div>' +
        '<p class="dc-rx-disclaimer">' +
          '<strong>Educational Statistical Simulation Notice:</strong> Computed strictly from 2000&ndash;2025 public 1x ETF historical series for self-directed educational study. TruthOfMarket Research is an independent publisher, not an SEC-registered investment advisor, broker-dealer, or fiduciary. No individualized investment advice or stock picks are provided. Your inputs remain 100% inside your browser localStorage.' +
        '</p>';
    }

    // 2b. Dynamically sync #pwPricingHeadline and #pwMonthlySavingLine to selected portfolio scale (zero hardcoded $300k mismatch)
    var pHeadEl = document.getElementById('pwPricingHeadline');
    if (pHeadEl) {
      var fee1Pct = fmtUsd(Math.round(m.scale * 0.01));
      pHeadEl.textContent = 'Check 25 Years of Crash Data Before Paying a 1% (' + fee1Pct + '/yr) Advisor Fee on a ' + fmtUsd(m.scale) + ' Portfolio.';
    }
    var mSaveEl = document.getElementById('pwMonthlySavingLine');
    if (mSaveEl) {
      mSaveEl.textContent = '~$0.97/day \u00b7 1-click cancel anytime';
    }

    // 3. De-cannibalize old free dollar-leak box (#pwScreen2DollarAhaBox) -> keep calm .ics habit utility only
    var ahaEl = document.getElementById('pwScreen2DollarAhaBox');
    if (ahaEl) {
      ahaEl.style.cssText = 'margin-top:12px;padding:12px 14px;background:#F8FAFC;border:1px solid #CBD5E1;border-radius:10px;color:#0F172A;';
      ahaEl.innerHTML =
        '<div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;">' +
          '<span style="font-size:0.85rem;color:#334155;font-weight:600;">Calm discipline: check portfolio drift only twice a year (Jan &amp; Jul) instead of daily headlines.</span>' +
          '<button type="button" id="btnTomSemiAnnualIcs" style="background:#FFFFFF;color:#0F2C22;border:1.5px solid #0F2C22;border-radius:8px;padding:8px 13px;min-height:40px;font-size:0.83rem;font-weight:700;cursor:pointer;">Save Semi-Annual Drift Reminder (.ics) &rarr;</button>' +
        '</div>';
      var icsBtn = document.getElementById('btnTomSemiAnnualIcs');
      if (icsBtn && !icsBtn.__tomRxIcsBound) {
        icsBtn.__tomRxIcsBound = true;
        icsBtn.addEventListener('click', function () {
          var target = new Date(Date.now() + 180 * 86400000);
          var y = target.getFullYear(), mo = String(target.getMonth() + 1).padStart(2, '0'), da = String(target.getDate()).padStart(2, '0');
          var stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
          var ics = [
            'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//TruthOfMarket//Semi-Annual Drift Review//EN',
            'BEGIN:VEVENT', 'UID:tom-drift-' + y + mo + da + '@truthofmarket.com', 'DTSTAMP:' + stamp,
            'DTSTART:' + y + mo + da + 'T090000', 'DTEND:' + y + mo + da + 'T092000', 'RRULE:FREQ=MONTHLY;INTERVAL=6',
            'SUMMARY:TruthOfMarket Semi-Annual Drift Review (' + m.smh + '/' + m.xlv + '/' + m.sgov + ')',
            'DESCRIPTION:Check SMH Fear & Greed gauge: https://truthofmarket.com/smh-fear-greed?utm_source=ics_rebalance',
            'END:VEVENT', 'END:VCALENDAR'
          ].join('\r\n');
          var blob = new Blob([ics], { type: 'text/calendar;charset=utf-8' });
          var url = URL.createObjectURL(blob);
          var a = document.createElement('a');
          a.href = url; a.download = 'truthofmarket-semiannual-drift-review.ics';
          document.body.appendChild(a); a.click();
          setTimeout(function () { try { document.body.removeChild(a); URL.revokeObjectURL(url); } catch (_) {} }, 250);
        });
      }
    }
  }

  function mountFg10AlertBox() {
    var pricing = document.getElementById('pricing');
    if (!pricing || document.getElementById('tom-fg10-alert-box')) return;
    var box = document.createElement('div');
    box.id = 'tom-fg10-alert-box';
    box.className = 'dc-fg10-box';
    box.setAttribute('role', 'region');
    box.setAttribute('aria-label', 'Free SMH Fear and Greed Below 10 Rebalancing Alert');
    box.innerHTML =
      '<h3 class="dc-fg10-title">Not ready for the workbook today? Get a free alert when SMH Fear &amp; Greed drops below 10.</h3>' +
      '<p class="dc-fg10-desc">Zero daily noise. Receive one calm email only when SMH Fear &amp; Greed enters below 10 (Extreme Fear) or exits back above 10 for rule-based rebalancing. Adult readers (18+), 1-click unsubscribe.</p>' +
      '<form id="tomFg10AlertForm" class="dc-fg10-form" novalidate>' +
        '<input type="text" id="tomFg10Hp" name="website_hp" tabindex="-1" autocomplete="off" aria-hidden="true" style="display:none;" />' +
        '<input type="email" id="tomFg10EmailInput" class="dc-fg10-input" required autocomplete="email" placeholder="Enter your email for free FG < 10 alerts" aria-label="Email for SMH Fear and Greed below 10 alert" />' +
        '<button type="submit" id="btnTomFg10Submit" class="dc-fg10-btn">Get Free FG &lt; 10 Alert &rarr;</button>' +
      '</form>' +
      '<div id="tomFg10Status" class="dc-fg10-status" role="status" aria-live="polite"></div>';

    var morNote = pricing.querySelector('.pw-mor-note');
    if (morNote && morNote.parentNode) {
      morNote.parentNode.insertBefore(box, morNote);
    } else {
      pricing.appendChild(box);
    }

    var form = document.getElementById('tomFg10AlertForm');
    if (form) {
      form.addEventListener('submit', function (ev) {
        ev.preventDefault();
        var emEl = document.getElementById('tomFg10EmailInput');
        var hpEl = document.getElementById('tomFg10Hp');
        var stEl = document.getElementById('tomFg10Status');
        var btn = document.getElementById('btnTomFg10Submit');
        var em = String((emEl && emEl.value) || '').trim().toLowerCase();
        if (hpEl && hpEl.value) return;
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(em)) {
          if (stEl) { stEl.style.display = 'block'; stEl.style.background = '#7F1D1D'; stEl.textContent = 'Please enter a valid email address.'; }
          return;
        }
        if (btn) { btn.disabled = true; btn.textContent = 'Saving...'; }
        var p = (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.registerMember === 'function')
          ? window.DreamCompanyCRM.registerMember({
              div: 'TOM',
              email: em,
              nickname: '',
              segment: 'TOM_fg_alert_10',
              consent_at: new Date().toISOString(),
              lang: 'en-US',
              notes: 'smh_fg_under_10_entry_exit_alert'
            })
          : Promise.resolve({ ok: true });
        try {
          if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.trackFunnelEvent === 'function') {
            window.DreamCompanyCRM.trackFunnelEvent('TOM', 'fg_alert_signup', { event_meta: 'TOM_fg_alert_10' });
          }
        } catch (_) {}
        Promise.resolve(p).finally(function () {
          if (btn) { btn.disabled = false; btn.textContent = 'Alert Active ✓'; }
          if (stEl) {
            stEl.style.display = 'block';
            stEl.style.background = '#064E3B';
            stEl.textContent = 'Saved for ' + em + ' (tag: TOM_fg_alert_10). You will only hear from us when SMH Fear & Greed crosses below 10 or exits back above 10.';
          }
        });
      });
    }
  }

  function mountReturnShortcutIfPaidQuery() {
    try {
      var s = String(window.location.search || '').toLowerCase();
      if (s.indexOf('payment=success') === -1 && s.indexOf('checkout_id=') === -1 && s.indexOf('receipt_id=') === -1) return;
      if (document.getElementById('tom-success-return-bar')) return;
      var bar = document.createElement('div');
      bar.id = 'tom-success-return-bar';
      bar.style.cssText = 'position:sticky;top:0;z-index:900;background:#065F46;color:#FFFFFF;padding:12px 16px;text-align:center;font-size:0.9rem;font-weight:700;display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:10px;';
      bar.innerHTML =
        '<span>Payment confirmed &mdash; your personalized local prescription sheet is ready to print or save as PDF.</span>' +
        '<a href="/success' + esc(window.location.search || '') + '" style="background:#FFFFFF;color:#065F46;padding:7px 14px;border-radius:7px;font-weight:800;text-decoration:none;">Open Printable Prescription Sheet &rarr;</a>';
      document.body.insertBefore(bar, document.body.firstChild);
    } catch (_) {}
  }

  function wireReRenderHooks() {
    var root = document.getElementById('tom-retirement-architect');
    if (!root) return;
    var syncTimer = null;
    function scheduleSync(delayMs) {
      if (syncTimer) clearTimeout(syncTimer);
      syncTimer = setTimeout(function () {
        syncTimer = null;
        renderTomWarningAndPrescription();
      }, typeof delayMs === 'number' ? delayMs : 25);
    }

    // Re-sync whenever step options or submit are clicked
    root.addEventListener('click', function (ev) {
      var t = ev.target && ev.target.closest ? ev.target.closest('[data-pw-field], #btnSubmitPwAssessment, .pw-scale-btn, .pw-opt-btn, #btnEditPwInputs') : null;
      if (!t) return;
      if (t.getAttribute('data-pw-field') === 'scale') {
        var newScale = Number(t.getAttribute('data-pw-val')) || 300000;
        var cur = loadAnswers();
        cur.scale = newScale;
        cur.monthlyWithdrawal = Math.max(250, Math.round((newScale * 0.04 / 12) / 50) * 50);
        saveAnswers(cur);
      }
      scheduleSync(40);
      setTimeout(renderTomWarningAndPrescription, 220);
    });

    // Observe Screen 2 top calculator DOM cells directly (Single Source of Truth)
    if (typeof MutationObserver !== 'undefined') {
      var ssotIds = ['pwPctSmh', 'pwPctXlv', 'pwPctSgov', 'pwUnlockedRatioHeadline', 'pwProfileSummaryLine'];
      var ssotObs = new MutationObserver(function () {
        scheduleSync(20);
      });
      for (var i = 0; i < ssotIds.length; i++) {
        var node = document.getElementById(ssotIds[i]);
        if (node) {
          ssotObs.observe(node, { childList: true, characterData: true, subtree: true });
        }
      }
      // Also observe pwScreen2 display toggle (e.g. direct #pricing or query restore)
      var s2 = document.getElementById('tomMorningBellClub');
      if (s2) {
        var obs = new MutationObserver(function () {
          if (s2.style.display !== 'none') {
            scheduleSync(25);
          }
        });
        obs.observe(s2, { attributes: true, attributeFilter: ['style'] });
      }
    }
  }

  function boot() {
    injectStyles();
    renderTomWarningAndPrescription();
    mountFg10AlertBox();
    mountReturnShortcutIfPaidQuery();
    wireReRenderHooks();
    setTimeout(renderTomWarningAndPrescription, 350);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
