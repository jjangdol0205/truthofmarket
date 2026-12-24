/* TruthOfMarket — Strict-CSP External Subpage & Essay Runtime (v20261203dr) */
(function () {
  'use strict';
  if (typeof window === 'undefined') return;

  window.PAYMENT_CONFIG = window.PAYMENT_CONFIG || {
    PROVIDER: 'whop',
    DIVISION: 'TOM',
    STORE_SLOT: 'FINANCE_STORE_SLOT',
    STORE_LIVE_READY: true,
    COMPANY_ID: 'biz_4ynqri19wFDIwm',
    STORE_NAME: 'TruthOfMarket Research',
    WHOP_PLAN_IDS: {
      starter: 'plan_xIpLzFNR8SlMz',
      monthly: 'plan_xVJeNwyrDef8T',
      annual: 'plan_9sdgFI753ucXQ'
    },
    WHOP_CHECKOUT_URLS: {
      starter: 'https://whop.com/checkout/plan_xIpLzFNR8SlMz',
      monthly: 'https://whop.com/checkout/plan_xVJeNwyrDef8T',
      annual: 'https://whop.com/checkout/plan_9sdgFI753ucXQ'
    },
    WHOP_TOM_STARTER_URL: 'https://whop.com/checkout/plan_xIpLzFNR8SlMz',
    WHOP_TOM_MONTHLY_URL: 'https://whop.com/checkout/plan_xVJeNwyrDef8T',
    WHOP_TOM_ANNUAL_URL: 'https://whop.com/checkout/plan_9sdgFI753ucXQ',
    SUPPORT_EMAIL: 'hello@truthofmarket.com'
  };
  window.TOM_COPY_MODE = 'LIVE_SHARP';

  function isOwnerExcluded() {
    try {
      var sp = new URLSearchParams(window.location.search || '');
      var ic = sp.get('internal_check');
      var od = sp.get('owner_device');
      var hs = window.location.protocol === 'https:' ? '; Secure' : '';
      if (ic === '0' || od === '0') {
        try { localStorage.removeItem('dc_internal_exclude'); } catch (_) {}
        document.cookie = 'dc_internal_exclude=; Max-Age=0; Path=/; SameSite=Lax' + hs;
        return false;
      }
      if (ic === '1' || od === '1' || sp.get('internal_test') === '1') {
        try { localStorage.setItem('dc_internal_exclude', '1'); } catch (_) {}
        document.cookie = 'dc_internal_exclude=1; Max-Age=31536000; Path=/; SameSite=Lax' + hs;
        return true;
      }
      if (localStorage.getItem('dc_internal_exclude') === '1') return true;
      if (/(?:^|;\s*)dc_internal_exclude=1(?:;|$)/.test(document.cookie || '')) return true;
    } catch (_) {}
    return false;
  }

  window.__tomCopyEssayLink = function (btnEl) {
    var url = (window.location && window.location.href) ? window.location.href : 'https://truthofmarket.com/insights/';
    function showDone() {
      if (!btnEl) return;
      var orig = btnEl.getAttribute('data-orig') || btnEl.textContent;
      btnEl.setAttribute('data-orig', orig);
      btnEl.textContent = 'Copied Link';
      setTimeout(function () { btnEl.textContent = orig; }, 2000);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(showDone).catch(function () {});
    } else {
      showDone();
    }
  };

  window.__tomSubmitSubstackSubscribe = function (ev, formEl, slug) {
    if (ev && typeof ev.preventDefault === 'function') ev.preventDefault();
    if (!formEl) return false;
    var input = formEl.querySelector('input[type="email"]');
    var btn = formEl.querySelector('button[type="submit"]');
    var box = formEl.closest('.substack-subscribe-box') || formEl.parentElement;
    var statusEl = box ? box.querySelector('.substack-sub-status') : null;
    var email = input ? String(input.value || '').trim() : '';
    if (!email || email.indexOf('@') === -1) {
      if (statusEl) {
        statusEl.style.display = 'block';
        statusEl.textContent = 'Please enter a valid email address.';
      }
      return false;
    }
    if (btn) btn.disabled = true;
    if (statusEl) {
      statusEl.style.display = 'block';
      statusEl.textContent = 'Subscribing...';
    }
    var pageSlug = slug || formEl.getAttribute('data-essay-slug') || window.location.pathname;
    var req = (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.registerMember === 'function')
      ? window.DreamCompanyCRM.registerMember({
          div: 'TOM',
          email: email,
          segment: 'morning_note_essay',
          lang: 'en-US',
          notes: 'insights_' + pageSlug
        })
      : fetch('https://api.truthofmarket.com/api/crm/register', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            div: 'TOM',
            email: email,
            segment: 'morning_note_essay',
            lang: 'en-US',
            notes: 'insights_' + pageSlug
          })
        }).then(function (r) {
          return r.json().catch(function () { return {}; }).then(function (d) {
            if (!r.ok && d && typeof d === 'object' && d.ok === undefined) d.ok = false;
            return d;
          });
        });

    function renderSubStatus(colorHex, textCopy) {
      if (!statusEl) return;
      statusEl.style.display = 'block';
      statusEl.style.color = colorHex;
      statusEl.textContent = '';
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
      statusEl.appendChild(sp);
      statusEl.appendChild(a);
    }

    Promise.resolve(req).then(function (res) {
      var confirmed = Boolean(res && res.ok === true && !res.queued_for_sync && !res.local_fallback);
      var wStatus = confirmed && res.welcome_status ? String(res.welcome_status).toLowerCase() : '';
      var deliveryFailed = Boolean(confirmed && (res.email_delivery_failed || wStatus === 'retry_queued' || wStatus === 'failed'));
      if (!confirmed) {
        renderSubStatus('#991B1B', 'Could not confirm signup right now. Please try again in a moment, or open the free 2-page PDF directly below.');
        return;
      }
      if (input) input.value = '';
      if (deliveryFailed) {
        renderSubStatus('#92400E', 'Your email is saved, but email delivery is temporarily delayed (auto-retry scheduled). Open the free 2-page PDF directly below.');
      } else if (wStatus === 'queued' || wStatus === 'deferred_cap') {
        renderSubStatus('#0F2C22', 'Saved. Your welcome email is being sent (allow 1-2 min) - you can also open the free 2-page PDF right now.');
      } else if (wStatus === 'sent' || wStatus === 'recently_registered' || (res.welcome_sent === true && !wStatus)) {
        renderSubStatus(
          '#065F46',
          wStatus === 'recently_registered'
            ? 'Already registered. Your risk-zone and semi-annual check-in alerts are active.'
            : 'Saved. Welcome email sent - risk-zone and semi-annual check-in alerts are active.'
        );
      } else {
        renderSubStatus('#92400E', 'Your email is saved, but email delivery is temporarily delayed (auto-retry scheduled). Open the free 2-page PDF directly below.');
      }
    }).catch(function () {
      renderSubStatus('#991B1B', 'Could not confirm signup right now. Please try again in a moment, or open the free 2-page PDF directly below.');
    }).finally(function () {
      if (btn) btn.disabled = false;
    });
    return false;
  };

  function bindAll() {
    document.querySelectorAll('.share-copy-btn').forEach(function (btn) {
      if (btn.getAttribute('data-tom-bound') === '1') return;
      btn.setAttribute('data-tom-bound', '1');
      btn.addEventListener('click', function () {
        window.__tomCopyEssayLink(btn);
      });
    });

    document.querySelectorAll('form.substack-inline-form, form.nl-form').forEach(function (form) {
      if (form.getAttribute('data-tom-bound') === '1') return;
      form.setAttribute('data-tom-bound', '1');
      form.addEventListener('submit', function (ev) {
        window.__tomSubmitSubstackSubscribe(ev, form, form.getAttribute('data-essay-slug') || form.getAttribute('data-source') || '');
      });
    });

    document.querySelectorAll('[data-tom-share]').forEach(function (btn) {
      if (btn.getAttribute('data-tom-bound') === '1') return;
      btn.setAttribute('data-tom-bound', '1');
      btn.addEventListener('click', function () {
        var mode = btn.getAttribute('data-tom-share');
        var url = window.location.href;
        if (mode === 'native' && navigator.share) {
          navigator.share({ title: document.title, url: url }).catch(function () {});
          return;
        }
        window.__tomCopyEssayLink(btn);
      });
    });

    if (!isOwnerExcluded() && !navigator.webdriver && window.location.pathname.indexOf('/insights/') === 0) {
      try {
        var sp = new URLSearchParams(window.location.search || '');
        fetch('https://api.truthofmarket.com/api/analytics/event', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            div_code: 'TOM',
            event_name: 'landing_view',
            utm_source: sp.get('utm_source') || 'seo',
            utm_medium: sp.get('utm_medium') || 'essay',
            utm_campaign: window.location.pathname.split('/').pop() || 'insights'
          })
        }).catch(function () {});
      } catch (_) {}
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindAll);
  } else {
    bindAll();
  }
})();
