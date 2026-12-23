/* TruthOfMarket Payment Return Page Engine (Strict CSP · Zero Hangul · 100% Client LocalStorage) */
(function initTomSuccessPage() {
  'use strict';

  var STORAGE_KEY = 'tom_pw_stepup_answers_v1';

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function fmtUsd(n) { return '$' + Math.round(Number(n) || 0).toLocaleString('en-US'); }

  function readLocalAnswers() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      var parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object' && Number(parsed.scale) >= 10000) return parsed;
    } catch (_) {}
    return null;
  }

  function saveLocalAnswers(obj) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(obj)); } catch (_) {}
  }

  function computePrescription(ans) {
    var obj = ans.objective || 'balanced';
    var comfort = ans.comfort || 'dd18';
    var smh = 55, xlv = 35, sgov = 10;
    if (obj === 'growth') { smh = 68; xlv = 27; sgov = 5; }
    else if (obj === 'preservation') { smh = 35; xlv = 45; sgov = 20; }
    if (comfort === 'dd10') { smh = Math.max(25, smh - 12); xlv += 5; sgov = 100 - smh - xlv; }
    else if (comfort === 'dd25') { sgov = Math.max(0, sgov - 5); smh += 8; xlv = 100 - smh - sgov; }
    var scale = Math.max(10000, Number(ans.scale) || 300000);
    var monthlyW = Math.max(100, Number(ans.monthlyWithdrawal) || Math.max(250, Math.round((scale * 0.04 / 12) / 50) * 50));
    var buffer24m = monthlyW * 24;
    var smhUsd = Math.round(scale * smh / 100);
    var xlvUsd = Math.round(scale * xlv / 100);
    var sgovUsd = Math.max(0, scale - smhUsd - xlvUsd);
    var recommendedSgovUsd = Math.max(sgovUsd, Math.min(scale * 0.35, buffer24m));
    var drift5Smh = Math.round(smhUsd * 0.05);
    var drift5Xlv = Math.round(xlvUsd * 0.05);
    // Approximate reference ETF prices for educational share-unit illustration (SMH ~$240, XLV ~$145, SGOV ~$100.5)
    var estSmhSh = Math.max(1, Math.round(smhUsd / 240));
    var estXlvSh = Math.max(1, Math.round(xlvUsd / 145));
    var estSgovSh = Math.max(1, Math.round(sgovUsd / 100.5));
    var rebalSmhSh = Math.max(1, Math.round(drift5Smh / 240));
    var rebalXlvSh = Math.max(1, Math.round(drift5Xlv / 145));
    return {
      smh: smh, xlv: xlv, sgov: sgov, scale: scale, monthlyW: monthlyW, buffer24m: buffer24m,
      smhUsd: smhUsd, xlvUsd: xlvUsd, sgovUsd: sgovUsd, recommendedSgovUsd: recommendedSgovUsd,
      drift5Smh: drift5Smh, drift5Xlv: drift5Xlv,
      estSmhSh: estSmhSh, estXlvSh: estXlvSh, estSgovSh: estSgovSh,
      rebalSmhSh: rebalSmhSh, rebalXlvSh: rebalXlvSh
    };
  }

  function renderReport(ans) {
    var mount = document.getElementById('tomRxReportMount');
    if (!mount) return;
    var r = computePrescription(ans);
    var todayStr = new Date().toISOString().slice(0, 10);
    mount.innerHTML =
      '<section class="rx-card">' +
        '<h2 class="rx-h2">1. Your 24-Month SGOV Cash Cushion Target (' + todayStr + ')</h2>' +
        '<div class="rx-grid">' +
          '<div class="rx-kpi is-hl"><div class="rx-kpi-lbl">24-Month SGOV Buffer Target</div><div class="rx-kpi-val">' + fmtUsd(r.buffer24m) + '</div><div class="rx-kpi-sub">' + fmtUsd(r.monthlyW) + '/mo &times; 24 months isolated from equities</div></div>' +
          '<div class="rx-kpi"><div class="rx-kpi-lbl">Household Study Scale</div><div class="rx-kpi-val">' + fmtUsd(r.scale) + '</div><div class="rx-kpi-sub">' + r.smh + '% SMH / ' + r.xlv + '% XLV / ' + r.sgov + '% SGOV</div></div>' +
          '<div class="rx-kpi"><div class="rx-kpi-lbl">Model Reserve Bucket Floor</div><div class="rx-kpi-val">' + fmtUsd(r.recommendedSgovUsd) + '</div><div class="rx-kpi-sub">Larger of base SGOV weight or 24-mo cash runway</div></div>' +
        '</div>' +
      '</section>' +

      '<section class="rx-card">' +
        '<h2 class="rx-h2">2. Exact 3-Bucket Dollar Allocation &amp; Tax-Location Matrix (' + fmtUsd(r.scale) + ')</h2>' +
        '<div class="rx-table-wrap"><table class="rx-tbl"><thead><tr><th>Bucket (1x ETF)</th><th>Target Weight</th><th>Exact Dollar Allocation</th><th>Illustrative Shares*</th><th>Suggested Account Location Study</th></tr></thead><tbody>' +
          '<tr><td><strong>SMH</strong> (US Semiconductor 1x)</td><td class="num">' + r.smh + '%</td><td class="num">' + fmtUsd(r.smhUsd) + '</td><td class="num">~' + r.estSmhSh.toLocaleString('en-US') + ' sh</td><td>Roth IRA / Tax-Advantaged Growth Bucket</td></tr>' +
          '<tr><td><strong>XLV</strong> (US Healthcare 1x)</td><td class="num">' + r.xlv + '%</td><td class="num">' + fmtUsd(r.xlvUsd) + '</td><td class="num">~' + r.estXlvSh.toLocaleString('en-US') + ' sh</td><td>Traditional 401(k) / Rollover IRA Stability</td></tr>' +
          '<tr class="is-hi"><td><strong>SGOV</strong> (0&ndash;3 Mo US T-Bill)</td><td class="num">' + r.sgov + '%</td><td class="num">' + fmtUsd(r.sgovUsd) + '</td><td class="num">~' + r.estSgovSh.toLocaleString('en-US') + ' sh</td><td>Taxable Brokerage / Liquid Withdrawal Bucket (state tax-exempt T-bill interest)</td></tr>' +
        '</tbody></table></div>' +
        '<p class="rx-lead" style="margin-top:8px;font-size:0.8rem;">*Illustrative share count uses reference prices ($240 SMH / $145 XLV / $100.50 SGOV); divide each dollar bucket by live quote at your brokerage before placing limit orders.</p>' +
      '</section>' +

      '<section class="rx-card">' +
        '<h2 class="rx-h2">3. SMH Fear &amp; Greed Zone Limit-Order Rebalancing Bands (&plusmn;5% Rule)</h2>' +
        '<div class="rx-table-wrap"><table class="rx-tbl"><thead><tr><th>SMH Fear &amp; Greed Regime</th><th>Historical Action Rule</th><th>Illustrative Tranche Size</th></tr></thead><tbody>' +
          '<tr class="is-hi"><td><strong>&le; 10 Extreme Fear</strong></td><td>Do NOT sell equities; draw monthly income strictly from SGOV (' + fmtUsd(r.buffer24m) + ' target). If SMH weight drifts &minus;5% below target, review gradual XLV/SGOV limit rebalance.</td><td class="num">~' + fmtUsd(r.drift5Smh) + ' (~' + r.rebalSmhSh + ' sh SMH)</td></tr>' +
          '<tr><td><strong>25 &ndash; 75 Neutral Band</strong></td><td>Hold allocation undisturbed; perform calm semi-annual drift check only in Jan &amp; Jul.</td><td class="num">$0 (Hold)</td></tr>' +
          '<tr><td><strong>&ge; 80 Extreme Greed</strong></td><td>If SMH weight exceeds +' + (r.smh + 5) + '% band, trim excess via Limit Sell to refill 24-month SGOV cash buffer (' + fmtUsd(r.buffer24m) + ') and XLV.</td><td class="num">~' + fmtUsd(r.drift5Xlv) + ' (~' + r.rebalXlvSh + ' sh XLV)</td></tr>' +
        '</tbody></table></div>' +
      '</section>' +

      '<section class="rx-card">' +
        '<h2 class="rx-h2">4. Fidelity, Charles Schwab &amp; Vanguard 5-Minute Limit-Order Checklist</h2>' +
        '<ol class="rx-list">' +
          '<li><strong>Avoid the First 15 Minutes (9:30&ndash;9:45 AM ET):</strong> Wait until opening ETF bid-ask spreads tighten before entering orders.</li>' +
          '<li><strong>Verify 1x Spot Ticker Symbols:</strong> Confirm exact tickers <strong>SMH</strong>, <strong>XLV</strong>, and <strong>SGOV</strong> (zero 2x/3x leveraged ETFs).</li>' +
          '<li><strong>Always Select &ldquo;Limit&rdquo; Order (Never Market):</strong> Set Limit price at or within $0.05 of the live Ask (buy) or Bid (sell), Day duration.</li>' +
          '<li><strong>Log &amp; Close the App:</strong> Record fills in your 185-Formula Excel workbook and set your next drift check 6 months out.</li>' +
        '</ol>' +
      '</section>';
  }

  function wireVaultPanel() {
    var qs = new URLSearchParams(window.location.search || '');
    var emailParam = qs.get('customer_email') || qs.get('email') || '';
    var codeParam = qs.get('checkout_id') || qs.get('receipt_id') || qs.get('order_id') || '';
    var emInp = document.getElementById('tomVaultEmail');
    var codeInp = document.getElementById('tomVaultCode');
    var st = document.getElementById('tomVaultStatus');
    if (emInp && emailParam) emInp.value = emailParam;
    if (codeInp && codeParam) codeInp.value = codeParam;

    function runVerify(em, code) {
      if (!window.DreamCompanyCRM || typeof window.DreamCompanyCRM.verifyEntitlement !== 'function') {
        if (st) { st.style.display = 'block'; st.textContent = 'Check your Whop receipt email for instant PDF + .xlsx downloads, or email hello@truthofmarket.com.'; }
        return;
      }
      window.DreamCompanyCRM.verifyEntitlement({ div: 'TOM', email: em, access_code: code }).then(function (res) {
        if (!st) return;
        st.style.display = 'block';
        if (res && res.authorized) {
          try { localStorage.setItem('rsa_pro_unlocked', 'true'); } catch (_) {}
          var dlHtml = '<strong>Vault Unlocked!</strong> ';
          var dls = (res && res.downloads) || {};
          var pdfUrl = dls.tom_master_14p || res.download_url || '';
          if (pdfUrl) {
            dlHtml += '<a href="' + esc(pdfUrl) + '" target="_blank" rel="noopener" style="color:#065F46;font-weight:900;text-decoration:underline;">Download 14p Playbook (.pdf)</a> ';
          }
          if (dls.tom_rebalance_xlsx) {
            dlHtml += '&middot; <a href="' + esc(dls.tom_rebalance_xlsx) + '" target="_blank" rel="noopener" style="color:#0F2C22;font-weight:900;text-decoration:underline;">Download 185-Formula Excel (.xlsx)</a> ';
          }
          if (dls.tom_offline_simulator_html) {
            dlHtml += '&middot; <a href="' + esc(dls.tom_offline_simulator_html) + '" target="_blank" rel="noopener" style="color:#0F2C22;font-weight:900;text-decoration:underline;">Download Offline Simulator (.html)</a> ';
          }
          dlHtml += '&middot; <a href="/#tomPaidScreen4Vault" style="color:#0F2C22;font-weight:800;text-decoration:underline;">Open Full Interactive Vault &rarr;</a>';
          st.innerHTML = dlHtml;
        } else {
          st.textContent = 'Receipt sync pending (Whop webhooks usually confirm in 5-15 seconds). Click "Send 6-Digit Email Code" or check your Whop receipt email.';
        }
      });
    }

    if (emailParam && codeParam) {
      runVerify(emailParam, codeParam);
    }

    var form = document.getElementById('tomVaultUnlockForm');
    if (form) {
      form.addEventListener('submit', function (ev) {
        ev.preventDefault();
        var em = String((emInp && emInp.value) || '').trim().toLowerCase();
        var cd = String((codeInp && codeInp.value) || '').trim();
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(em)) {
          if (st) { st.style.display = 'block'; st.textContent = 'Please enter the email used at Whop checkout.'; }
          return;
        }
        runVerify(em, cd);
      });
    }

    var otpBtn = document.getElementById('btnTomReqOtp');
    if (otpBtn) {
      otpBtn.addEventListener('click', function () {
        var em = String((emInp && emInp.value) || '').trim().toLowerCase();
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(em)) {
          if (st) { st.style.display = 'block'; st.textContent = 'Enter your checkout email first, then click Send 6-Digit Email Code.'; }
          return;
        }
        if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.requestOtp === 'function') {
          window.DreamCompanyCRM.requestOtp({ div: 'TOM', email: em }).then(function () {
            if (st) { st.style.display = 'block'; st.textContent = '6-digit verification code sent to ' + em + '. Enter it above to unlock your Private R2 downloads.'; }
          });
        }
      });
    }
  }

  function boot() {
    var saved = readLocalAnswers();
    var fbBox = document.getElementById('tomFallbackBox');
    var effective = saved || { objective: 'balanced', scale: 300000, comfort: 'dd18', techMix: 'tech_high', monthlyWithdrawal: 1000 };
    if (!saved && fbBox) {
      fbBox.style.display = 'block';
    }
    var scEl = document.getElementById('fbTomScale');
    var wEl = document.getElementById('fbTomWithdraw');
    var oEl = document.getElementById('fbTomObjective');
    var cEl = document.getElementById('fbTomComfort');
    if (scEl) scEl.value = String(effective.scale || 300000);
    if (wEl) wEl.value = String(effective.monthlyWithdrawal || Math.max(250, Math.round((effective.scale * 0.04 / 12) / 50) * 50));
    if (oEl) oEl.value = effective.objective || 'balanced';
    if (cEl) cEl.value = effective.comfort || 'dd18';

    renderReport(effective);

    var fbForm = document.getElementById('tomFallbackForm');
    if (fbForm) {
      fbForm.addEventListener('submit', function (ev) {
        ev.preventDefault();
        var nextAns = {
          scale: Math.max(10000, Number(scEl && scEl.value) || 300000),
          monthlyWithdrawal: Math.max(100, Number(wEl && wEl.value) || 1000),
          objective: (oEl && oEl.value) || 'balanced',
          comfort: (cEl && cEl.value) || 'dd18',
          techMix: 'tech_high'
        };
        saveLocalAnswers(nextAns);
        renderReport(nextAns);
        if (fbBox) fbBox.style.display = 'none';
      });
    }

    var toggleBtn = document.getElementById('btnTomToggleFallback');
    if (toggleBtn && fbBox) {
      toggleBtn.addEventListener('click', function () {
        fbBox.style.display = fbBox.style.display === 'none' ? 'block' : 'none';
      });
    }
    var printBtn = document.getElementById('btnTomPrintPdf');
    if (printBtn) {
      printBtn.addEventListener('click', function () { window.print(); });
    }
    wireVaultPanel();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
