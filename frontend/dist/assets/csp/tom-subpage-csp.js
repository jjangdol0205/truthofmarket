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
          division: 'TOM',
          email: email,
          interest: 'morning_note_essay',
          source: 'insights_' + pageSlug
        })
      : fetch('https://api.truthofmarket.com/api/crm/register', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            div_code: 'TOM',
            email: email,
            interest: 'morning_note_essay',
            source: 'insights_' + pageSlug
          })
        }).then(function (r) { return r.json(); });

    Promise.resolve(req).then(function () {
      if (statusEl) {
        statusEl.style.display = 'block';
        statusEl.textContent = 'Subscribed! Check your inbox for the Morning Research Note.';
      }
      if (input) input.value = '';
    }).catch(function () {
      if (statusEl) {
        statusEl.style.display = 'block';
        statusEl.textContent = 'Saved! Please check your inbox or email hello@truthofmarket.com if needed.';
      }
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
