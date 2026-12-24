/* Dream Company Daytime pSEO 3-Second Passwordless Signup & Senior Font Helper (Strict CSP, 100% ASCII) */
(function () {
  'use strict';
  if (typeof window === 'undefined' || typeof document === 'undefined') return;

  function bindFontControls() {
    var btns = document.querySelectorAll('[data-dc-font-size]');
    if (!btns || !btns.length) return;
    btns.forEach(function (btn) {
      if (btn.__dcFontBound) return;
      btn.__dcFontBound = true;
      btn.addEventListener('click', function () {
        var sz = btn.getAttribute('data-dc-font-size') || '22px';
        document.documentElement.style.setProperty('--base-font', sz);
        btns.forEach(function (b) { b.classList.remove('active'); });
        btn.classList.add('active');
      });
    });
  }

  function bindPseoSignupForms() {
    var forms = document.querySelectorAll('form[data-dc-pseo-signup]');
    if (!forms || !forms.length) return;
    forms.forEach(function (form) {
      if (form.__dcSignupBound) return;
      form.__dcSignupBound = true;
      form.addEventListener('submit', function (ev) {
        ev.preventDefault();
        var hp = form.querySelector('input[name="website_hp"]');
        if (hp && hp.value) return;
        var inp = form.querySelector('input[type="email"]');
        var btn = form.querySelector('button[type="submit"]');
        var statusEl = form.parentElement ? form.parentElement.querySelector('[data-dc-pseo-status]') : null;
        var email = inp ? String(inp.value || '').trim().toLowerCase() : '';
        var msgErr = form.getAttribute('data-msg-err') || 'Please enter a valid email address.';
        var msgOk = form.getAttribute('data-msg-ok') || 'Saved.';
        var rewardUrl = form.getAttribute('data-reward-url') || '/';
        var rewardLabel = form.getAttribute('data-reward-label') || 'Open Free Resource';
        var divCode = form.getAttribute('data-div') || 'GBA';
        var seg = form.getAttribute('data-segment') || 'pseo_quick_signup';
        var lang = form.getAttribute('data-lang') || 'en';
        var slug = form.getAttribute('data-slug') || '';

        if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) {
          if (statusEl) {
            statusEl.style.display = 'block';
            statusEl.style.color = '#B91C1C';
            statusEl.textContent = msgErr;
          }
          return;
        }
        var origBtnText = btn ? btn.textContent : '';
        if (btn) btn.disabled = true;

        var crm = window.DreamCompanyCRM;
        var regOpts = {
          action: 'register_member',
          div: divCode,
          email: email,
          nickname: '',
          segment: seg,
          lang: lang,
          notes: 'pseo:' + slug,
          message: 'pseo:' + slug
        };
        if (String(divCode).toUpperCase() === 'TOM') {
          try { localStorage.setItem('tom_free_member_email', email); } catch (_) {}
          try {
            if (window.__dcTomToolsBridge && typeof window.__dcTomToolsBridge.buildCrmSummary === 'function') {
              var tomSum = window.__dcTomToolsBridge.buildCrmSummary();
              if (tomSum) regOpts.tom_summary = tomSum;
            }
          } catch (_) {}
        }
        var p = (crm && typeof crm.registerMember === 'function')
          ? crm.registerMember(regOpts)
          : Promise.resolve({ ok: false, error: 'CRM_UNAVAILABLE' });

        function renderPseoStatus(tone, msgText) {
          if (!statusEl) return;
          statusEl.style.display = 'block';
          if (tone === 'error') {
            statusEl.style.color = '#991B1B';
          } else if (tone === 'delayed') {
            statusEl.style.color = '#92400E';
          } else if (tone === 'queued') {
            statusEl.style.color = divCode === 'HERO' ? '#A7F3D0' : '#0F2C22';
          } else {
            statusEl.style.color = divCode === 'HERO' ? '#6EE7B7' : '#065F46';
          }
          statusEl.textContent = '';
          var sp = document.createElement('span');
          sp.textContent = msgText + ' ';
          var a = document.createElement('a');
          a.href = rewardUrl;
          if (/\.pdf$/i.test(rewardUrl)) {
            a.target = '_blank';
            a.rel = 'noopener';
          }
          a.style.textDecoration = 'underline';
          a.style.fontWeight = '800';
          a.style.color = divCode === 'HERO' ? '#FDE68A' : '#0F2C22';
          a.textContent = rewardLabel;
          statusEl.appendChild(sp);
          statusEl.appendChild(a);
        }

        function handleResult(res) {
          var isTom = String(divCode).toUpperCase() === 'TOM';
          var confirmed = Boolean(res && res.ok === true && !res.queued_for_sync && !res.local_fallback);
          var wStatus = confirmed && res.welcome_status ? String(res.welcome_status).toLowerCase() : '';
          var deliveryFailed = Boolean(confirmed && (res.email_delivery_failed || wStatus === 'retry_queued' || wStatus === 'failed'));

          if (!confirmed) {
            renderPseoStatus('error', 'Could not confirm signup right now. Please try again in a moment, or open the free 2-page PDF directly below.');
            if (btn) {
              btn.disabled = false;
              btn.textContent = origBtnText;
            }
            return;
          }

          if (crm && typeof crm.trackFunnelEvent === 'function') {
            try { crm.trackFunnelEvent(divCode, 'email_signup', { event_meta: seg + ':' + slug }); } catch (_) {}
          }

          if (deliveryFailed) {
            renderPseoStatus('delayed', 'Your email is saved, but email delivery is temporarily delayed (auto-retry scheduled). Open the free 2-page PDF directly below.');
          } else if (wStatus === 'queued' || wStatus === 'deferred_cap') {
            renderPseoStatus('queued', 'Saved. Your welcome email is being sent (allow 1-2 min) - you can also open the free 2-page PDF right now.');
          } else if (wStatus === 'sent' || wStatus === 'recently_registered' || (res.welcome_sent === true && !wStatus)) {
            if (isTom) {
              renderPseoStatus('sent', wStatus === 'recently_registered'
                ? 'Already registered. Your risk-zone and semi-annual check-in alerts are active.'
                : 'Saved. Welcome email sent - risk-zone and semi-annual check-in alerts are active.');
            } else {
              renderPseoStatus('sent', email + ' - ' + msgOk);
            }
          } else {
            renderPseoStatus('delayed', 'Your email is saved, but email delivery is temporarily delayed (auto-retry scheduled). Open the free 2-page PDF directly below.');
          }

          if (btn) {
            btn.disabled = false;
            btn.textContent = origBtnText;
          }
        }

        Promise.resolve(p).then(handleResult).catch(function () {
          handleResult({ ok: false, error: 'NETWORK_ERROR' });
        });
      });
    });
  }

  function init() {
    bindFontControls();
    bindPseoSignupForms();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
