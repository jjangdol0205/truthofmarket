/**
 * TruthOfMarket (Division 1) — Whop (@whop/checkout) Live PAYMENT_CONFIG,
 * Direct 1-Tap Whop Checkout ($19 Bundle / $9 / $12 / $29 / $199) + Email Prefill,
 * ?payment=success&provider=whop&plan=bundle19|starter|sim12|monthly|annual Return Handler,
 * CRM Helper & 70% Scroll + 15s Dwell `read_complete` Beacon.
 */
(function initTomUnifiedWhopCheckoutAndBeacon() {
  if (typeof window === "undefined" || window.__TOM_WHOP_WAITLIST_V3_LOADED__) return;
  window.__TOM_WHOP_WAITLIST_V3_LOADED__ = true;

  var WHOP_TOM_BUNDLE19_PLAN_ID = "plan_n93vvCfVDSFqs";
  var WHOP_TOM_STARTER_PLAN_ID = "plan_xIpLzFNR8SlMz";
  var WHOP_TOM_SIM12_PLAN_ID = "plan_hCBWEBBRq7WwD";
  var WHOP_TOM_MONTHLY_PLAN_ID = "plan_xVJeNwyrDef8T";
  var WHOP_TOM_ANNUAL_PLAN_ID = "plan_9sdgFI753ucXQ";
  var WHOP_TOM_MONTHLY_CH_ID = "ch_uFPUZl9jaGdNTvH";
  var WHOP_TOM_ANNUAL_CH_ID = "ch_G3EyPgGXTTahfv7";
  var WHOP_TOM_BUNDLE19_URL = "https://whop.com/checkout/plan_n93vvCfVDSFqs";
  var WHOP_TOM_STARTER_URL = "https://whop.com/checkout/plan_xIpLzFNR8SlMz";
  var WHOP_TOM_SIM12_URL = "https://whop.com/checkout/plan_hCBWEBBRq7WwD";
  var WHOP_TOM_MONTHLY_URL = "https://whop.com/checkout/plan_xVJeNwyrDef8T";
  var WHOP_TOM_ANNUAL_URL = "https://whop.com/checkout/plan_9sdgFI753ucXQ";
  var WHOP_TOM_BUNDLE19_REDIRECT = "https://truthofmarket.com/?payment=success&provider=whop&plan=bundle19";
  var WHOP_TOM_STARTER_REDIRECT = "https://truthofmarket.com/?payment=success&provider=whop&plan=starter";
  var WHOP_TOM_SIM12_REDIRECT = "https://truthofmarket.com/?payment=success&provider=whop&plan=sim12";
  var WHOP_TOM_MONTHLY_REDIRECT = "https://truthofmarket.com/?payment=success&provider=whop&plan=monthly";
  var WHOP_TOM_ANNUAL_REDIRECT = "https://truthofmarket.com/?payment=success&provider=whop&plan=annual";

  var DEFAULT_PAYMENT_CONFIG = {
    PROVIDER: "whop",
    DIVISION: "TOM",
    STORE_SLOT: "FINANCE_STORE_SLOT",
    STORE_LIVE_READY: true,
    COMPANY_ID: "biz_4ynqri19wFDIwm",
    STORE_NAME: "TruthOfMarket Research",
    WHOP_PLAN_IDS: {
      bundle19: WHOP_TOM_BUNDLE19_PLAN_ID,
      starter: WHOP_TOM_STARTER_PLAN_ID,
      sim12: WHOP_TOM_SIM12_PLAN_ID,
      monthly: WHOP_TOM_MONTHLY_PLAN_ID,
      annual: WHOP_TOM_ANNUAL_PLAN_ID,
    },
    WHOP_CHECKOUT_CONFIG_IDS: {
      monthly: WHOP_TOM_MONTHLY_CH_ID,
      annual: WHOP_TOM_ANNUAL_CH_ID,
    },
    WHOP_CHECKOUT_URLS: {
      bundle19: WHOP_TOM_BUNDLE19_URL,
      starter: WHOP_TOM_STARTER_URL,
      sim12: WHOP_TOM_SIM12_URL,
      monthly: WHOP_TOM_MONTHLY_URL,
      annual: WHOP_TOM_ANNUAL_URL,
    },
    WHOP_REDIRECT_URLS: {
      bundle19: WHOP_TOM_BUNDLE19_REDIRECT,
      starter: WHOP_TOM_STARTER_REDIRECT,
      sim12: WHOP_TOM_SIM12_REDIRECT,
      monthly: WHOP_TOM_MONTHLY_REDIRECT,
      annual: WHOP_TOM_ANNUAL_REDIRECT,
    },
    WHOP_TOM_BUNDLE19_URL: WHOP_TOM_BUNDLE19_URL,
    WHOP_TOM_STARTER_URL: WHOP_TOM_STARTER_URL,
    WHOP_TOM_SIM12_URL: WHOP_TOM_SIM12_URL,
    WHOP_TOM_MONTHLY_URL: WHOP_TOM_MONTHLY_URL,
    WHOP_TOM_ANNUAL_URL: WHOP_TOM_ANNUAL_URL,
    SUPPORT_EMAIL: "hello@truthofmarket.com",
  };

  if (!window.PAYMENT_CONFIG || typeof window.PAYMENT_CONFIG !== "object") {
    window.PAYMENT_CONFIG = DEFAULT_PAYMENT_CONFIG;
  } else {
    window.PAYMENT_CONFIG.PROVIDER = "whop";
    window.PAYMENT_CONFIG.DIVISION = "TOM";
    window.PAYMENT_CONFIG.STORE_SLOT = window.PAYMENT_CONFIG.STORE_SLOT || "FINANCE_STORE_SLOT";
    window.PAYMENT_CONFIG.STORE_LIVE_READY = true;
    window.PAYMENT_CONFIG.COMPANY_ID = "biz_4ynqri19wFDIwm";
    window.PAYMENT_CONFIG.STORE_NAME = "TruthOfMarket Research";
    window.PAYMENT_CONFIG.WHOP_PLAN_IDS = {
      bundle19: WHOP_TOM_BUNDLE19_PLAN_ID,
      starter: WHOP_TOM_STARTER_PLAN_ID,
      sim12: WHOP_TOM_SIM12_PLAN_ID,
      monthly: WHOP_TOM_MONTHLY_PLAN_ID,
      annual: WHOP_TOM_ANNUAL_PLAN_ID,
    };
    window.PAYMENT_CONFIG.WHOP_CHECKOUT_CONFIG_IDS = {
      monthly: WHOP_TOM_MONTHLY_CH_ID,
      annual: WHOP_TOM_ANNUAL_CH_ID,
    };
    window.PAYMENT_CONFIG.WHOP_CHECKOUT_URLS = {
      bundle19: WHOP_TOM_BUNDLE19_URL,
      starter: WHOP_TOM_STARTER_URL,
      sim12: WHOP_TOM_SIM12_URL,
      monthly: WHOP_TOM_MONTHLY_URL,
      annual: WHOP_TOM_ANNUAL_URL,
    };
    window.PAYMENT_CONFIG.WHOP_REDIRECT_URLS = {
      bundle19: WHOP_TOM_BUNDLE19_REDIRECT,
      starter: WHOP_TOM_STARTER_REDIRECT,
      sim12: WHOP_TOM_SIM12_REDIRECT,
      monthly: WHOP_TOM_MONTHLY_REDIRECT,
      annual: WHOP_TOM_ANNUAL_REDIRECT,
    };
    window.PAYMENT_CONFIG.WHOP_TOM_BUNDLE19_URL = WHOP_TOM_BUNDLE19_URL;
    window.PAYMENT_CONFIG.WHOP_TOM_STARTER_URL = WHOP_TOM_STARTER_URL;
    window.PAYMENT_CONFIG.WHOP_TOM_SIM12_URL = WHOP_TOM_SIM12_URL;
    window.PAYMENT_CONFIG.WHOP_TOM_MONTHLY_URL = WHOP_TOM_MONTHLY_URL;
    window.PAYMENT_CONFIG.WHOP_TOM_ANNUAL_URL = WHOP_TOM_ANNUAL_URL;
    window.PAYMENT_CONFIG.SUPPORT_EMAIL = window.PAYMENT_CONFIG.SUPPORT_EMAIL || "hello@truthofmarket.com";
  }

  window.TOM_COPY_MODE = "LIVE_SHARP";
  window.getTomCopyMode = function () {
    return "LIVE_SHARP";
  };

  function getKstDateString() {
    try {
      return new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10);
    } catch (_) {
      return "2026-11-19";
    }
  }

  window.isTomInAppWebView = function () {
    try {
      var ua = (typeof navigator !== "undefined" && navigator.userAgent) || "";
      return /Instagram|FBAN|FBAV|KAKAOTALK|Line/i.test(ua);
    } catch (_) {
      return false;
    }
  };

  function getKnownTomMemberEmail() {
    try {
      if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.getLocalMember === "function") {
        var crmRec = window.DreamCompanyCRM.getLocalMember("TOM");
        if (crmRec && crmRec.email && /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(String(crmRec.email).trim())) {
          return String(crmRec.email).trim().toLowerCase();
        }
      }
      var rawDc = localStorage.getItem("dc_member_TOM");
      if (rawDc) {
        var parsedDc = JSON.parse(rawDc);
        if (parsedDc && parsedDc.email && /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(String(parsedDc.email).trim())) {
          return String(parsedDc.email).trim().toLowerCase();
        }
      }
      var freeEmail = String(localStorage.getItem("tom_free_member_email") || localStorage.getItem("rsa_vip_email") || "").trim();
      if (/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(freeEmail)) {
        return freeEmail.toLowerCase();
      }
    } catch (_) {}
    return "";
  }

  function resolveTomWhopPlanSpec(planKey) {
    var norm = String(planKey || "").toLowerCase();
    if (norm === "bundle19" || norm === "bundle" || norm === "plan_n93vvcfvdsfqs") {
      return {
        key: "bundle19",
        planId: WHOP_TOM_BUNDLE19_PLAN_ID,
        checkoutConfigId: "",
        purchaseUrl: WHOP_TOM_BUNDLE19_URL,
        redirectUrl: WHOP_TOM_BUNDLE19_REDIRECT,
        title: "Complete Crash & Withdrawal One-Time Bundle ($19 One-Time)",
        priceLabel: "$19 one-time",
      };
    }
    if (norm === "sim12" || norm === "offline" || norm === "plan_hcbwebbrq7wwd") {
      return {
        key: "sim12",
        planId: WHOP_TOM_SIM12_PLAN_ID,
        checkoutConfigId: "",
        purchaseUrl: WHOP_TOM_SIM12_URL,
        redirectUrl: WHOP_TOM_SIM12_REDIRECT,
        title: "Offline Retirement Withdrawal Simulator ($12 One-Time)",
        priceLabel: "$12 one-time",
      };
    }
    if (norm === "starter" || norm === "low" || norm === "workbook" || norm === "plan_xiplzfnr8slmz") {
      return {
        key: "starter",
        planId: WHOP_TOM_STARTER_PLAN_ID,
        checkoutConfigId: "",
        purchaseUrl: WHOP_TOM_STARTER_URL,
        redirectUrl: WHOP_TOM_STARTER_REDIRECT,
        title: "14-Page Historical Workbook ($9 One-Time)",
        priceLabel: "$9 one-time",
      };
    }
    var isAnnual = norm === "annual" || norm === "premium" || norm === "plan_9sdgfi753ucxq";
    return isAnnual
      ? {
          key: "annual",
          planId: WHOP_TOM_ANNUAL_PLAN_ID,
          checkoutConfigId: WHOP_TOM_ANNUAL_CH_ID,
          purchaseUrl: WHOP_TOM_ANNUAL_URL,
          redirectUrl: WHOP_TOM_ANNUAL_REDIRECT,
          title: "Annual Research Pass",
          priceLabel: "$199 / year (Save 43%)",
        }
      : {
          key: "monthly",
          planId: WHOP_TOM_MONTHLY_PLAN_ID,
          checkoutConfigId: WHOP_TOM_MONTHLY_CH_ID,
          purchaseUrl: WHOP_TOM_MONTHLY_URL,
          redirectUrl: WHOP_TOM_MONTHLY_REDIRECT,
          title: "Regime Alert Insurance",
          priceLabel: "$29 / month",
        };
  }

  window.resolveTomWhopCheckoutUrl = function (planKey) {
    return resolveTomWhopPlanSpec(planKey).purchaseUrl;
  };

  function ensureWhopLoaderScript() { /* Direct Whop Checkout active — broken iframe embed removed */ }

  function postCrmRegistrationWithFallback(opts) {
    var cleanEmail = String((opts && opts.email) || "")
      .trim()
      .toLowerCase();
    var segment = String((opts && opts.segment) || "retirement_401k_ira").trim();
    var notes = String((opts && opts.notes) || "").trim();
    var lang = String((opts && opts.lang) || "en-US").trim();

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(cleanEmail)) {
      return Promise.resolve({ ok: false, error: "INVALID_EMAIL" });
    }

    if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.registerMember === "function") {
      return window.DreamCompanyCRM.registerMember({
        action: "register_member",
        div: "TOM",
        email: cleanEmail,
        nickname: "",
        segment: segment,
        lang: lang,
        notes: notes,
        message: notes,
      });
    }

    var payload = {
      action: "register_member",
      div: "TOM",
      email: cleanEmail,
      nickname: "",
      segment: segment,
      message: notes,
      notes: notes,
      lang: lang,
      website_hp: "",
      source_url: window.location && window.location.href ? window.location.href : "https://truthofmarket.com/",
      client_ts: new Date().toISOString(),
    };

    try {
      localStorage.setItem(
        "dc_member_TOM",
        JSON.stringify({
          div: "TOM",
          email: cleanEmail,
          nickname: "",
          segment: segment,
          joined_at: payload.client_ts,
        })
      );
    } catch (_) {}

    function enqueueOffline() {
      try {
        var rawQ = localStorage.getItem("dc_crm_sync_queue_v1");
        var q = rawQ ? JSON.parse(rawQ) : [];
        if (!Array.isArray(q)) q = [];
        q.push(payload);
        localStorage.setItem("dc_crm_sync_queue_v1", JSON.stringify(q.slice(-25)));
      } catch (_) {}
      return { ok: true, queued_for_sync: true, div: "TOM", email: cleanEmail, segment: segment };
    }

    return fetch("/hq-mailing-endpoint.json?v=" + Math.floor(Date.now() / 300000), { cache: "no-store" })
      .then(function (r) {
        return r.ok ? r.json() : null;
      })
      .then(function (cfg) {
        var execUrl = cfg && cfg.webapp_exec_url ? String(cfg.webapp_exec_url).trim() : "";
        if (!execUrl || execUrl.indexOf("https://script.google.com/macros/s/") !== 0) {
          return enqueueOffline();
        }
        return fetch(execUrl, {
          method: "POST",
          headers: { "Content-Type": "text/plain;charset=utf-8" },
          body: JSON.stringify(payload),
          redirect: "follow",
        })
          .then(function (res) {
            return { ok: Boolean(res && res.ok), div: "TOM", email: cleanEmail, segment: segment };
          })
          .catch(function () {
            return enqueueOffline();
          });
      })
      .catch(function () {
        return enqueueOffline();
      });
  }

  window.submitTomVipWaitlistOrManualEmail = postCrmRegistrationWithFallback;

  function buildDirectTomWhopUrl(planKey) {
    var spec = resolveTomWhopPlanSpec(planKey);
    var baseUrl = spec.purchaseUrl;
    try {
      var savedEmail = getKnownTomMemberEmail();
      if (savedEmail && typeof URL === "function") {
        var u = new URL(baseUrl);
        if (!u.searchParams.get("email")) u.searchParams.set("email", savedEmail);
        return u.toString();
      }
    } catch (_) {}
    return baseUrl;
  }

  window.openTomWhopCheckoutModal = function (planKey) {
    var norm = String(planKey || "monthly").toLowerCase();
    if (norm !== "bundle19" && norm !== "starter" && norm !== "sim12" && norm !== "annual") norm = "monthly";
    var targetUrl = buildDirectTomWhopUrl(norm);
    try {
      var win = window.open(targetUrl, "_blank", "noopener,noreferrer");
      if (!win) window.location.href = targetUrl;
    } catch (_) {
      window.location.href = targetUrl;
    }
  };
  window.openTomVipWaitlistModal = window.openTomWhopCheckoutModal;

  if (window.__TOM_PAYMENT_SYSTEM_READY__) return;
  window.__TOM_PAYMENT_SYSTEM_READY__ = true;

  ensureWhopLoaderScript();

  // 1. Unified Capture-Phase Paid Checkout Click Handler
  window.addEventListener(
    "click",
    function (e) {
      var el =
        e.target && e.target.closest
          ? e.target.closest("[data-whop-direct-tab], .whop-checkout-button, [data-whop-checkout], [data-tom-paid-plan]") ||
            e.target.closest("a, button, [role='button']")
          : null;
      if (!el) return;

      if (el.hasAttribute("data-whop-direct-tab")) {
        return;
      }

      var href = String(el.getAttribute("href") || "");
      var planAttr = String(el.getAttribute("data-tom-paid-plan") || el.getAttribute("data-whop-plan") || "").toLowerCase();
      var cls = String(el.className || "");

      var isPaidCta =
        cls.indexOf("whop-checkout-button") !== -1 ||
        el.hasAttribute("data-whop-checkout") ||
        Boolean(planAttr) ||
        href.indexOf("whop.com/checkout/plan_") !== -1 ||
        href.indexOf("#tom-vip-") === 0 ||
        href.indexOf("#tom-whop-") === 0;

      if (!isPaidCta) return;

      var txt = String(el.innerText || el.textContent || "").toLowerCase();
      var isBundle19 =
        planAttr === "bundle19" ||
        planAttr === "bundle" ||
        href.indexOf(WHOP_TOM_BUNDLE19_PLAN_ID) !== -1 ||
        /(?:^|[^0-9])\$19(?:\.00)?(?:[^0-9]|$)/.test(txt);
      var isSim12 =
        !isBundle19 &&
        (planAttr === "sim12" ||
          href.indexOf(WHOP_TOM_SIM12_PLAN_ID) !== -1 ||
          /(?:^|[^0-9])\$12(?:\.00)?(?:[^0-9]|$)/.test(txt));
      var isStarter =
        !isBundle19 &&
        !isSim12 &&
        (planAttr === "starter" ||
          planAttr === "low" ||
          planAttr === "workbook" ||
          href.indexOf(WHOP_TOM_STARTER_PLAN_ID) !== -1 ||
          href.indexOf("starter") !== -1 ||
          /(?:^|[^0-9])\$9(?:\.00)?(?:[^0-9]|$)/.test(txt));
      var isAnnual =
        !isBundle19 &&
        !isSim12 &&
        !isStarter &&
        (planAttr === "annual" ||
          planAttr === "premium" ||
          href.indexOf(WHOP_TOM_ANNUAL_PLAN_ID) !== -1 ||
          href.indexOf("annual") !== -1 ||
          txt.indexOf("199") !== -1 ||
          txt.indexOf("annual") !== -1);
      var planKey = isBundle19 ? "bundle19" : isSim12 ? "sim12" : isStarter ? "starter" : isAnnual ? "annual" : "monthly";
      var stepTag = planKey === "bundle19" ? "step2_bundle19" : planKey === "sim12" ? "step2_sim12" : planKey === "starter" ? "step2_low" : planKey === "annual" ? "step4_premium" : "step3_core";

      if (!e.__tomPaidClickTracked) {
        e.__tomPaidClickTracked = true;
        try {
          if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.trackFunnelEvent === "function") {
            window.DreamCompanyCRM.trackFunnelEvent("TOM", "checkout_click", {
              event_meta: stepTag,
            });
          } else if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.trackEvent === "function") {
            window.DreamCompanyCRM.trackEvent({
              div: "TOM",
              event_type: "checkout_click",
              funnel_step: stepTag,
              plan_tier: planKey,
            });
          }
          var kst = getKstDateString();
          fetch("https://abacus.jasoncameron.dev/hit/tom_truthofmarket/paid_click_" + kst, {
            mode: "cors",
            keepalive: true,
          }).catch(function () {});
          fetch("https://abacus.jasoncameron.dev/hit/tom_truthofmarket/paid_click_total", {
            mode: "cors",
            keepalive: true,
          }).catch(function () {});
          fetch("https://abacus.jasoncameron.dev/hit/tom_truthofmarket/paid_click", {
            mode: "cors",
            keepalive: true,
          }).catch(function () {});
        } catch (_) {}
      }

      if (e.ctrlKey || e.metaKey || e.shiftKey) {
        return;
      }

      e.preventDefault();
      e.stopPropagation();
      if (typeof e.stopImmediatePropagation === "function") {
        e.stopImmediatePropagation();
      }

      window.openTomWhopCheckoutModal(planKey);
    },
    true
  );

  // 2. Direct Whop Checkout active — embedded iframe modal removed
// 3. Handle ?payment=success&provider=whop&plan=starter|monthly|annual cleanly on return
  function applyWhopCheckoutUnlock(orderRef, planSlug) {
    var rawPlan = String(planSlug || "monthly").toLowerCase();
    var cleanPlan =
      rawPlan === "annual"
        ? "annual"
        : rawPlan === "bundle19" || rawPlan === "bundle"
          ? "bundle19"
          : rawPlan === "sim12"
            ? "sim12"
            : rawPlan === "starter"
              ? "starter"
              : "monthly";
    var cleanRef = String(orderRef || ("WHOP-PASS-2026-" + cleanPlan.toUpperCase())).trim();
    try {
      localStorage.setItem("rsa_pro_unlocked", "true");
      localStorage.setItem("rsa_token", cleanRef);
      localStorage.setItem("tom_whop_active_plan", cleanPlan);
      var kst = getKstDateString();
      if (localStorage.getItem("hq_paid_" + kst) !== "1") {
        localStorage.setItem("hq_paid_" + kst, "1");
        fetch("https://abacus.jasoncameron.dev/hit/tom_truthofmarket/paid_member_" + kst, {
          mode: "cors",
          keepalive: true,
        }).catch(function () {});
        fetch("https://abacus.jasoncameron.dev/hit/tom_truthofmarket/paid_member_total", {
          mode: "cors",
          keepalive: true,
        }).catch(function () {});
      }
    } catch (_) {}

    var planLabel =
      cleanPlan === "annual"
        ? "Annual Research Pass ($199/yr)"
        : cleanPlan === "bundle19"
          ? "Complete Crash & Withdrawal One-Time Bundle ($19 One-Time)"
          : cleanPlan === "sim12"
            ? "Offline Retirement Withdrawal Simulator ($12 One-Time)"
            : cleanPlan === "starter"
              ? "14-Page Historical Workbook ($9 One-Time)"
              : "Regime Alert Insurance ($29/mo)";

    try {
      var knownEm = getKnownTomMemberEmail();
      var savedAns = {};
      try {
        savedAns = JSON.parse(localStorage.getItem("tom_pw_stepup_answers_v1") || "{}") || {};
      } catch (_) {}
      if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.deliverPaidMagicPack === "function") {
        window.DreamCompanyCRM.deliverPaidMagicPack({
          div: "TOM",
          email: knownEm,
          plan_tier: planLabel,
          order_ref: cleanRef,
          base_url: "https://truthofmarket.com/",
          hash_anchor: "tomPaidScreen4Vault",
          profile_state: savedAns,
        });
      }
      window.dispatchEvent(new CustomEvent("tom:paid-unlocked", { detail: { orderRef: cleanRef, plan: cleanPlan } }));
    } catch (_) {}

    try {
      if (typeof document !== "undefined" && document.body && !document.getElementById("tomWhopReturnBanner")) {
        var banner = document.createElement("div");
        banner.id = "tomWhopReturnBanner";
        banner.setAttribute("role", "status");
        banner.style.cssText =
          "max-width:820px;margin:16px auto 0;padding:14px 18px;border-radius:8px;background:#ecfdf5;border:1.5px solid #059669;color:#064e3b;font-family:'Inter',sans-serif;font-size:15px;line-height:1.55;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;";
        banner.innerHTML =
          "<div><strong>Whop Checkout Confirmed &mdash; " +
          planLabel +
          " Active.</strong> Your Paid Screen 4 Vault &amp; Protected 14-Page PDF are open below (<a href='mailto:hello@truthofmarket.com?subject=TOM%207-Day%20Support%20or%20Refund' style='color:#065f46;font-weight:700;text-decoration:underline;'>1-Click Support</a>).</div>" +
          "<button type='button' id='tomDismissReturnBanner' style='padding:6px 12px;border-radius:6px;border:1px solid #059669;background:#ffffff;color:#064e3b;font-weight:700;cursor:pointer;'>Dismiss</button>";
        document.body.insertBefore(banner, document.body.firstChild);
        var dismissBtn = document.getElementById("tomDismissReturnBanner");
        if (dismissBtn) {
          dismissBtn.addEventListener("click", function () {
            if (banner.parentNode) banner.parentNode.removeChild(banner);
          });
        }
      }
    } catch (_) {}
  }

  window.unlockTomPaidScreen4 = applyWhopCheckoutUnlock;

  // 3. Handle ?payment=success&provider=whop return securely (NEVER trust bare URL params without server verification!)
  function setupWhopCheckoutSuccess() {
    try {
      var searchStr = (window.location && window.location.search) || "";
      if (searchStr.indexOf("payment=success") !== -1 || searchStr.indexOf("checkout_status=succeeded") !== -1) {
        var sp = new URLSearchParams(searchStr);
        var rawParam = String(sp.get("plan") || "monthly").toLowerCase();
        var planParam = rawParam === "annual" ? "annual" : rawParam === "starter" ? "starter" : "monthly";
        var planTitle =
          planParam === "annual"
            ? "Annual Research Pass ($199/yr)"
            : planParam === "starter"
              ? "14-Page Historical Workbook ($9 One-Time)"
              : "Monthly Research Pass ($29/mo)";
        var knownEm = sp.get("email") || sp.get("customer_email") || getKnownTomMemberEmail();
        var cid = sp.get("receipt_id") || sp.get("checkout_id") || "";

        if (knownEm && cid && window.DreamCompanyCRM && typeof window.DreamCompanyCRM.verifyEntitlement === "function") {
          window.DreamCompanyCRM.verifyEntitlement({ div: "TOM", email: knownEm, access_code: cid }).then(function (vres) {
            if (vres && vres.authorized) {
              applyWhopCheckoutUnlock(cid, planParam);
              return;
            }
            var m = document.getElementById("pwRestoreModal");
            if (m) m.classList.add("is-open");
          });
          return;
        }

        if (typeof document !== "undefined" && document.body && !document.getElementById("tomWhopReturnBanner")) {
          var banner = document.createElement("div");
          banner.id = "tomWhopReturnBanner";
          banner.setAttribute("role", "status");
          banner.style.cssText =
            "max-width:820px;margin:16px auto 0;padding:14px 18px;border-radius:8px;background:#ecfdf5;border:1.5px solid #059669;color:#064e3b;font-family:'Inter',sans-serif;font-size:15px;line-height:1.55;display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;";
          banner.innerHTML =
            "<div><strong>Thank you for your " +
            planTitle +
            " order.</strong> Check your email for your Verified Access Code (arrives within 60 seconds), or click <strong>Verify Access</strong> to unlock your Paid Vault &amp; Protected 14-Page PDF.</div>" +
            "<button type='button' id='tomOpenVerifyFromBanner' style='padding:8px 14px;border-radius:6px;border:none;background:#0F2C22;color:#ffffff;font-weight:700;cursor:pointer;'>Verify Access &rarr;</button>";
          document.body.insertBefore(banner, document.body.firstChild);
          var btn = document.getElementById("tomOpenVerifyFromBanner");
          if (btn) {
            btn.addEventListener("click", function () {
              var m = document.getElementById("pwRestoreModal");
              if (m) m.classList.add("is-open");
            });
          }
        }
      }
    } catch (_) {}
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setupWhopCheckoutSuccess);
  } else {
    setupWhopCheckoutSuccess();
  }

  // 4. Session-Scoped `read_complete` Beacon (Scroll Depth >= 70% AND Dwell Time >= 15000ms)
  (function bindReadCompleteBeacon() {
    var SESSION_KEY = "tom_read_complete_fired_v1";
    try {
      if (sessionStorage.getItem(SESSION_KEY) === "1") return;
    } catch (_) {}

    var reachedScroll70 = false;
    var reachedDwell15s = false;
    var fired = false;

    function maybeFireReadComplete() {
      if (fired || !reachedScroll70 || !reachedDwell15s) return;
      try {
        if (sessionStorage.getItem(SESSION_KEY) === "1") {
          fired = true;
          return;
        }
        sessionStorage.setItem(SESSION_KEY, "1");
      } catch (_) {}
      fired = true;
      try {
        fetch("https://abacus.jasoncameron.dev/hit/tom_truthofmarket/read_complete", {
          mode: "cors",
          keepalive: true,
        }).catch(function () {});
      } catch (_) {}
    }

    function checkScrollDepth() {
      if (reachedScroll70) return;
      try {
        var docEl = document.documentElement || document.body;
        var scrollTop =
          window.pageYOffset ||
          (docEl && docEl.scrollTop) ||
          (document.body && document.body.scrollTop) ||
          0;
        var winH = window.innerHeight || (docEl && docEl.clientHeight) || 0;
        var fullH = Math.max(
          document.body ? document.body.scrollHeight : 0,
          docEl ? docEl.scrollHeight : 0,
          document.body ? document.body.offsetHeight : 0,
          docEl ? docEl.offsetHeight : 0,
          1
        );
        if (fullH <= winH * 1.05) {
          reachedScroll70 = true;
        } else if (scrollTop > 0) {
          var viewedRatio = (scrollTop + winH) / fullH;
          var trackRatio = scrollTop / Math.max(1, fullH - winH);
          if (viewedRatio >= 0.7 || trackRatio >= 0.7) {
            reachedScroll70 = true;
          }
        }
        if (reachedScroll70) {
          maybeFireReadComplete();
        }
      } catch (_) {}
    }

    window.addEventListener("scroll", checkScrollDepth, { passive: true });
    window.addEventListener("resize", checkScrollDepth, { passive: true });
    setTimeout(function () {
      reachedDwell15s = true;
      checkScrollDepth();
      maybeFireReadComplete();
    }, 15000);
  })();
})();
