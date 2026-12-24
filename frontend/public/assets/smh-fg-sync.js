/* Live SMH Fear & Greed Sync Helper v2 (Strict CSP, Same-Origin JSON, Overwrite-Proof) */
(function () {
  'use strict';
  if (typeof window === 'undefined' || typeof document === 'undefined' || typeof fetch !== 'function') return;
  var canonicalTom = '';
  var canonicalGba = '';

  function enforceText() {
    var tomEl = document.getElementById('tomLiveTempText');
    if (tomEl && canonicalTom && tomEl.textContent !== canonicalTom) {
      tomEl.textContent = canonicalTom;
    }
    var gbaEl = document.getElementById('gbaLiveTempTextJp');
    if (gbaEl && canonicalGba && gbaEl.textContent !== canonicalGba) {
      gbaEl.textContent = canonicalGba;
    }
  }

  function hydrateMiniGauge(d) {
    var scNum = Math.max(0, Math.min(100, Number(d.score)));
    var sc = scNum.toFixed(1);
    var lbl = String(d.label_en || 'Extreme Fear');
    var dt = String(d.as_of_date || '');
    var smhP = d.prices && typeof d.prices.SMH === 'number' ? '$' + d.prices.SMH.toFixed(2) : '';
    var xlvP = d.prices && typeof d.prices.XLV === 'number' ? '$' + d.prices.XLV.toFixed(2) : '';
    var sgovP = d.prices && typeof d.prices.SGOV === 'number' ? '$' + d.prices.SGOV.toFixed(2) : '';
    var sgovY = typeof d.sgov_yield_12m_pct === 'number' ? ' (' + d.sgov_yield_12m_pct.toFixed(2) + '%)' : '';

    var elScore = document.getElementById('tomMiniFgScore');
    var elLabel = document.getElementById('tomMiniFgLabel');
    var elDate = document.getElementById('tomMiniFgDate');
    var elPrice = document.getElementById('tomMiniFgPrice');
    var elMarker = document.getElementById('tomMiniFgMarker');
    if (elScore) elScore.textContent = sc + ' / 100';
    if (elLabel) elLabel.textContent = lbl;
    if (elDate && dt) elDate.textContent = 'US Close ' + dt;
    if (elPrice && smhP && xlvP) {
      elPrice.textContent = 'SMH ' + smhP + ' | XLV ' + xlvP + (sgovP ? (' | SGOV ' + sgovP + sgovY) : '');
    }
    if (elMarker) elMarker.style.left = scNum.toFixed(1) + '%';
  }

  function hydrate() {
    var tomEl = document.getElementById('tomLiveTempText');
    var gbaEl = document.getElementById('gbaLiveTempTextJp');
    var miniEl = document.getElementById('tomMiniFgGaugeCard');
    if (!tomEl && !gbaEl && !miniEl) return;
    fetch('/data/smh_fg_latest.json?v=' + Math.floor(Date.now() / 300000), { cache: 'no-cache' })
      .then(function (r) { return r && r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d || typeof d.score !== 'number' || !d.as_of_date) return;
        window.__dcTomLatestFg = {
          score: Math.round(Number(d.score) * 10) / 10,
          label_en: String(d.label_en || ''),
          as_of_date: String(d.as_of_date || ''),
          sgov_yield_12m_pct: typeof d.sgov_yield_12m_pct === 'number' ? d.sgov_yield_12m_pct : null
        };
        var sc = Number(d.score).toFixed(1);
        canonicalTom = 'Data As Of: ' + d.as_of_date + ' | SMH Fear & Greed: ' + sc + ' / 100 (' + String(d.label_en || 'Extreme Fear') + ') \u2192';
        canonicalGba = '\u6700\u65b0\u30c7\u30fc\u30bf\u57fa\u6e96\u65e5\uff1a' + d.as_of_date + ' \u30fb SMH\u6050\u6016\u3068\u5f37\u6b32\u6307\u6570\uff1a' + sc + ' / 100\uff08' + String(d.label_ja || '\u6975\u5ea6\u306e\u6050\u6016') + '\u570f\uff09 \u2192';
        enforceText();
        hydrateMiniGauge(d);
        [tomEl, gbaEl].forEach(function (el) {
          if (!el || el._smhFgObs) return;
          el._smhFgObs = true;
          var mo = new MutationObserver(enforceText);
          mo.observe(el, { childList: true, characterData: true, subtree: true });
        });
        setTimeout(enforceText, 450);
        setTimeout(enforceText, 1200);
      })
      .catch(function () {});
  }

  function bindTomInlineStepAndStartParam() {
    var inlineBtns = document.querySelectorAll('[data-tom-inline-obj]');
    if (inlineBtns && inlineBtns.length) {
      inlineBtns.forEach(function (btn) {
        if (btn.__dcInlineBound) return;
        btn.__dcInlineBound = true;
        btn.addEventListener('click', function () {
          var objVal = btn.getAttribute('data-tom-inline-obj') || 'balanced';
          setTimeout(function () {
            var realOpt = document.querySelector('#pwScreen1 [data-pw-field="objective"][data-pw-val="' + objVal + '"]');
            if (realOpt && typeof realOpt.click === 'function') {
              realOpt.click();
            }
          }, 40);
        });
      });
    }
    try {
      var sp = new URLSearchParams((window.location && window.location.search) || '');
      if (sp.get('start') === '1' && document.getElementById('btnStartPwStepUp')) {
        var qScale = sp.get('scale');
        setTimeout(function () {
          var startBtn = document.getElementById('btnStartPwStepUp');
          var s0 = document.getElementById('pwScreen0');
          if (startBtn && s0 && s0.style.display !== 'none') {
            startBtn.click();
            if (qScale) {
              var scBtn = document.querySelector('#pwScreen1 [data-pw-field="scale"][data-pw-val="' + qScale + '"]');
              if (scBtn) scBtn.classList.add('is-selected');
            }
          }
        }, 280);
      }
    } catch (_) {}
  }

  function bindTomLandingQuickSignup() {
    var form = document.getElementById('tomLandingQuickForm');
    if (!form || form.__dcQuickBound) return;
    form.__dcQuickBound = true;
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var hp = document.getElementById('tomLandingQuickHp');
      if (hp && hp.value) return;
      var inp = document.getElementById('tomLandingQuickEmail');
      var statusEl = document.getElementById('tomLandingQuickStatus');
      var btn = document.getElementById('btnTomLandingQuickSubmit');
      var email = inp ? String(inp.value || '').trim().toLowerCase() : '';
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) {
        if (statusEl) {
          statusEl.style.display = 'block';
          statusEl.style.color = '#991B1B';
          statusEl.textContent = 'Please enter a valid email address.';
        }
        return;
      }
      if (btn) {
        btn.disabled = true;
        btn.textContent = 'Saving...';
      }
      var crm = window.DreamCompanyCRM;
      var quickRegOpts = {
        action: 'register_member',
        div: 'TOM',
        email: email,
        nickname: '',
        segment: 'tom_landing_quick_2p_pdf',
        lang: 'en-US',
        notes: 'landing_top_2p_pdf',
        message: 'landing_top_2p_pdf'
      };
      try {
        var rawAns = localStorage.getItem('tom_pw_stepup_answers_v1');
        if (rawAns) {
          var ansObj = JSON.parse(rawAns);
          if (ansObj && typeof ansObj === 'object' && Number(ansObj.scale) >= 10000) {
            var fg = window.__dcTomLatestFg || {};
            var techMixVal = String(ansObj.techMix || ansObj.tech_mix || '');
            var comfortVal = String(ansObj.comfort || '');
            var objVal = String(ansObj.objective || '');
            var wpKey = techMixVal === 'tech_high'
              ? 'tech_concentration'
              : ((comfortVal === 'dd10' || objVal === 'preservation') ? 'sequence_crash' : 'steady_baseline');
            quickRegOpts.tom_summary = {
              source: 'main_simulator',
              tool_slug: '',
              portfolio_usd: Math.round(Number(ansObj.scale)),
              monthly_withdrawal_usd: null,
              withdrawal_rate_pct: null,
              horizon_years: null,
              cash_buffer_months: null,
              smh_pct: null,
              xlv_pct: null,
              sgov_pct: null,
              objective: objVal,
              comfort: comfortVal,
              tech_mix: techMixVal,
              risk_state: wpKey !== 'steady_baseline' ? 'risk' : 'calm',
              weak_point_key: wpKey,
              fg_score: typeof fg.score === 'number' ? fg.score : null,
              fg_label: String(fg.label_en || ''),
              fg_as_of: String(fg.as_of_date || '')
            };
          }
        }
      } catch (_) {}
      var regPromise = (crm && typeof crm.registerMember === 'function')
        ? crm.registerMember(quickRegOpts)
        : Promise.resolve({ ok: false, error: 'CRM_UNAVAILABLE' });

      function renderQuickStatus(colorHex, textCopy, btnCopy) {
        if (statusEl) {
          statusEl.style.display = 'block';
          statusEl.style.color = colorHex;
          statusEl.textContent = '';
          var span = document.createElement('span');
          span.textContent = textCopy + ' ';
          var link = document.createElement('a');
          link.href = '/assets/downloads/tom_sample_2p.pdf';
          link.target = '_blank';
          link.rel = 'noopener';
          link.style.color = '#0F2C22';
          link.style.textDecoration = 'underline';
          link.textContent = 'Open Free 2-Page Crisis PDF Now \u2192';
          statusEl.appendChild(span);
          statusEl.appendChild(link);
        }
        if (btn) {
          btn.disabled = false;
          btn.textContent = btnCopy;
        }
      }

      function handleQuickResult(res) {
        var confirmed = Boolean(res && res.ok === true && !res.queued_for_sync && !res.local_fallback);
        var wStatus = confirmed && res.welcome_status ? String(res.welcome_status).toLowerCase() : '';
        var deliveryFailed = Boolean(confirmed && (res.email_delivery_failed || wStatus === 'retry_queued' || wStatus === 'failed'));

        if (!confirmed) {
          renderQuickStatus(
            '#991B1B',
            'Could not confirm signup right now. Please try again in a moment, or open the free 2-page PDF directly below.',
            'Send Free 2-Page PDF \u2192'
          );
          return;
        }

        try {
          localStorage.setItem('tom_free_member_email', email);
        } catch (_) {}
        if (crm && typeof crm.trackFunnelEvent === 'function') {
          try { crm.trackFunnelEvent('TOM', 'email_signup', { event_meta: 'tom_landing_quick_2p_pdf' }); } catch (_) {}
        }

        if (deliveryFailed) {
          renderQuickStatus(
            '#92400E',
            'Your email is saved, but email delivery is temporarily delayed (auto-retry scheduled). Open the free 2-page PDF directly below.',
            'Saved \u00b7 Open Free 2-Page PDF Below'
          );
        } else if (wStatus === 'queued' || wStatus === 'deferred_cap') {
          renderQuickStatus(
            '#0F2C22',
            'Saved. Your welcome email is being sent (allow 1-2 min) - you can also open the free 2-page PDF right now.',
            'Saved \u00b7 Sending Welcome Email'
          );
        } else if (wStatus === 'sent' || wStatus === 'recently_registered' || (res.welcome_sent === true && !wStatus)) {
          renderQuickStatus(
            '#065F46',
            wStatus === 'recently_registered'
              ? 'Already registered for ' + email + '. Risk-zone and semi-annual check-in alerts are active.'
              : 'Saved. Welcome email sent - risk-zone and semi-annual check-in alerts are active.',
            'Saved \u2713 Open 2-Page PDF Below'
          );
        } else {
          renderQuickStatus(
            '#92400E',
            'Your email is saved, but email delivery is temporarily delayed (auto-retry scheduled). Open the free 2-page PDF directly below.',
            'Saved \u00b7 Open Free 2-Page PDF Below'
          );
        }
      }

      Promise.resolve(regPromise).then(handleQuickResult).catch(function () {
        handleQuickResult({ ok: false, error: 'NETWORK_ERROR' });
      });
    });
  }

  function syncTomPersonalizedCopy() {
    try {
      var s0Lead = document.getElementById('tomScreen0ValueLead') || document.querySelector('#pwScreen0 .pw-above-fold-cta p');
      if (s0Lead && s0Lead.textContent.indexOf('stress-test summary matched') < 0) {
        s0Lead.textContent = 'Selling shares during a 20% drop turns a temporary drawdown into permanent capital loss. Pick your stage below for a free stress-test summary matched to your portfolio and monthly draw.';
      }
      var h1 = document.querySelector('#pwScreen0 h1.pw-serif-h1');
      if (h1 && h1.textContent.indexOf('\u2014') >= 0) {
        h1.textContent = 'See How Long Your Cash Cushion Lasts in a Multi-Year Bear Market.';
      }

      var box = document.getElementById('tom-passwordless-club-signup');
      if (!box) return;
      var gateEmailInp = document.getElementById('pwGateEmailInput');
      if (gateEmailInp && gateEmailInp.placeholder !== 'you@example.com') {
        gateEmailInp.placeholder = 'you@example.com';
      }
      var titleEl = box.querySelector('.pw-save-summary-title');
      var leadEl = box.querySelector('p');
      var btnEl = document.getElementById('btnPwGateSubmit');

      var scaleVal = 0;
      try {
        var rawAns = localStorage.getItem('tom_pw_stepup_answers_v1');
        if (rawAns) {
          var parsed = JSON.parse(rawAns);
          if (parsed && Number(parsed.scale) >= 10000) scaleVal = Math.round(Number(parsed.scale));
        }
      } catch (_) {}
      var selScaleBtn = document.querySelector('#pwScreen1 [data-pw-field="scale"].is-selected');
      if (!scaleVal && selScaleBtn) {
        var scAttr = Number(selScaleBtn.getAttribute('data-pw-val') || 0);
        if (scAttr >= 10000) scaleVal = Math.round(scAttr);
      }

      function readPct(id) {
        var el = document.getElementById(id);
        if (!el) return null;
        var m = String(el.textContent || '').match(/(\d+)/);
        return m ? Number(m[1]) : null;
      }
      var smh = readPct('pwPctSmh');
      var xlv = readPct('pwPctXlv');
      var sgov = readPct('pwPctSgov');
      var ratioStr = (smh !== null && xlv !== null && sgov !== null) ? (smh + '/' + xlv + '/' + sgov) : '';
      var scaleStr = scaleVal >= 10000 ? ('$' + scaleVal.toLocaleString('en-US')) : '';
      var wdEl = document.getElementById('pwWithdrawInput');
      var wdNum = wdEl ? Math.round(Number(String(wdEl.value || '').replace(/[^0-9.]/g, ''))) : 0;
      var wdStr = (isFinite(wdNum) && wdNum >= 100) ? ('$' + wdNum.toLocaleString('en-US') + '/mo') : '';

      var parts = [];
      if (scaleStr) parts.push(scaleStr);
      if (wdStr) parts.push(wdStr);
      if (ratioStr) parts.push(ratioStr);
      var tag = parts.join(' | ');

      if (titleEl) {
        titleEl.textContent = tag
          ? ('Email yourself a 2000/2008/2022 crash-buffer note for your ' + tag + ' scenario')
          : 'Email yourself a 2000/2008/2022 crash-buffer note for your scenario';
      }
      if (leadEl && leadEl.textContent.indexOf('3-crash survival note') < 0) {
        leadEl.textContent = 'Get your scenario-matched 3-crash survival note, 24-month cash buffer checklist, and 2-page crisis PDF by email (free, no card).';
      }
      if (btnEl && !btnEl.disabled && String(btnEl.textContent || '').indexOf('Saved') < 0) {
        btnEl.textContent = scaleStr
          ? ('Email My ' + scaleStr + ' Crash-Buffer Note \u2192')
          : 'Email My Crash-Buffer Note \u2192';
      }
    } catch (_) {}
  }

  function bindTomPersonalizedCopyObserver() {
    syncTomPersonalizedCopy();
    setTimeout(syncTomPersonalizedCopy, 250);
    setTimeout(syncTomPersonalizedCopy, 900);
    document.addEventListener('click', function (ev) {
      var t = ev.target && ev.target.closest ? ev.target.closest('[data-pw-field], #btnSubmitPwAssessment, #btnStartPwStepUp, [data-tom-quick-chip], [data-tom-inline-obj]') : null;
      if (t) {
        setTimeout(syncTomPersonalizedCopy, 60);
        setTimeout(syncTomPersonalizedCopy, 320);
      }
    }, true);
    var s2 = document.getElementById('pwScreen2');
    if (s2 && !s2.__dcCopyObs && typeof MutationObserver === 'function') {
      s2.__dcCopyObs = true;
      var mo2 = new MutationObserver(function () { setTimeout(syncTomPersonalizedCopy, 30); });
      mo2.observe(s2, { attributes: true, attributeFilter: ['style', 'class'] });
    }
    var ratioEl = document.getElementById('pwPctSmh');
    if (ratioEl && !ratioEl.__dcCopyObs && typeof MutationObserver === 'function') {
      ratioEl.__dcCopyObs = true;
      var moR = new MutationObserver(function () { setTimeout(syncTomPersonalizedCopy, 30); });
      moR.observe(ratioEl, { childList: true, characterData: true, subtree: true });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { hydrate(); bindTomInlineStepAndStartParam(); bindTomLandingQuickSignup(); bindTomPersonalizedCopyObserver(); });
  } else {
    hydrate(); bindTomInlineStepAndStartParam(); bindTomLandingQuickSignup(); bindTomPersonalizedCopyObserver();
  }
  window.addEventListener('load', function () { enforceText(); syncTomPersonalizedCopy(); });
})();
