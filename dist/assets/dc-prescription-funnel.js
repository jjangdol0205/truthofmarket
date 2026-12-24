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
          '<div><strong>So you do not open your brokerage app in a panic during a -20% drop:</strong> at your <strong>' + fmtUsd(m.monthlyW) + '/mo</strong> withdrawal pace on <strong>' + fmtUsd(m.scale) + '</strong>, holding 24 months of bills in SGOV avoids forced equity sales that shorten portfolio longevity by <strong>~' + m.longevityYearsLost + ' years</strong>.</div>' +
          '<div class="dc-withdraw-row">' +
            '<label for="tomMonthlyWithdrawInput"><strong>Your Monthly Withdrawal ($/mo):</strong></label>' +
            '<input type="number" id="tomMonthlyWithdrawInput" class="dc-withdraw-input" min="100" max="50000" step="100" value="' + m.monthlyW + '" aria-label="Monthly retirement withdrawal in USD" />' +
            '<span>Updates your 24-month buffer locally (0 bytes sent to server)</span>' +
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

    // 2. Item 1 Revealed + Items 2-5 Frosted Personalized Prescription Card (or Unlocked Banner when authorized)
    var bridgeEl = document.getElementById('tom-paid-bridge-card');
    if (bridgeEl) {
      var vaultUnlocked = isPaidVaultUnlocked();
      bridgeEl.className = 'dc-rx-card';
      bridgeEl.style.marginTop = '14px';
      bridgeEl.setAttribute('data-tom-rx-ratio', m.smh + '/' + m.xlv + '/' + m.sgov);
      if (vaultUnlocked) {
        bridgeEl.style.borderColor = '#065F46';
        bridgeEl.style.background = '#ECFDF5';
        bridgeEl.innerHTML =
          '<div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;">' +
            '<div style="flex:1 1 280px;">' +
              '<div style="font-size:0.76rem;font-weight:800;letter-spacing:0.06em;color:#065F46;text-transform:uppercase;margin-bottom:4px;">UNLOCKED &middot; VERIFIED RESEARCH PASS</div>' +
              '<h3 class="dc-rx-title" style="margin:0 0 4px;color:#0F2C22;">Your Personalized ' + fmtUsd(m.scale) + ' Research Vault Is Active</h3>' +
              '<p class="dc-rx-sub" style="margin:0;color:#064E3B;">14-Page Playbook PDF, 185-Formula Excel (.xlsx), Offline HTML Simulator, and your custom ' + m.smh + '/' + m.xlv + '/' + m.sgov + ' dollar worksheet are unlocked below.</p>' +
            '</div>' +
            '<a href="#tomPaidScreen4Vault" id="btnTomBridgeOpenVault" class="pw-btn-primary pw-btn-emerald" style="min-height:48px;padding:11px 20px;font-size:0.94rem;font-weight:800;text-decoration:none;white-space:nowrap;">' +
              'Unlocked &middot; Open Vault &darr;' +
            '</a>' +
          '</div>';
        var openVaultLink = document.getElementById('btnTomBridgeOpenVault');
        if (openVaultLink) {
          openVaultLink.addEventListener('click', function (ev) {
            var v4 = document.getElementById('tomPaidScreen4Vault');
            if (v4) {
              ev.preventDefault();
              v4.style.display = 'block';
              if (typeof v4.scrollIntoView === 'function') {
                v4.scrollIntoView({ behavior: 'smooth', block: 'start' });
              }
            }
          });
        }
      } else {
        bridgeEl.style.borderColor = '';
        bridgeEl.style.background = '';
        bridgeEl.innerHTML =
          '<h3 class="dc-rx-title">Your Personalized ' + fmtUsd(m.scale) + ' Cash Cushion &amp; Playbook</h3>' +
          '<p class="dc-rx-sub">Calculated locally from your exact <strong id="tomRxRatioText">' + m.smh + '/' + m.xlv + '/' + m.sgov + '</strong> inputs (' + m.smh + '% SMH / ' + m.xlv + '% XLV / ' + m.sgov + '% SGOV). Get exact share bands, limit-order steps, and the 185-formula Excel workbook for $9 one-time.</p>' +
          '<ul class="dc-rx-list">' +
            '<li class="dc-rx-row is-open">' +
              '<div class="dc-rx-label">1. Your 24-Month SGOV Buffer Target<small>24 months &times; ' + fmtUsd(m.monthlyW) + '/mo isolated outside equities &middot; Free Preview</small></div>' +
              '<span class="dc-rx-val-open" id="tomRxItem1Val">' + fmtUsd(m.buffer24m) + '</span>' +
            '</li>' +
            '<li class="dc-rx-row">' +
              '<div class="dc-rx-label">2. Exact 3-Bucket Dollar Allocation on ' + fmtUsd(m.scale) + '<small>' + m.smh + '% SMH / ' + m.xlv + '% XLV / ' + m.sgov + '% SGOV USD splits + 401(k)/IRA/Roth tax placement</small></div>' +
              '<span class="dc-frost-cell" aria-label="Locked dollar allocation">[LOCKED] $&#9608;&#9608;&#9608;,&#9608;&#9608;&#9608;</span>' +
            '</li>' +
            '<li class="dc-rx-row">' +
              '<div class="dc-rx-label">3. SMH Fear &amp; Greed Rebalancing Share Quantities<small>Exact share bands at &le;10 Extreme Fear, Neutral &amp; &ge;80 Extreme Greed</small></div>' +
              '<span class="dc-frost-cell" aria-label="Locked share quantities">[LOCKED] &#9608;&#9608;&#9608; sh &middot; &plusmn;5%</span>' +
            '</li>' +
            '<li class="dc-rx-row">' +
              '<div class="dc-rx-label">4. Fidelity, Schwab &amp; Vanguard 5-Min Limit-Order Manual + 185-Formula .xlsx<small>Large-print execution checklist + 14-page 2000&ndash;2025 playbook PDF</small></div>' +
              '<span class="dc-frost-cell" aria-label="Locked workbook">[LOCKED] PDF + .xlsx</span>' +
            '</li>' +
          '</ul>' +
          '<div class="dc-rx-cta-stack">' +
            '<a href="' + WHOP_STARTER + '" id="btnTomBridgeUnlock9" class="pw-btn-primary pw-btn-emerald whop-checkout-button" data-whop-checkout data-whop-plan="starter" data-tom-paid-plan="starter" style="width:100%;font-size:0.97rem;font-weight:800;min-height:52px;text-decoration:none;display:inline-flex;align-items:center;justify-content:center;box-sizing:border-box;">' +
              'Get 14p Playbook + Editable Excel ($9 One-Time) &rarr;' +
            '</a>' +
            '<p style="margin:2px 0 0;font-size:0.77rem;color:#475569;text-align:center;">Secure Whop Checkout (Card &middot; Apple Pay &middot; Google Pay) &middot; 7-day refund &middot; 1-click cancel</p>' +
          '</div>' +
          '<p class="dc-rx-disclaimer">' +
            'Computed from 2000&ndash;2025 public 1x ETF historical series for educational study only. Independent publisher, not an SEC-registered investment advisor. Scroll below to inspect real file previews and all 3 research tiers.' +
          '</p>';
        var unlockBtn = document.getElementById('btnTomBridgeUnlock9');
        if (unlockBtn && !unlockBtn.__tomCkTracked) {
          unlockBtn.__tomCkTracked = true;
          unlockBtn.addEventListener('click', function () {
            try {
              if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.trackFunnelEvent === 'function') {
                window.DreamCompanyCRM.trackFunnelEvent('TOM', 'checkout_click', { event_meta: 'step2_low' });
              }
            } catch (_) {}
          });
        }
      }
    }

    // 2c. Keep Email Instant-Unlock preview synchronized if user already unlocked email
    renderEmailInstantUnlockIfReady(m);

    // 2b. Dynamically sync #pwPricingHeadline and #pwMonthlySavingLine to selected portfolio scale (zero hardcoded $300k mismatch)
    var pHeadEl = document.getElementById('pwPricingHeadline');
    if (pHeadEl) {
      var fee1Pct = fmtUsd(Math.round(m.scale * 0.01));
      pHeadEl.textContent = 'Check 25 Years of Crash Data Before Paying a 1% (' + fee1Pct + '/yr) Advisor Fee on a ' + fmtUsd(m.scale) + ' Portfolio.';
    }
    var mSaveEl = document.getElementById('pwMonthlySavingLine');
    if (mSaveEl) {
      mSaveEl.textContent = 'No daily noise \u00b7 1-click cancel';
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

  function renderEmailInstantUnlockIfReady(m) {
    var box = document.getElementById('tom-email-instant-unlock');
    if (!box) return;
    var savedEmail = '';
    try { savedEmail = String(localStorage.getItem('tom_free_member_email') || '').trim(); } catch (_) {}
    if (!savedEmail) return;
    var smhUsd = Math.round(m.scale * m.smh / 100);
    var xlvUsd = Math.round(m.scale * m.xlv / 100);
    var sgovUsd = Math.max(0, m.scale - smhUsd - xlvUsd);
    box.style.display = 'block';
    box.innerHTML =
      '<div style="padding:12px 14px;background:#FFFFFF;border:1.5px solid #065F46;border-radius:10px;">' +
        '<div style="font-size:0.82rem;font-weight:800;color:#065F46;margin-bottom:8px;">[UNLOCKED] ' + esc(savedEmail) + ' &mdash; Your ' + fmtUsd(m.scale) + ' Study Split (' + m.smh + '/' + m.xlv + '/' + m.sgov + ')</div>' +
        '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;text-align:center;margin-bottom:10px;">' +
          '<div style="padding:8px 4px;background:#F8FAFC;border:1px solid #CBD5E1;border-radius:7px;"><div style="font-size:0.72rem;color:#475569;">SMH (' + m.smh + '%)</div><strong style="font-size:0.9rem;color:#0F172A;font-variant-numeric:tabular-nums;white-space:nowrap;">' + fmtUsd(smhUsd) + '</strong></div>' +
          '<div style="padding:8px 4px;background:#F8FAFC;border:1px solid #CBD5E1;border-radius:7px;"><div style="font-size:0.72rem;color:#475569;">XLV (' + m.xlv + '%)</div><strong style="font-size:0.9rem;color:#065F46;font-variant-numeric:tabular-nums;white-space:nowrap;">' + fmtUsd(xlvUsd) + '</strong></div>' +
          '<div style="padding:8px 4px;background:#ECFDF5;border:1px solid #065F46;border-radius:7px;"><div style="font-size:0.72rem;color:#065F46;font-weight:700;">SGOV (' + m.sgov + '%)</div><strong style="font-size:0.9rem;color:#065F46;font-variant-numeric:tabular-nums;white-space:nowrap;">' + fmtUsd(sgovUsd) + '</strong></div>' +
        '</div>' +
        '<div style="font-size:0.8rem;color:#334155;margin-bottom:10px;">24-Month SGOV Cash Cushion Target (' + fmtUsd(m.monthlyW) + '/mo): <strong>' + fmtUsd(m.buffer24m) + '</strong></div>' +
        '<a href="' + SAMPLE_PDF + '" target="_blank" rel="noopener" id="btnTomUnlockedSamplePdf" class="dc-rx-sample-link" style="background:#FFFFFF;">Open Your Free 2-Page Crisis Summary PDF &rarr;</a>' +
      '</div>';
  }

  function wireScreen0QuickChips() {
    var wrap = document.getElementById('tom-screen0-quick-chips');
    if (!wrap || wrap.__tomQuickChipsBound) return;
    wrap.__tomQuickChipsBound = true;
    wrap.addEventListener('click', function (ev) {
      var chip = ev.target && ev.target.closest ? ev.target.closest('button[data-tom-quick-chip]') : null;
      if (!chip) return;
      var objVal = chip.getAttribute('data-tom-quick-chip') || 'balanced';
      try {
        if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.trackFunnelEvent === 'function' && sessionStorage.getItem('dc_quiz_start_TOM') !== '1') {
          sessionStorage.setItem('dc_quiz_start_TOM', '1');
          window.DreamCompanyCRM.trackFunnelEvent('TOM', 'quiz_start', { event_meta: chip.id || ('chip_' + objVal) });
        }
      } catch (_) {}
      var startBtn = document.getElementById('btnStartPwStepUp');
      if (startBtn) startBtn.click();
      setTimeout(function () {
        var opt = document.querySelector('#pwScreen1 [data-pw-field="objective"][data-pw-val="' + objVal + '"]');
        if (opt) opt.click();
      }, 60);
    });
  }

  function wireEmailInstantUnlockHook() {
    var gateForm = document.getElementById('pwFreeGateForm');
    if (!gateForm || gateForm.__tomUnlockBound) return;
    gateForm.__tomUnlockBound = true;
    gateForm.addEventListener('submit', function () {
      setTimeout(function () {
        renderEmailInstantUnlockIfReady(computeMix(loadAnswers()));
      }, 120);
    });
  }

  function mountFg10AlertBox() {
    // Removed 3rd redundant email form on Screen 2/3 (2026-12-18 CRO Overhaul: single email-first box)
    return;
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

  function isPaidVaultUnlocked() {
    try {
      if (localStorage.getItem('rsa_pro_unlocked') === 'true') return true;
      if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.getPaidVault === 'function') {
        var v = window.DreamCompanyCRM.getPaidVault('TOM');
        if (v && v.email && (v.access_code || v.order_ref || v.verified_at)) return true;
      }
      var s4 = document.getElementById('tomPaidScreen4Vault');
      if (s4 && window.getComputedStyle && window.getComputedStyle(s4).display !== 'none') return true;
    } catch (_) {}
    return false;
  }

  function wireVaultProtectedDownloads() {
    var btns = document.querySelectorAll('[data-tom-protected-doc]');
    if (!btns || !btns.length) return;
    var statusEl = document.getElementById('tomVaultDownloadStatus');
    var restoreModal = document.getElementById('pwRestoreModal');
    var labels = {
      tom_rebalance_xlsx: 'TruthOfMarket_Retirement_Rebalancing_Workbook_2026.xlsx',
      tom_offline_simulator_html: 'TruthOfMarket_Retirement_Withdrawal_Offline_Simulator.html'
    };
    for (var i = 0; i < btns.length; i++) {
      (function (btn) {
        if (btn.__tomProtectedBound) return;
        btn.__tomProtectedBound = true;
        btn.addEventListener('click', function () {
          var docKey = btn.getAttribute('data-tom-protected-doc') || '';
          if (!docKey) return;
          if (statusEl) {
            statusEl.style.color = '#0F2C22';
            statusEl.textContent = 'Preparing verified signed download: ' + (labels[docKey] || docKey) + '...';
          }
          if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.openProtectedPdfDownload === 'function') {
            window.DreamCompanyCRM.openProtectedPdfDownload('TOM', docKey, function () {
              if (statusEl) {
                statusEl.style.color = '#991B1B';
                statusEl.textContent = 'Please re-verify your checkout email and access code / 6-digit OTP to refresh signed links.';
              }
              if (restoreModal) restoreModal.classList.add('is-open');
            }).then(function (res) {
              if (res && res.ok && statusEl) {
                statusEl.style.color = '#065F46';
                statusEl.textContent = 'Download started: ' + (labels[docKey] || docKey);
              }
            });
          } else if (restoreModal) {
            restoreModal.classList.add('is-open');
          }
        });
      })(btns[i]);
    }
  }

  var userTypedCustomScale = false;

  function syncVaultScaleInput(scaleVal, forceSync) {
    var inp = document.getElementById('tomCustomDollarInput');
    if (!inp) return;
    var cleanScale = Math.max(10000, Math.min(10000000, Math.round(Number(scaleVal) || 300000)));
    if (!forceSync && userTypedCustomScale) return;
    if (!forceSync && document.activeElement === inp) return;
    if (String(inp.value || '').trim() !== String(cleanScale)) {
      inp.value = String(cleanScale);
      try {
        inp.dispatchEvent(new Event('input', { bubbles: true }));
      } catch (_) {}
    }
  }

  function wireVaultScaleManualGuard() {
    var inp = document.getElementById('tomCustomDollarInput');
    if (!inp || inp.__tomManualGuardBound) return;
    inp.__tomManualGuardBound = true;
    inp.addEventListener('input', function (ev) {
      if (ev && ev.isTrusted) {
        userTypedCustomScale = true;
      }
    });
  }

  function wireReRenderHooks() {
    var root = document.getElementById('tom-retirement-architect');
    if (!root) return;
    wireVaultScaleManualGuard();
    var syncTimer = null;
    function scheduleSync(delayMs) {
      if (syncTimer) clearTimeout(syncTimer);
      syncTimer = setTimeout(function () {
        syncTimer = null;
        renderTomWarningAndPrescription();
        var curScale = computeMix(loadAnswers()).scale;
        syncVaultScaleInput(curScale, false);
      }, typeof delayMs === 'number' ? delayMs : 25);
    }

    // Re-sync whenever step options or submit are clicked
    root.addEventListener('click', function (ev) {
      var t = ev.target && ev.target.closest ? ev.target.closest('[data-pw-field], #btnSubmitPwAssessment, .pw-scale-btn, .pw-opt-btn, #btnEditPwInputs') : null;
      if (!t) return;
      if (t.getAttribute('data-pw-field') === 'scale') {
        userTypedCustomScale = false;
        var newScale = Number(t.getAttribute('data-pw-val')) || 300000;
        var cur = loadAnswers();
        cur.scale = newScale;
        cur.monthlyWithdrawal = Math.max(250, Math.round((newScale * 0.04 / 12) / 50) * 50);
        saveAnswers(cur);
        syncVaultScaleInput(newScale, true);
      } else if (t.id === 'btnSubmitPwAssessment') {
        userTypedCustomScale = false;
        var activeScale = readDomScale(loadAnswers().scale);
        var curSub = loadAnswers();
        curSub.scale = activeScale;
        saveAnswers(curSub);
        syncVaultScaleInput(activeScale, true);
        setTimeout(function () { syncVaultScaleInput(activeScale, true); }, 120);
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
      // Also observe pwScreen2 and tomPaidScreen4Vault display toggles (e.g. Vault unlock or #pricing)
      var s2 = document.getElementById('tomMorningBellClub');
      if (s2) {
        var obs = new MutationObserver(function () {
          if (s2.style.display !== 'none') {
            scheduleSync(25);
          }
        });
        obs.observe(s2, { attributes: true, attributeFilter: ['style'] });
      }
      var s4 = document.getElementById('tomPaidScreen4Vault');
      if (s4) {
        var obs4 = new MutationObserver(function () {
          scheduleSync(25);
        });
        obs4.observe(s4, { attributes: true, attributeFilter: ['style'] });
      }
    }
    window.addEventListener('tom:paid-unlocked', function () {
      scheduleSync(30);
    });
  }

  function boot() {
    injectStyles();
    wireScreen0QuickChips();
    wireEmailInstantUnlockHook();
    wireVaultProtectedDownloads();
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
