/* Dream Company Conversion UX Add-ons v20261125 (Strict CSP — Zero Inline Handlers, Zero Raw Hangul)
 * Preserves existing layout, design, auth, and checkout 100%.
 * Includes:
 *  1) Bottom Floating Pill CTA Bar (Divisions 1-5, scroll > 360, auto-hides over forms/checkout/footer/audio)
 *  2) Concrete 3-Card Deliverables Spec + Pre-Purchase FAQ (4 Qs) + Transparent 3-Line Review Policy (>=3 auto-show)
 *     - Always visible right above paid CTAs (never buried inside collapsed <details> accordions)
 *     - Also surfaced cleanly on Screen 0 opening editorial spread for immediate visitor trust
 *  3) #3 1-Second Intuitive 3-Stage Status Badges (Divisions 2 KFG, 3 GBA, 5 KFK ONLY — excluded on Div 1 TOM)
 *  4) Lightweight 1-Line Protection Ribbon inside Paid Vaults (TOM, KFG, GBA, KFK)
 */
(function initDreamCompanyUxAddons() {
  'use strict';
  if (typeof window === 'undefined' || typeof document === 'undefined') return;
  if (window.__DC_UX_ADDONS_V2__) return;
  window.__DC_UX_ADDONS_V2__ = true;

  function isInternalOrBotTraffic() {
    try {
      if (typeof window.__dcIsInternalOrBot === 'function' && window.__dcIsInternalOrBot()) return true;
      var sp = new URLSearchParams((window.location && window.location.search) || '');
      var isHttps = !!(window.location && window.location.protocol === 'https:');
      var ic = sp.get('internal_check');
      var od = sp.get('owner_device');
      if (ic === '0' || od === '0') {
        try { window.localStorage && window.localStorage.removeItem('dc_internal_exclude'); } catch (_r1) {}
        try { document.cookie = 'dc_internal_exclude=; Max-Age=0; Path=/; SameSite=Lax' + (isHttps ? '; Secure' : ''); } catch (_r2) {}
      } else if (ic === '1' || od === '1') {
        try { window.localStorage && window.localStorage.setItem('dc_internal_exclude', '1'); } catch (_w1) {}
        try { document.cookie = 'dc_internal_exclude=1; Max-Age=31536000; Path=/; SameSite=Lax' + (isHttps ? '; Secure' : ''); } catch (_w2) {}
        return true;
      }
      try { if (window.localStorage && window.localStorage.getItem('dc_internal_exclude') === '1') return true; } catch (_l1) {}
      try { if (/(?:^|;\s*)dc_internal_exclude=1(?:;|$)/.test(document.cookie || '')) return true; } catch (_c1) {}
      if (sp.get('internal_test') === '1' || sp.get('smoke_test') === '1') {
        try { window.sessionStorage && window.sessionStorage.setItem('dc_internal_test', '1'); } catch (_s1) {}
        return true;
      }
      try { if (window.sessionStorage && window.sessionStorage.getItem('dc_internal_test') === '1') return true; } catch (_s2) {}
      if (window.navigator && window.navigator.webdriver === true) return true;
      if (/HeadlessChrome|Playwright|Puppeteer|Selenium|LiveAudit|Watchdog|GitHub-Actions/i.test(String((window.navigator && window.navigator.userAgent) || ''))) return true;
    } catch (_g) {}
    return false;
  }
  isInternalOrBotTraffic();

  function detectDiv() {
    var host = String((window.location && window.location.hostname) || '').toLowerCase();
    var path = String((window.location && window.location.pathname) || '').toLowerCase();
    if (host.indexOf('kisfitglobal') !== -1 || host.indexOf('kfg-pages') !== -1) return 'KFG';
    if (host.indexOf('getbreakai') !== -1 || host.indexOf('gba-pages') !== -1) return 'GBA';
    if (host.indexOf('paradise-hero') !== -1 || host.indexOf('hero-pages') !== -1) return 'HERO';
    if (host.indexOf('kidsfit.co.kr') !== -1 || host.indexOf('kfk-pages') !== -1) return 'KFK';
    if (path.indexOf('/jp') === 0) return 'GBA';
    return 'TOM';
  }

  var DIV = detectDiv();
  var PATH = String((window.location && window.location.pathname) || '/').toLowerCase();
  var IS_MAIN =
    PATH === '/' ||
    PATH === '/index.html' ||
    PATH === '/jp' ||
    PATH === '/jp/' ||
    PATH === '/jp/index.html';

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function injectStyles() {
    if (document.getElementById('dcUxAddonsStyle')) return;
    var st = document.createElement('style');
    st.id = 'dcUxAddonsStyle';
    st.textContent =
      '.dc-pill-bar{position:fixed;left:50%;bottom:16px;transform:translateX(-50%) translateY(120px);z-index:8800;display:flex;align-items:center;justify-content:center;gap:8px;padding:7px 9px;border-radius:999px;background:rgba(15,44,34,0.96);color:#FAF7F2;box-shadow:0 2px 6px rgba(15,44,34,0.14),0 12px 32px rgba(15,44,34,0.24);border:1px solid rgba(250,247,242,0.18);transition-property:transform,opacity;transition-duration:220ms;transition-timing-function:cubic-bezier(0.22,1,0.36,1);opacity:0;pointer-events:none;max-width:calc(100vw - 20px);box-sizing:border-box;}' +
      '.dc-pill-bar.is-visible{transform:translateX(-50%) translateY(0);opacity:1;pointer-events:auto;}' +
      '.dc-pill-btn{display:inline-flex;align-items:center;justify-content:center;white-space:nowrap;min-height:44px;padding:10px 16px;border-radius:999px;font-weight:700;font-size:0.875rem;line-height:1.25;text-decoration:none;cursor:pointer;border:none;font-family:inherit;transition-property:transform,background-color,border-color,opacity;transition-duration:180ms;transition-timing-function:cubic-bezier(0.22,1,0.36,1);}' +
      '.dc-pill-btn:active{transform:scale(0.97);}' +
      '.dc-pill-primary{background:#FAF7F2;color:#0F2C22;}' +
      '.dc-pill-secondary{background:transparent;color:#ECFDF5;border:1px solid rgba(236,253,245,0.42);}' +
      '.dc-pill-bar.is-hero{left:12px;right:12px;bottom:68px;width:calc(100vw - 24px);max-width:560px;margin:0 auto;transform:translateY(120px);padding:8px;border-radius:16px;gap:8px;justify-content:space-between;}' +
      '.dc-pill-bar.is-hero.is-visible{transform:translateY(0);}' +
      '.dc-pill-bar.is-hero .dc-pill-btn{flex:1 1 0;min-width:0;font-size:20px;padding:12px 10px;min-height:56px;border-radius:10px;line-height:1.2;text-align:center;}' +
      '.dc-addon-box{background:#FFFFFF;border:1px solid rgba(15,23,42,0.1);border-radius:16px;padding:20px;margin:22px 0;color:#111827;text-align:left;box-shadow:0 1px 2px rgba(15,44,34,0.03),0 8px 24px rgba(15,44,34,0.05);}' +
      '.dc-addon-box.is-opening{margin-top:30px;background:#FFFEFC;}' +
      '.dc-addon-kicker{font-size:0.875rem;font-weight:700;letter-spacing:0.03em;color:#0F2C22;margin-bottom:6px;}' +
      '.dc-addon-title{font-size:1.125rem;font-weight:800;color:#0F2C22;margin:0 0 14px;line-height:1.4;text-wrap:balance;}' +
      '.dc-deliv-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;}' +
      '.dc-deliv-card{background:#FAF7F2;border:1px solid rgba(44,39,36,0.1);border-radius:10px;padding:14px 16px;}' +
      '.dc-deliv-num{display:inline-block;font-size:0.875rem;font-weight:700;color:#0F2C22;background:#DCFCE7;padding:3px 10px;border-radius:999px;margin-bottom:8px;font-variant-numeric:tabular-nums;}' +
      '.dc-deliv-h{font-size:1rem;font-weight:700;color:#111827;margin:0 0 6px;line-height:1.45;text-wrap:balance;}' +
      '.dc-deliv-p{font-size:0.9375rem;color:#4B5563;margin:0;line-height:1.62;text-wrap:pretty;}' +
      '.dc-faq-wrap{margin-top:18px;padding-top:16px;border-top:1px solid rgba(44,39,36,0.1);}' +
      '.dc-faq-item{border-top:1px solid rgba(44,39,36,0.08);padding:10px 0;}' +
      '.dc-faq-item:first-of-type{border-top:none;padding-top:2px;}' +
      '.dc-faq-item summary{cursor:pointer;font-weight:700;font-size:1rem;min-height:44px;color:#0F2C22;list-style:none;display:flex;justify-content:space-between;align-items:center;gap:10px;}' +
      '.dc-faq-item summary::-webkit-details-marker{display:none;}' +
      '.dc-faq-item summary::after{content:"+";font-weight:800;font-size:1.125rem;color:#0F2C22;flex-shrink:0;}' +
      '.dc-faq-item[open] summary::after{content:"-";}' +
      '.dc-faq-a{font-size:0.9375rem;color:#374151;margin:8px 0 4px;line-height:1.68;text-wrap:pretty;}' +
      '.dc-policy-box{margin-top:14px;padding:14px 16px;border-radius:10px;background:#F8FAFC;border:1px solid rgba(15,23,42,0.09);font-size:0.875rem;color:#334155;line-height:1.65;text-wrap:pretty;}' +
      '.dc-review-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin-top:12px;}' +
      '.dc-review-card{background:#FAF7F2;border:1px solid rgba(44,39,36,0.1);border-radius:10px;padding:14px;font-size:0.9375rem;color:#1F2937;line-height:1.6;}' +
      '.dc-vault-ribbon{background:#FEF3C7;border:1px solid #F59E0B;color:#78350F;border-radius:10px;padding:10px 14px;font-size:0.875rem;font-weight:700;margin-bottom:14px;display:flex;align-items:center;justify-content:center;text-align:center;}' +
      '.dc-stage3-badge{display:inline-flex;align-items:center;gap:6px;padding:7px 14px;border-radius:999px;font-size:0.875rem;font-weight:700;border:1.5px solid currentColor;margin:8px 0 6px;line-height:1.35;}' +
      '.dc-stage3-green{color:#065F46;background:#ECFDF5;}' +
      '.dc-stage3-amber{color:#92400E;background:#FFFBEB;}' +
      '.dc-stage3-terra{color:#9A3412;background:#FFF7ED;}' +
      '@media(max-width:560px){.dc-pill-bar{gap:6px;padding:6px 8px;}.dc-pill-btn{font-size:0.875rem;padding:10px 13px;min-height:44px;}.dc-pill-bar.is-hero .dc-pill-btn{font-size:20px;padding:12px 8px;min-height:56px;}.dc-addon-box{padding:16px 15px;}}' +
      '@media(prefers-reduced-motion:reduce){.dc-pill-bar,.dc-pill-btn{transition-duration:0.01ms !important;}}';
    document.head.appendChild(st);
  }

  /* =========================================================================
   * 1) Bottom Floating Pill CTA Bar (Divisions 1-5 ALL)
   * ========================================================================= */
  function mountFloatingPill() {
    if (!IS_MAIN) return;
    if (document.getElementById('dcFloatingPillBar')) return;
    var cfgMap = {
      TOM: {
        pLabel: 'SMH F&G Gauge',
        pHref: '/smh-fear-greed?utm_source=floating_pill&utm_medium=web',
        sLabel: '2p Sample PDF',
        sHref: '/assets/downloads/tom_sample_2p.pdf',
        sBlank: true
      },
      KFG: {
        pLabel: 'Free CDC Check',
        pHref: '#top',
        pScroll: true,
        sLabel: '2p Sample PDF',
        sHref: '/assets/downloads/kfg_sample_2p.pdf',
        sBlank: true
      },
      GBA: {
        pLabel: 'SMH\u6050\u6016\u6307\u6570',
        pHref: '/jp/smh-fear-greed?utm_source=floating_pill&utm_medium=web',
        sLabel: '\u7121\u65992p PDF',
        sHref: '/jp/downloads/gba_jp_sample_2p.pdf',
        sBlank: true
      },
      HERO: {
        pLabel: '\ubc31\uc6b4\ud638 \ub178\ub798 \ub4e3\uae30',
        pHref: '/stream',
        sLabel: '\uc544\uce68 \uc548\ubd80 \uaf43\uce74\ub4dc',
        sHref: '/vip',
        sBlank: false
      },
      KFK: {
        pLabel: '1\ubd84 \ubb34\ub8cc \uc9c4\ub2e8',
        pHref: '#top',
        pScroll: true,
        sLabel: '2p \uc0d8\ud50c PDF',
        sHref: '/assets/downloads/kfk_sample_2p.pdf',
        sBlank: true
      }
    };
    var cfg = cfgMap[DIV] || cfgMap.TOM;
    var bar = document.createElement('div');
    bar.id = 'dcFloatingPillBar';
    bar.className = 'dc-pill-bar' + (DIV === 'HERO' ? ' is-hero' : '');
    bar.setAttribute('role', 'region');
    bar.setAttribute('aria-label', 'Quick Action Bar');
    bar.innerHTML =
      '<a class="dc-pill-btn dc-pill-primary" id="dcPillPrimaryBtn" href="' + esc(cfg.pHref) + '">' + esc(cfg.pLabel) + '</a>' +
      '<a class="dc-pill-btn dc-pill-secondary" id="dcPillSecondaryBtn" href="' + esc(cfg.sHref) + '"' + (cfg.sBlank ? ' target="_blank" rel="noopener"' : '') + '>' + esc(cfg.sLabel) + '</a>';
    document.body.appendChild(bar);

    var pBtn = document.getElementById('dcPillPrimaryBtn');
    if (pBtn && cfg.pScroll) {
      pBtn.addEventListener('click', function (ev) {
        ev.preventDefault();
        window.scrollTo({ top: 0, behavior: 'smooth' });
        if (!isInternalOrBotTraffic() && window.DreamCompanyCRM && typeof window.DreamCompanyCRM.trackFunnelEvent === 'function') {
          window.DreamCompanyCRM.trackFunnelEvent(DIV, 'floating_cta_click');
        }
      });
    } else if (pBtn) {
      pBtn.addEventListener('click', function () {
        if (!isInternalOrBotTraffic() && window.DreamCompanyCRM && typeof window.DreamCompanyCRM.trackFunnelEvent === 'function') {
          window.DreamCompanyCRM.trackFunnelEvent(DIV, 'floating_cta_click');
        }
      });
    }

    function isAnyObstructedElementInView() {
      if (document.getElementById('dc-voc-track-a-backdrop')) return true;
      if (DIV === 'HERO' && document.getElementById('sticky-radio-player')) return true;
      var ae = document.activeElement;
      if (ae && (ae.tagName === 'INPUT' || ae.tagName === 'TEXTAREA' || ae.tagName === 'SELECT')) return true;
      // Hide floating pill whenever user is actively inside a step-up quiz, result screen, email gate, or checkout
      if (DIV !== 'HERO') {
        var activeFlowSels = [
          '#quiz-section.is-active',
          '#kfk-step-screen.is-active',
          '#kfk-results-atelier-screen.is-active',
          '#kfk-passwordless-club-box',
          '#kfk-latpeed-ebook-slot',
          '#pwScreen1',
          '#pwScreen1Jp',
          '#tom-passwordless-club-signup',
          '#gba-jp-passwordless-signup',
          '#kfg-screen-1-steps',
          '#kfg-parent-growth-club',
          '#kfg-mini-preview-box',
          '#kfg-inline-mini-result',
          '#dc-voc-track-b-card'
        ];
        for (var a = 0; a < activeFlowSels.length; a++) {
          var flowEl = document.querySelector(activeFlowSels[a]);
          if (flowEl && flowEl.offsetParent !== null) {
            var fr = flowEl.getBoundingClientRect();
            if (fr.height > 20 && fr.width > 20) return true;
          }
        }
      }
      var vh = window.innerHeight || 800;
      var sel = DIV === 'HERO'
        ? 'footer, .whop-checkout-button, [data-play-episode], [data-play-flagship-ep1], [data-play-flagship-ep2], #btn-studio-stage-play, .baek-studio-big-play-btn, #sticky-radio-player.is-playing, .senior-btn'
        : (DIV === 'TOM'
            ? 'footer, #pricing .whop-checkout-button, #pricing [data-tom-paid-plan], #pricing a[href*="whop.com/checkout"]'
            : 'footer, .whop-checkout-button, [data-tom-paid-plan], #btn-one-tap-premium-suite, #btn-one-tap-six-month-pass, a[href*="latpeed.com"], a[href*="buy.polar.sh"], a[href*="whop.com/checkout"], #sticky-radio-player.is-playing');
      var nodes = document.querySelectorAll(sel);
      var safeZone = DIV === 'HERO' ? 168 : (DIV === 'TOM' ? 60 : 88);
      for (var i = 0; i < nodes.length; i++) {
        var el = nodes[i];
        if (!el || el.offsetParent === null) continue;
        var r = el.getBoundingClientRect();
        if (r.height > 10 && r.bottom > vh - safeZone && r.top < vh) {
          return true;
        }
      }
      return false;
    }

    function updateBarVisibility() {
      var y = window.pageYOffset || document.documentElement.scrollTop || 0;
      var threshold = DIV === 'TOM' ? 320 : 360;
      var show = y >= threshold && !isAnyObstructedElementInView();
      bar.classList.toggle('is-visible', show);
    }

    window.addEventListener('scroll', updateBarVisibility, { passive: true });
    window.addEventListener('resize', updateBarVisibility, { passive: true });
    document.addEventListener('focusin', updateBarVisibility, true);
    document.addEventListener('focusout', updateBarVisibility, true);
    document.addEventListener('click', function () { setTimeout(updateBarVisibility, 120); }, true);
    setTimeout(updateBarVisibility, 700);
  }

  /* =========================================================================
   * 2) Copy Table (Zero AI Clichés, Zero Forbidden Polar/Whop/KFK Terms)
   * ========================================================================= */
  var COPY = {
    TOM: {
      delivKicker: 'WHAT YOU RECEIVE IMMEDIATELY',
      delivTitle: '3 Concrete Reference Deliverables Included',
      deliv: [
        { n: '01', h: '14-Page 2000-2025 Crisis Workbook PDF', p: 'Verified historical drawdowns and recovery months across Dot-Com, 2008, and 2022 for SMH x XLV + SGOV.' },
        { n: '02', h: 'Self-Serve Custom Dollar Worksheet', p: 'Printable allocation sheet scaled to your chosen household dollar band and 24-month Treasury reserve.' },
        { n: '03', h: '401(k) / IRA Tax-Location Study Table', p: 'Plain-English educational reference comparing taxable and tax-deferred account placement (non-advisory).' }
      ],
      faqKicker: 'BEFORE YOU DECIDE',
      faqTitle: 'Quick Answers Before Continuing',
      faqs: [
        { q: 'Can I inspect the actual data quality before paying?', a: 'Yes. Open our free 2-page 2000-2025 Sample PDF right now with zero email wall or card required.' },
        { q: 'Is this investment advice or trade timing signals?', a: 'No. Truth of Market is strictly an independent educational research publisher presenting public historical ETF statistics.' },
        { q: 'How fast do I receive my PDF after checkout?', a: 'Right after Whop checkout, plus an automatic backup email with your verified 6-digit OTP restore access.' },
        { q: 'What is the refund and cancellation policy?', a: '7-day full refund if unopened/undownloaded; 100% refund for any file or billing issue; optional recurring passes cancel anytime in 1 click.' }
      ],
      policyTitle: 'Verified Reader Review Policy (Zero Fake or Incentivized Reviews)',
      policyLines: [
        '1. Only verified paying members who authenticated their purchase can leave 1 voluntary reflection.',
        '2. Zero beta giveaways, zero sponsored posts, and zero paid or edited testimonials.',
        '3. Verified reflections appear automatically once 3 or more genuine member notes accumulate.'
      ],
      vaultRibbon: 'Personal & Household Use Only · Unauthorized Redistribution or Public Sharing Prohibited'
    },
    KFG: {
      delivKicker: 'CONCRETE PARENT DELIVERABLES',
      delivTitle: '3 Printable Reference Artifacts You Hold in Hand',
      deliv: [
        { n: '01', h: '4-Page Personalized US CDC Reference PDF', p: 'Time-adjusted bone-age math, US ft/in and lbs growth curves, and estimated adult height band.' },
        { n: '02', h: '30-Day Printable Refrigerator Checklist', p: 'Calm bedtime, dinner protein, and posture habits designed for busy weeknights — zero supplement ads.' },
        { n: '03', h: 'Pediatrician Visit Prep Sheet & Sibling Archive', p: 'Structured checkup questions plus up to 4 sibling profiles and monthly velocity tracking (Pass/Suite).' }
      ],
      faqKicker: 'PARENT PEACE-OF-MIND FAQ',
      faqTitle: 'Questions Parents Ask Before Continuing',
      faqs: [
        { q: 'Can I preview the report before paying?', a: 'Yes. Open our free 2-page US CDC Sample PDF immediately — zero email wall, zero supplement pitches.' },
        { q: 'Is this medical advice or a doctor replacement?', a: 'No. KISFIT Studio is a 100% automated, non-medical educational reference tool for adult parents (18+) built on public US CDC 2000 tables.' },
        { q: 'Does one Pass cover multiple children?', a: 'Yes. Both the 6-Month Pass ($19.99) and 12-Month Suite ($49) support up to 4 siblings under one family account.' },
        { q: 'What is your refund policy?', a: '7-day full refund if unopened/undownloaded; 100% refund for any file error or duplicate charge; zero recurring auto-billing on one-time passes.' }
      ],
      policyTitle: 'Verified Parent Review Policy (Zero Sponsored or Beta Reviews)',
      policyLines: [
        '1. Only verified Polar.sh buyers who authenticated their pass can leave 1 voluntary reflection.',
        '2. Zero beta testers, zero affiliate sponsorships, and zero fabricated reviews.',
        '3. Public parent reflections display automatically once 3+ genuine verified notes are recorded.'
      ],
      vaultRibbon: 'Family & Household Use Only · Unauthorized Redistribution or Sharing Prohibited'
    },
    GBA: {
      delivKicker: 'お手元に届く3つの実物資料',
      delivTitle: 'ご購入前に確認できる3つの具体的な成果物',
      deliv: [
        { n: '01', h: '12p 新NISA・過去25年統計ワークブックPDF', p: '2000〜2025年（ITバブル・リーマン・2022年）のSMH×XLV＋個人向け国債の客観的比較データ。' },
        { n: '02', h: '円建てセルフサービス自動計算シート', p: '成長投資枠1,200万円上限・つみたて枠600万円・特定口座の整理表をご自身の資産額で印刷保存。' },
        { n: '03', h: '楽天・SBI証券 指値注文ステップ図解', p: '50〜70代の方でも落ち着いて確認できる口座設定・指値確認手順の教育ガイド（売買推奨なし）。' }
      ],
      faqKicker: 'ご購入前のよくあるご質問',
      faqTitle: '迷いを解消するための4つの確認事項',
      faqs: [
        { q: '購入前に中身を確認できますか？', a: 'はい。メール登録不要で「無料2pサンプルPDF」を今すぐご覧いただけます。' },
        { q: '個別銘柄の売買指示や投資助言は含まれますか？', a: '一切含まれません。公開ETFの過去統計と金融庁の新NISA制度枠を整理した独立系教育出版資料です。' },
        { q: '¥1,480の買い切り版は自動更新されますか？', a: 'いいえ、1回限りの買い切りで自動更新はありません。月額・年間パスもいつでも1クリックで解約できます。' },
        { q: '返金ポリシーはどうなっていますか？', a: '未閲覧・未ダウンロード時は決済後7日以内全額返金、ファイル不具合や重複決済時は100%返金いたします。' }
      ],
      policyTitle: '認証会員ご感想の公開ポリシー（サクラ・広告レビュー0件）',
      policyLines: [
        '1. 実際に決済・認証を完了された会員様のみ1回に限り任意でご感想を投稿できます。',
        '2. 体験団募集・報酬付きレビュー・やらせ投稿は一切行っておりません。',
        '3. 実際の認証会員様のご感想が3件以上集まり次第、この欄に自動で公開されます。'
      ],
      vaultRibbon: 'ご本人・ご家族専用資料 ／ 無断転載・第三者への配布・共有禁止'
    },
    KFK: {
      delivKicker: '\uc190\uc5d0 \ubc14\ub85c \uc950\ub294 \uc2e4\ubb3c \uacb0\uacfc\ubb3c 3\uc885',
      delivTitle: '\uacb0\uc81c \uc804 \ud655\uc778\ud558\ub294 3\uac00\uc9c0 \uad6c\uccb4\uc801 \uc0b0\ucd9c\ubb3c',
      deliv: [
        { n: '01', h: '\uc544\uc774 \uc774\ub984·\ubf08\ub098\uc774 \uc2dc\ucc28(Δt) \ubc18\uc601 4p \ub9de\ucda4 PDF', p: '\uc9c8\ubcd1\uad00\ub9ac\uccad(KDCA 2017) \uacf5\uc2dd \uc131\uc7a5\ub3c4\ud45c \uae30\uc900\uc73c\ub85c \ubcf4\uc815\ud55c \uc608\uc0c1\ud0a4·\uc131\uc7a5 \ubcd1\ubaa9 \uc815\ub9ac \ubcf4\uace0\uc11c.' },
        { n: '02', h: '\uc18c\uc544\uacfc \ubc29\ubb38 \uc9c8\ubb38\uc9c0 + 30\uc77c \ub0c9\uc7a5\uace0 \uc2e4\ucc9c \ub2ec\ub825', p: '\uc9c4\ub8cc\uc2e4\uc5d0\uc11c \ubc14\ub85c \ubb3c\uc5b4\ubcfc \ud575\uc2ec \uc9c8\ubb38\uacfc \ubc24 9\uc2dc \ubc18 \uc218\uba74·\ub2e8\ubc31\uc9c8 \uc2b5\uad00 \uccb4\ud06c\ud45c\ub97c \uc778\uc1c4\uc6a9\uc73c\ub85c \uc81c\uacf5.' },
        { n: '03', h: '\uace8\ub4e0\ud0c0\uc784 \ub9c8\uc2a4\ud130\ubd81 PDF & 6~12\uac1c\uc6d4 \ud2b8\ub798\ucee4', p: '17p/20p \uc2e4\uc804 \uac00\uc774\ub4dc\uc640 \ub9e4\uc6d4 30\ucd08 \uc131\uc7a5\uc18d\ub3c4(cm/\ub144) \uc790\ub3d9 \ud310\ub3c5(\ucd5c\ub300 4\uba85 \ud615\uc81c\uc790\ub9e4 \uc9c0\uc6d0).' }
      ],
      faqKicker: '\uacb0\uc81c \uc804 \ub9c8\uc9c0\ub9c9 \uc758\uc2ec \ud574\uc18c FAQ',
      faqTitle: '\ubd80\ubaa8\ub2d8\uc774 \uac00\uc7a5 \ub9ce\uc774 \ubb3c\uc5b4\ubcf4\uc2dc\ub294 4\uac00\uc9c0',
      faqs: [
        { q: '\uacb0\uc81c \uc804\uc5d0 \uc2e4\uc81c PDF \ud488\uc9c8\uc744 \ubbf8\ub9ac \ubcfc \uc218 \uc788\ub098\uc694?', a: '\ub124. \ud68c\uc6d0\uac00\uc785\uc774\ub098 \uc774\uba54\uc77c \uc785\ub825 \uc5c6\uc774 \ubc14\ub85c \uc0c1\ub2e8·\uacb0\uacfc \ud654\uba74\uc758 2p \ubb34\ub8cc \uc0d8\ud50c PDF\ub97c \uc5f4\uc5b4 \ubcf4\uc2e4 \uc218 \uc788\uc2b5\ub2c8\ub2e4.' },
        { q: '\uc601\uc591\uc81c \uad11\uace0\ub098 \uc0c1\uc5c5\uc131 \uc81c\ud734 \ucd94\ucc9c\uc774 \ub4e4\uc5b4 \uc788\ub098\uc694?', a: '\ub2e8 1\uac74\ub3c4 \uc5c6\uc2b5\ub2c8\ub2e4. \ud0a4\uc988\ud54f\uc740 \uc9c8\ubcd1\uad00\ub9ac\uccad \uacf5\uacf5 \ub370\uc774\ud130 \uae30\ubc18 \uc21c\uc218 \uc720\ub8cc \ub9ac\ud3ec\ud2b8 \ud50c\ub7ab\ud3fc\uc73c\ub85c \uc0c1\uc5c5\uc131 \uc81c\ud734\ub97c \uc804\uba74 \ubc30\uc81c\ud569\ub2c8\ub2e4.' },
        { q: '\ub798\ud53c\ub4dc \uacb0\uc81c \ud6c4 \ub9de\ucda4 PDF\ub294 \uc5b4\ub5bb\uac8c \ubc1b\ub098\uc694?', a: '\ub798\ud53c\ub4dc \uacb0\uc81c \uc9c1\ud6c4 kidsfit.co.kr\ub85c \ub3cc\uc544\uc640 \uacb0\uc81c \uc774\uba54\uc77c\uacfc 6\uc790\ub9ac \uc778\uc99d\ucf54\ub4dc(\ub610\ub294 \uc8fc\ubb38\ucf54\ub4dc)\ub97c \uc785\ub825\ud558\uba74 \uc989\uc2dc \ubc1c\uae09\ub429\ub2c8\ub2e4.' },
        { q: '\ud658\ubd88 \uae30\uc900\uc774 \uad81\uae08\ud569\ub2c8\ub2e4.', a: '\ubbf8\uc5f4\ub78c·\ubbf8\ub2e4\uc6b4\ub85c\ub4dc \uc2dc \uacb0\uc81c \ud6c4 7\uc77c \uc774\ub0b4 \uc804\uc561 \ud658\ubd88\ub418\uba70, \ud30c\uc77c \uc624\ub958·\uc911\ubcf5 \uacb0\uc81c \uc2dc 100% \uc2e0\uc18d \ud658\ubd88\ud574 \ub4dc\ub9bd\ub2c8\ub2e4.' }
      ],
      policyTitle: '\ud22c\uba85 \ud6c4\uae30 \uac80\uc99d \uc815\ucc45 (\uccb4\ud5d8\ub2e8·\uad11\uace0 \ud6c4\uae30 0\uac74)',
      policyLines: [
        '1. \uc2e4\uc81c \uacb0\uc81c·\uc778\uc99d \uc644\ub8cc \uace0\uac1d\ub9cc 1\ud68c \uc790\ubc1c\uc801\uc73c\ub85c \uc791\uc131\ud560 \uc218 \uc788\uc2b5\ub2c8\ub2e4.',
        '2. \uccb4\ud5d8\ub2e8 \ubaa8\uc9d1·\ud560\uc778 \uc870\uac74\ubd80 \ud6c4\uae30·\ub300\ud589 \uc791\uc131 \ud6c4\uae30\ub294 0\uac74\uc785\ub2c8\ub2e4.',
        '3. \uc2e4\uc81c \uc778\uc99d \ubd80\ubaa8\ub2d8 \uc18c\uac10\uc774 3\uac74 \uc774\uc0c1 \ubaa8\uc774\uba74 \uc774 \uc601\uc5ed\uc5d0 \uc790\ub3d9 \uacf5\uac1c\ub429\ub2c8\ub2e4.'
      ],
      vaultRibbon: '1\uc778·\uac00\uc871 \uc804\uc6a9 \uc790\ub8cc · \ubb34\ub2e8 \ubc30\ud3ec \ubc0f \uc81c3\uc790 \uacf5\uc720 \uae08\uc9c0'
    }
  };

  function buildDeliverablesAndFaqEl(c, id, extraClass) {
    var wrap = document.createElement('section');
    wrap.id = id;
    wrap.className = 'dc-addon-box' + (extraClass ? (' ' + extraClass) : '');
    wrap.setAttribute('aria-label', 'Deliverables and FAQ');

    var delivHtml =
      '<div class="dc-addon-kicker">' + esc(c.delivKicker) + '</div>' +
      '<h3 class="dc-addon-title">' + esc(c.delivTitle) + '</h3>' +
      '<div class="dc-deliv-grid">' +
      c.deliv.map(function (d) {
        return (
          '<div class="dc-deliv-card">' +
          '<span class="dc-deliv-num">' + esc(d.n) + '</span>' +
          '<h4 class="dc-deliv-h">' + esc(d.h) + '</h4>' +
          '<p class="dc-deliv-p">' + esc(d.p) + '</p>' +
          '</div>'
        );
      }).join('') +
      '</div>';

    var faqHtml =
      '<div class="dc-faq-wrap">' +
      '<div class="dc-addon-kicker">' + esc(c.faqKicker) + '</div>' +
      '<h3 class="dc-addon-title">' + esc(c.faqTitle) + '</h3>' +
      c.faqs.map(function (f) {
        return (
          '<details class="dc-faq-item"><summary>' + esc(f.q) + '</summary>' +
          '<p class="dc-faq-a">' + esc(f.a) + '</p></details>'
        );
      }).join('') +
      '</div>';

    var policyHtml =
      '<div class="dc-policy-box">' +
      '<strong>' + esc(c.policyTitle) + '</strong><br>' +
      c.policyLines.map(esc).join('<br>') +
      '<div class="dc-verified-reviews-mount" style="display:none;margin-top:10px;"></div>' +
      '</div>';

    wrap.innerHTML = delivHtml + faqHtml + policyHtml;

    var details = wrap.querySelectorAll('details');
    for (var i = 0; i < details.length; i++) {
      details[i].addEventListener('toggle', function () {
        if (this.open && !isInternalOrBotTraffic() && window.DreamCompanyCRM && typeof window.DreamCompanyCRM.trackFunnelEvent === 'function') {
          window.DreamCompanyCRM.trackFunnelEvent(DIV, 'faq_open');
        }
      });
    }
    return wrap;
  }

  var __reviewsFetched = false;
  var __cachedReviewsRes = null;

  function applyReviewsToMounts(res) {
    var mounts = document.querySelectorAll('.dc-verified-reviews-mount');
    for (var i = 0; i < mounts.length; i++) {
      var mount = mounts[i];
      if (!res || !res.visible || !Array.isArray(res.reviews) || res.reviews.length < 3) {
        mount.style.display = 'none';
        continue;
      }
      mount.style.display = 'block';
      mount.innerHTML =
        '<div class="dc-review-grid">' +
        res.reviews.slice(0, 6).map(function (rv) {
          return (
            '<div class="dc-review-card">' +
            '<div style="font-weight:700;color:#0F2C22;margin-bottom:4px;">&#10003; ' + esc(rv.display_name || 'Verified') + '</div>' +
            '<div>&ldquo;' + esc(rv.comment || '') + '&rdquo;</div>' +
            '</div>'
          );
        }).join('') +
        '</div>';
    }
  }

  function hydrateVerifiedReviews() {
    if (__reviewsFetched) {
      applyReviewsToMounts(__cachedReviewsRes);
      return;
    }
    if (!window.DreamCompanyCRM || typeof window.DreamCompanyCRM.fetchVerifiedReviews !== 'function') return;
    __reviewsFetched = true;
    window.DreamCompanyCRM.fetchVerifiedReviews(DIV).then(function (res) {
      __cachedReviewsRes = res;
      applyReviewsToMounts(res);
    }).catch(function () {});
  }

  function mountDiv1235Addons() {
    if (DIV === 'HERO' || !IS_MAIN) return;
    var c = COPY[DIV];
    if (!c) return;

    // A) Always-visible Deliverables + FAQ + Review Policy directly above Paid CTAs (NEVER inside collapsed <details>)
    function tryAttachPreCheckout() {
      if (document.getElementById('dcPreCheckoutAddons')) return true;
      var anchorSelectors = {
        TOM: ['#pricing .pw-tier-grid', '.pw-tier-grid'],
        KFG: ['#kfg-proactive-growth-edge .kfg-tier-grid', '.kfg-tier-grid'],
        GBA: ['#pricing .pw-tier-grid', '.pw-tier-grid'],
        KFK: ['#kfk-latpeed-ebook-slot .pass-grid-2col', '.pass-grid-2col']
      };
      var list = anchorSelectors[DIV] || [];
      for (var i = 0; i < list.length; i++) {
        var target = document.querySelector(list[i]);
        if (target && target.parentNode && !target.closest('details')) {
          var box = buildDeliverablesAndFaqEl(c, 'dcPreCheckoutAddons', '');
          target.parentNode.insertBefore(box, target);
          hydrateVerifiedReviews();
          return true;
        }
      }
      return false;
    }

    // B) Opening Screen 0 Deliverables + FAQ + Review Policy so fresh visitors immediately verify concrete value
    function tryAttachOpeningTrust() {
      if (document.getElementById('dcOpeningTrustAddons')) return true;
      var openingSelectors = {
        TOM: '#pwScreen0',
        KFG: '#kfg-screen-0-letter',
        GBA: '#pwScreen0Jp',
        KFK: '#kfk-peer-growth-editorial'
      };
      var hostEl = document.querySelector(openingSelectors[DIV]);
      if (hostEl) {
        var box = buildDeliverablesAndFaqEl(c, 'dcOpeningTrustAddons', 'is-opening');
        hostEl.appendChild(box);
        hydrateVerifiedReviews();
        return true;
      }
      return false;
    }

    // C) Lightweight 1-Line Protection Ribbon inside Paid Vault (EXACT live IDs!)
    function tryAttachVaultRibbon() {
      var vaultSelectors = {
        TOM: ['#tomPaidScreen4Vault'],
        KFG: ['#kfg-screen-3-unlocked-dossier', '#kfg-unlocked-dossier-content'],
        GBA: ['#gbaPaidScreen4VaultJp'],
        KFK: ['#kfk-full-unlocked-report']
      };
      var list = vaultSelectors[DIV] || [];
      for (var i = 0; i < list.length; i++) {
        var v = document.querySelector(list[i]);
        if (!v) continue;
        if (!v.querySelector('.dc-vault-ribbon')) {
          var rib = document.createElement('div');
          rib.className = 'dc-vault-ribbon';
          rib.textContent = c.vaultRibbon;
          v.insertBefore(rib, v.firstChild);
        }
        break;
      }
    }

    // D) #3 1-Second Intuitive 3-Stage Status Badges (KFG, GBA, KFK ONLY — strictly excluded on TOM!)
    function tryAttachStage3Badge() {
      if (DIV === 'TOM') return;

      if (DIV === 'KFG') {
        var partialWrap = document.getElementById('kfg-partial-baseline-summary');
        if (!partialWrap || String(partialWrap.textContent || '').trim().length < 20) return;
        var pctEl =
          document.getElementById('kfg-res-percentile') ||
          partialWrap.querySelector('[data-kfg-percentile]') ||
          partialWrap.querySelector('.kfg-baseline-metrics .kfg-metric-tile:nth-child(2) .kfg-metric-value');
        var rawAttr = pctEl && pctEl.getAttribute ? pctEl.getAttribute('data-kfg-percentile') : '';
        var rawTxt = rawAttr || (pctEl ? String(pctEl.textContent || '') : String(partialWrap.textContent || ''));
        var m = rawTxt.match(/(\d+(?:\.\d+)?)/);
        var pct = m ? parseFloat(m[1]) : 50;
        var cls = pct >= 40 ? 'dc-stage3-green' : pct >= 18 ? 'dc-stage3-amber' : 'dc-stage3-terra';
        var label =
          pct >= 40
            ? 'Steady Growth Track (US CDC Guide)'
            : pct >= 18
              ? 'Sleep & Routine Tune-Up Zone'
              : 'Pediatrician Visit Prep Recommended';
        var b = document.getElementById('dcKfgStage3Badge');
        if (!b) {
          b = document.createElement('div');
          b.id = 'dcKfgStage3Badge';
          var h3 = partialWrap.querySelector('h3');
          if (h3 && h3.parentNode) h3.parentNode.insertBefore(b, h3.nextSibling);
          else partialWrap.insertBefore(b, partialWrap.firstChild);
        }
        b.className = 'dc-stage3-badge ' + cls;
        b.textContent = label;
      } else if (DIV === 'KFK') {
        var kPctEl = document.getElementById('result-free-percentile') || document.getElementById('kfk-res-percentile');
        var kCard = document.getElementById('kfk-free-summary-card');
        if (!kPctEl || !kCard) return;
        var kTxt = String(kPctEl.textContent || '');
        var km = kTxt.match(/(\d+(?:\.\d+)?)/);
        var kPct = km ? parseFloat(km[1]) : 50;
        var kCls = kPct >= 40 ? 'dc-stage3-green' : kPct >= 18 ? 'dc-stage3-amber' : 'dc-stage3-terra';
        var kLabel =
          kPct >= 40
            ? '\uc548\uc2ec \uc21c\ud56d \uad6c\uac04'
            : kPct >= 18
              ? '\ubc24 9\uc2dc \ubc18 \uc218\uba74·\uc601\uc591 \ubcf4\uac15 \uad6c\uac04'
              : '\uc18c\uc544\uacfc \ubc29\ubb38 \uc9c8\ubb38\uc9c0 \uc9c0\ucc38 \uad8c\uc7a5 \uad6c\uac04';
        var kb = document.getElementById('dcKfkStage3Badge');
        if (!kb) {
          kb = document.createElement('div');
          kb.id = 'dcKfkStage3Badge';
          var kh2 = document.getElementById('result-child-headline') || kCard.querySelector('h2');
          if (kh2 && kh2.parentNode) kh2.parentNode.insertBefore(kb, kh2.nextSibling);
          else kPctEl.parentNode.appendChild(kb);
        }
        kb.className = 'dc-stage3-badge ' + kCls;
        kb.textContent = kLabel;
      } else if (DIV === 'GBA') {
        var gRes = document.getElementById('pwFreeBaselineSummaryJp') || document.getElementById('gbaMorningClubJp');
        if (!gRes) return;
        var scaleVal = 1800;
        try {
          var saved = JSON.parse(localStorage.getItem('gba_jp_stepup_answers_v1') || '{}');
          if (saved && saved.scale) scaleVal = Number(saved.scale) || 1800;
        } catch (_) {}
        var profEl = document.getElementById('pwProfileSummaryJp');
        if (profEl) {
          var pm = String(profEl.textContent || '').replace(/,/g, '').match(/(\d+)\s*万円/);
          if (pm) scaleVal = Number(pm[1]) || scaleVal;
        }
        var gCls = scaleVal <= 1200 ? 'dc-stage3-green' : scaleVal <= 1800 ? 'dc-stage3-amber' : 'dc-stage3-terra';
        var gLabel =
          scaleVal <= 1200
            ? '新NISA 1,800万円非課税枠 最適配分'
            : scaleVal <= 1800
              ? '米国配当10%源泉徴収 認知推奨'
              : '成長投資枠1,200万円超過分 特定口座分離必須';
        var gb = document.getElementById('dcGbaStage3Badge');
        if (!gb) {
          gb = document.createElement('div');
          gb.id = 'dcGbaStage3Badge';
          var hTarget = document.getElementById('pwUnlockedRatioHeadlineJp') || gRes.querySelector('h2');
          if (hTarget && hTarget.parentNode) {
            hTarget.parentNode.insertBefore(gb, hTarget.nextSibling);
          } else {
            gRes.insertBefore(gb, gRes.firstChild);
          }
        }
        gb.className = 'dc-stage3-badge ' + gCls;
        gb.textContent = gLabel;
      }
    }

    function runAll() {
      tryAttachOpeningTrust();
      tryAttachPreCheckout();
      tryAttachVaultRibbon();
      tryAttachStage3Badge();
      mountOneTouchShareCard();
    }

    runAll();
    var timer = null;
    var obs = new MutationObserver(function () {
      if (timer) return;
      timer = setTimeout(function () {
        timer = null;
        runAll();
      }, 180);
    });
    obs.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'class'] });
  }



  /* =========================================================================
   * 5) Universal Result-Screen Top 1-Touch Share OG Card (?ref= + strip owner flags + share_click)
   * ========================================================================= */
  function buildCleanShareUrl(rawUrl, extraParams) {
    try {
      var base = String(rawUrl || (window.location ? (window.location.origin + window.location.pathname) : '')).trim();
      var u = new URL(base);
      ['internal_check', 'owner_device', 'internal_test', 'smoke_test', 'nocache', 'utm_source', 'utm_medium', 'utm_campaign'].forEach(function (k) {
        u.searchParams.delete(k);
      });
      if (extraParams && typeof extraParams === 'object') {
        Object.keys(extraParams).forEach(function (k) {
          if (extraParams[k] !== undefined && extraParams[k] !== null && extraParams[k] !== '') {
            u.searchParams.set(k, String(extraParams[k]));
          }
        });
      }
      var vid = '';
      try {
        if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.getOrCreateVisitorProfile === 'function') {
          vid = window.DreamCompanyCRM.getOrCreateVisitorProfile().visitor_id || '';
        } else {
          vid = window.localStorage.getItem('dc_visitor_id') || '';
          if (!vid) {
            vid = 'v_' + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
            window.localStorage.setItem('dc_visitor_id', vid);
          }
        }
      } catch (_v) {}
      var shortRef = String(vid || '').replace(/[^a-zA-Z0-9]/g, '').slice(-8);
      if (shortRef) u.searchParams.set('ref', shortRef);
      return u.toString();
    } catch (_e) {
      return String(rawUrl || '');
    }
  }
  window.__dcBuildCleanShareUrl = buildCleanShareUrl;

  function mountOneTouchShareCard() {
    if (document.getElementById('dcOneTouchShareCard')) return;
    if (document.getElementById('dcSeasonalToolApp') || document.getElementById('dcWinterCardsApp')) return;

    var SHARE_CFG = {
      TOM: {
        anchors: ['#pwScreen3', '#smhFgApp .fg-hero-card'],
        title: 'Share This Check with Family',
        sub: 'Send a clean link to your spouse or a friend (no signup needed).',
        btn: 'Share with Family',
        copied: 'Link copied. Paste it into a text or email anytime.',
        url: 'https://truthofmarket.com/smh-fear-greed',
        shareTitle: 'Truth of Market — 1-Minute Retirement Crash Check',
        shareText: 'Found a simple 1-minute retirement crash check — thought you might like seeing how our numbers hold up.'
      },
      KFG: {
        anchors: ['#kfg-screen-3-result', '#kfg-result-screen', '#kfg-partial-baseline-summary'],
        title: 'Send to Your Partner',
        sub: 'Share this quick US CDC height check link with your partner or family.',
        btn: 'Share with Partner',
        copied: 'Link copied. Ready to paste in a text.',
        url: 'https://kisfitglobal.com/',
        shareTitle: "KISFIT — Check Your Child's Growth Curve in 1 Minute",
        shareText: "Just checked our child's height curve on this free 1-minute CDC chart — thought we could look at it together."
      },
      GBA: {
        anchors: ['#pwFreeBaselineSummaryJp', '#smhFgApp .fg-hero-card', '#gbaMorningClubJp'],
        title: '\u3054\u5bb6\u65cf\u3084\u3054\u53cb\u4eba\u306b\u5171\u6709\u3059\u308b',
        sub: 'LINE\u3084\u30e1\u30fc\u30eb\u3067\u305d\u306e\u307e\u307e\u9001\u308c\u307e\u3059\uff08\u767b\u9332\u4e0d\u8981\uff09\u3002',
        btn: '\u30ea\u30f3\u30af\u3092\u5171\u6709\u3059\u308b',
        copied: '\u30ea\u30f3\u30af\u3092\u30b3\u30d4\u30fc\u3057\u307e\u3057\u305f\u3002LINE\u3084\u30e1\u30fc\u30eb\u306b\u305d\u306e\u307e\u307e\u8cbc\u308c\u307e\u3059\u3002',
        url: 'https://getbreakai.com/jp/smh-fear-greed',
        shareTitle: 'GetBreakAI\uff5c\u65b0NISA\u30fb\u8001\u5f8c\u8cc7\u91d1\u306e\u66b4\u843d\u8010\u6027\u30921\u5206\u3067\u7121\u6599\u78ba\u8a8d',
        shareText: '\u65b0NISA\u306e\u66b4\u843d\u30b7\u30df\u30e5\u30ec\u30fc\u30b7\u30e7\u30f3\u30011\u5206\u3067\u7121\u6599\u3067\u898b\u3089\u308c\u305f\u304b\u3089\u5171\u6709\u3059\u308b\u306d\u3002\u6642\u9593\u3042\u308b\u3068\u304d\u306b\u898b\u3066\u307f\u3066\u3002'
      },
      HERO: {
        anchors: ['#hero-radio-section', '#main-content .highlight-card', '#main-content'],
        title: '\uac00\uc871\u00b7\uc9c0\uc778\uc5d0\uac8c \ub178\ub798\uc640 \uaf43\uce74\ub4dc \ubcf4\ub0b4\uae30',
        sub: '\ubc1b\uc73c\uc2dc\ub294 \ubd84\uc774 \ub204\ub974\uba74 \uaca8\uc6b8 \uc548\ubd80 \uaf43\uce74\ub4dc\uc640 \ubc31\uc6b4\ud638 \ub178\ub798\uac00 \ubc14\ub85c \uc5f4\ub9bd\ub2c8\ub2e4.',
        btn: '\uce74\ud1a1\u00b7\ubb38\uc790\ub85c \uc548\ubd80 \uaf43\uce74\ub4dc \ubcf4\ub0b4\uae30',
        copied: '\uc8fc\uc18c\uac00 \ubcf5\uc0ac\ub418\uc5c8\uc2b5\ub2c8\ub2e4. \uce74\uce74\uc624\ud1a1\uc774\ub098 \ubb38\uc790\uc5d0 \ubd99\uc5ec\ub123\uc5b4 \ubcf4\ub0b4\ubcf4\uc138\uc694.',
        url: 'https://paradise-hero.com/winter-cards?card=dongji&play=1',
        shareTitle: '\uaca8\uc6b8 \uc548\ubd80 \uaf43\uce74\ub4dc\uc640 \ub530\ub73b\ud55c \ub178\ub798 \ud55c \uace1',
        shareText: '\ub0a0\uc774 \ub9ce\uc774 \uc300\uc300\ud574\uc84c\ub124\uc694. \ub530\ub73b\ud55c \uaca8\uc6b8 \uaf43\uce74\ub4dc\ub791 \ub4e3\uae30 \uc88b\uc740 \ub178\ub798 \ud55c \uace1 \uac19\uc774 \ubcf4\ub0b4\ub4dc\ub824\uc694. \uc624\ub298\ub3c4 \ud3c9\uc548\ud55c \ud558\ub8e8 \ubcf4\ub0b4\uc138\uc694.',
        isHero: true
      },
      KFK: {
        anchors: ['#kfk-free-summary-card', '#kfk-result-screen', '#result-screen'],
        title: '\ubc30\uc6b0\uc790\u00b7\uac00\uc871\uc5d0\uac8c \uacf5\uc720\ud558\uae30',
        sub: '\uc6b0\ub9ac \uc544\uc774 \ub610\ub798 \ud0a4\uc640 \uc608\uc0c1\ud0a4 \ud655\uc778 \ub9c1\ud06c\ub97c \uce74\ud1a1\uc774\ub098 \ubb38\uc790\ub85c \ubc14\ub85c \ubcf4\ub0bc \uc218 \uc788\uc5b4\uc694.',
        btn: '\uce74\ud1a1\u00b7\ubb38\uc790\ub85c \uacf5\uc720\ud558\uae30',
        copied: '\ub9c1\ud06c\uac00 \ubcf5\uc0ac\ub418\uc5c8\uc2b5\ub2c8\ub2e4. \uce74\ud1a1\uc774\ub098 \ubb38\uc790\uc5d0 \ubc14\ub85c \ubd99\uc5ec\ub123\uc5b4 \ubcf4\ub0b4\uc138\uc694.',
        url: 'https://kidsfit.co.kr/',
        shareTitle: '\ud0a4\uc988\ud54f \u2014 \uc6b0\ub9ac \uc544\uc774 \uc608\uc0c1\ud0a4\u00b7\ub610\ub798 \ubc31\ubd84\uc704 1\ubd84 \ud655\uc778',
        shareText: '\ubc29\uae08 \uc6b0\ub9ac \uc544\uc774 \ub610\ub798 \ud0a4\ub791 \uc608\uc0c1\ud0a4 \ud655\uc778\ud574 \ubd24\ub294\ub370 1\ubd84\uc774\uba74 \ub418\uace0 \uae54\ub054\ud558\ub354\ub77c. \ud55c\ubc88 \uac19\uc774 \ubd10\ubd10'
      }
    };

    var sc = SHARE_CFG[DIV];
    if (!sc) return;
    // Avoid injecting a duplicate share banner on KFK when native #kfk-top-share-bar already exists
    if (DIV === 'KFK' && document.getElementById('kfk-top-share-bar')) return;
    var host = null;
    for (var i = 0; i < sc.anchors.length; i++) {
      var cand = document.querySelector(sc.anchors[i]);
      if (cand) { host = cand; break; }
    }
    if (!host) return;

    var card = document.createElement('div');
    card.id = 'dcOneTouchShareCard';
    card.style.cssText = sc.isHero
      ? 'background:#0E2820;color:#FFFFFF;border:3px solid #D4AF37;border-radius:16px;padding:18px 20px;margin:0 0 18px;text-align:left;'
      : 'background:#0F2C22;color:#FFFFFF;border:1px solid #1E4638;border-radius:14px;padding:14px 16px;margin:14px 0 8px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px;text-align:left;';

    var titleStyle = sc.isHero ? 'font-size:22px;font-weight:900;color:#FDE68A;margin:0 0 8px;line-height:1.35;' : 'font-size:1.0625rem;font-weight:800;color:#FAF7F2;margin:0 0 4px;line-height:1.4;';
    var subStyle = sc.isHero ? 'font-size:20px;color:#ECFDF5;margin:0 0 14px;line-height:1.6;' : 'font-size:0.875rem;color:#D1FAE5;margin:0;line-height:1.55;';
    var btnStyle = sc.isHero
      ? 'width:100%;min-height:60px;font-size:20px;font-weight:900;background:#FDE68A;color:#0E2820;border:none;border-radius:12px;cursor:pointer;padding:12px 18px;'
      : 'min-height:46px;font-size:0.9375rem;font-weight:800;background:#F59E0B;color:#111827;border:none;border-radius:10px;cursor:pointer;padding:10px 18px;white-space:nowrap;';

    card.innerHTML =
      '<div style="flex:1 1 240px;">' +
        '<div style="' + titleStyle + '">' + esc(sc.title) + '</div>' +
        '<p style="' + subStyle + '">' + esc(sc.sub) + '</p>' +
      '</div>' +
      '<button type="button" id="dcOneTouchShareBtn" style="' + btnStyle + '">' + esc(sc.btn) + '</button>' +
      '<div id="dcShareToast" role="status" aria-live="polite" style="display:none;width:100%;margin-top:8px;padding:10px 12px;border-radius:8px;background:#ECFDF5;color:#065F46;font-weight:700;font-size:' + (sc.isHero ? '20px' : '0.875rem') + ';"></div>';

    // Show user's calculated result FIRST; place share card BELOW free summary for 1/2/3/5 divisions
    if (sc.isHero) {
      host.insertBefore(card, host.firstChild);
    } else {
      host.appendChild(card);
    }

    var shareBtn = card.querySelector('#dcOneTouchShareBtn');
    var toastEl = card.querySelector('#dcShareToast');
    if (shareBtn) {
      shareBtn.addEventListener('click', function () {
        var cleanUrl = buildCleanShareUrl(sc.url);
        shareBtn.setAttribute('data-last-share-url', cleanUrl);
        if (!isInternalOrBotTraffic() && window.DreamCompanyCRM && typeof window.DreamCompanyCRM.trackFunnelEvent === 'function') {
          window.DreamCompanyCRM.trackFunnelEvent(DIV, 'share_click', { event_meta: 'result_og_share_card' });
        }
        function showToast(msg) {
          if (toastEl) {
            toastEl.textContent = msg;
            toastEl.style.display = 'block';
          }
          var origLabel = shareBtn.getAttribute('data-orig-label') || shareBtn.textContent;
          shareBtn.setAttribute('data-orig-label', origLabel);
          shareBtn.textContent = msg;
          setTimeout(function () { shareBtn.textContent = origLabel; }, 2600);
        }
        function copyWithFallback() {
          function legacyCopy() {
            try {
              var ta = document.createElement('textarea');
              ta.value = cleanUrl;
              ta.setAttribute('readonly', '');
              ta.style.position = 'fixed';
              ta.style.left = '-9999px';
              ta.style.opacity = '0';
              document.body.appendChild(ta);
              ta.select();
              document.execCommand('copy');
              document.body.removeChild(ta);
            } catch (_lc) {}
            showToast(sc.copied);
          }
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(cleanUrl).then(function () {
              showToast(sc.copied);
            }).catch(legacyCopy);
          } else {
            legacyCopy();
          }
        }
        var isMobileUa = /Mobi|Android|iPhone|iPad/i.test(String((navigator && navigator.userAgent) || ''));
        if (isMobileUa && navigator.share) {
          navigator.share({ title: sc.shareTitle, text: sc.shareText, url: cleanUrl }).then(function () {
            showToast(sc.copied);
          }).catch(copyWithFallback);
        } else {
          copyWithFallback();
        }
      });
    }
  }

  /* === DC_VOC_8_START === */
  /* =========================================================================
   * 5) Voice of 8 Micro-Dialog Collector (Track A Exit-Return + Track B Result)
   *    100% ASCII source, Strict CSP (0 inline handlers), Zero-Hangul on 1-3,
   *    0 emojis on 1-2-3-5, WCAG AA >= 4.5:1 (1/2/5) & AAA >= 7:1 (3 GBA / 4 HERO)
   * ========================================================================= */
  var VOC_API_BASE = (window.DC_CLOUD_API_BASE || 'https://api.truthofmarket.com');
  var VOC_CFG_MAP = {
  "KFK": {
    "isHero": false,
    "hasTrackA": true,
    "aKicker": "\uc120\ucc29\uc21c 8\uba85 \ud55c\uc815 \u00b7 2p \ud575\uc2ec \uc694\uc57d\ubcf8 \uc989\uc2dc \ubb34\ub8cc \uac1c\ubc29",
    "aSlotTpl": "\ub0a8\uc740 \uc120\ucc29\uc21c {rem}/{cap}\uc790\ub9ac",
    "aPrompt": "\uc7a0\uae50\ub9cc\uc694! \ubc29\uae08 \ub9ac\ud3ec\ud2b8\ub97c \ub9dd\uc124\uc774\uc2e0 \uc774\uc720 \ub531 \ud55c \uc904\ub9cc \uc54c\ub824\uc8fc\uc2dc\uba74, \uc120\ucc29\uc21c 8\ubd84\uaed8 [\uacb0\uc81c \uc804 \ud544\ub3c5 2p \ud575\uc2ec \uc694\uc57d\ubcf8]\uc744 \uc870\uac74 \uc5c6\uc774 \ubc14\ub85c \uc5f4\uc5b4\ub4dc\ub9bd\ub2c8\ub2e4.",
    "aChips": [
      "\uac00\uaca9\uc774 \ubd80\ub2f4\ub3fc\uc694",
      "\ub0b4\uac00 \ucc3e\ub294 \ud56d\ubaa9\uc774 \uc788\ub294\uc9c0 \ubaa8\ub974\uaca0\uc5b4\uc694",
      "\ubcd1\uc6d0 \uac00\uae30 \uc804 \ub2e4\ub978 \uc810\uc774 \uad81\uae08\ud574\uc694"
    ],
    "aPlaceholder": "\ub9dd\uc124\uc774\uc2e0 \uc774\uc720\ub97c \ud3b8\ud558\uac8c \ud55c \uc904\ub85c \uc801\uc5b4\uc8fc\uc138\uc694 (\uce69\ub9cc \uc120\ud0dd\ud574\ub3c4 \ubc14\ub85c \uc5f4\ub9bd\ub2c8\ub2e4)",
    "aEmailPlaceholder": "\uc774\uba54\uc77c \uc785\ub825 \uc2dc \uacb0\uacfc \ubcf4\uad00\u00b7\ubb34\ub8cc \uc548\ub0b4 \uc790\ub3d9 \uc5f0\ub3d9 (\uc120\ud0dd)",
    "aSubmit": "1\uc904 \ub0a8\uae30\uace0 2p \ud575\uc2ec \uc694\uc57d\ubcf8 \ubc14\ub85c \uc5f4\uae30",
    "aDoneTitle": "\uc18c\uc911\ud55c \uc758\uacac \uac10\uc0ac\ud569\ub2c8\ub2e4. [\uacb0\uc81c \uc804 \ud544\ub3c5 2p \ud575\uc2ec \uc694\uc57d\ubcf8]\uc774 \uc5f4\ub838\uc2b5\ub2c8\ub2e4.",
    "aBenefitLabel": "\uacb0\uc81c \uc804 \ud544\ub3c5 2p \ud575\uc2ec \uc694\uc57d\ubcf8 PDF \ubc14\ub85c \uc5f4\uae30",
    "aBenefitHref": "/kfk_sample_2p.pdf",
    "aCloseAria": "\ucc3d \ub2eb\uae30",
    "bKicker": "1\ud074\ub9ad + 1\uc904 \uace0\ubbfc \uba54\ubaa8 \u00b7 \uc791\uc131 \uc989\uc2dc 2p \ud575\uc2ec \uc131\uc7a5 \uc694\uc57d \ubb34\ub8cc \uac1c\ubc29",
    "bPrompt": "\uc9c0\uae08 \uac00\uc7a5 \ub2f5\ub2f5\ud558\uac70\ub098 \uaf2d \ud655\uc778\ud558\uace0 \uc2f6\uc740 \uace0\ubbfc \ub531 1\uac00\uc9c0\ub294 \ubb34\uc5c7\uc778\uac00\uc694?",
    "bChips": [
      "\uc131\uc7a5\ud074\ub9ac\ub2c9 \ubf08\ub098\uc774 \uac80\uc0ac \uac00\uc57c \ud560\uc9c0 \uace0\ubbfc",
      "\ub610\ub798\u00b7\ud615\uc81c \ub300\ube44 \ud0a4 \ucc28\uc774\u00b7\uc131\uc7a5\uc18d\ub3c4 \ubd88\uc548",
      "\uc131\uc870\uc219\uc99d\u00b7\ucd08\uacbd \ube68\ub77c\uc9c8\uae4c \uac71\uc815"
    ],
    "bPlaceholder": "\uac00\uc7a5 \uad81\uae08\ud55c \uc810\uc744 1\uc904\ub85c \ub0a8\uaca8\uc8fc\uc138\uc694 (\uce69 \uc120\ud0dd \ub610\ub294 \uc9c1\uc811 \uc785\ub825)",
    "bEmailPlaceholder": "\uc774\uba54\uc77c \uc785\ub825 \uc2dc 2p \uc694\uc57d \uc548\ub0b4 \ud568\uaed8 \ubcf4\uad00 (\uc120\ud0dd)",
    "bSubmit": "\uace0\ubbfc 1\uc904 \ub0a8\uae30\uace0 2p \ud575\uc2ec \uc131\uc7a5 \uc694\uc57d \uc5f4\uae30",
    "bDoneTitle": "\uae30\ub85d\ub418\uc5c8\uc2b5\ub2c8\ub2e4. \uc544\ub798\uc5d0\uc11c 2p \ud575\uc2ec \uc131\uc7a5 \uc694\uc57d PDF\ub97c \ubc14\ub85c \ud655\uc778\ud558\uc138\uc694.",
    "bBenefitLabel": "2p \ud575\uc2ec \uc131\uc7a5 \uc694\uc57d PDF \ubc14\ub85c \uc5f4\uae30",
    "bBenefitHref": "/kfk_sample_2p.pdf",
    "errEmpty": "\uc704 \ud56d\ubaa9 \uc911 \ud558\ub098\ub97c \uc120\ud0dd\ud558\uac70\ub098 1\uc904 \uace0\ubbfc\uc744 \uc785\ub825\ud574 \uc8fc\uc138\uc694.",
    "errNet": "\uc7a0\uc2dc \ud1b5\uc2e0\uc774 \uc9c0\uc5f0\ub418\uc5c8\uc2b5\ub2c8\ub2e4. \ub2e4\uc2dc \ud55c \ubc88 \ub20c\ub7ec\uc8fc\uc138\uc694.",
    "sending": "\uc548\uc804\ud558\uac8c \uc804\ub2ec \uc911...",
    "bAnchorAfter": [
      "#kfk-parent-habit-notebook",
      "#result-free-growth-clock-note"
    ]
  },
  "TOM": {
    "isHero": false,
    "hasTrackA": true,
    "aKicker": "FIRST 8 READERS \u00b7 INSTANT 2-PAGE SUMMARY PDF UNLOCK",
    "aSlotTpl": "{rem} of {cap} spots open",
    "aPrompt": "One quick question - share in one line what made you hesitate, and unlock our 2-page SMH x XLV Summary PDF immediately (first 8 readers).",
    "aChips": [
      "Price feels high",
      "Unsure if it fits my account",
      "Need a clearer crash-withdrawal example"
    ],
    "aPlaceholder": "Share one short line on what held you back (or tap a chip above)",
    "aEmailPlaceholder": "Optional email to save your summary & Morning Bell note",
    "aSubmit": "Share 1 Line & Unlock 2-Page PDF Now",
    "aDoneTitle": "Thank you. Your 2-page SMH x XLV Summary PDF is now unlocked below.",
    "aBenefitLabel": "Open 2-Page SMH x XLV Summary PDF Now",
    "aBenefitHref": "/assets/downloads/tom_sample_2p.pdf",
    "aCloseAria": "Close dialog",
    "bKicker": "1-CLICK + 1-LINE QUESTION \u00b7 INSTANT 2P SUMMARY PDF",
    "bPrompt": "What is the single retirement or crash-protection question weighing on you most right now?",
    "bChips": [
      "Retiring into a -20% crash",
      "How much cash/SGOV buffer to hold",
      "Withdrawal order before Social Security"
    ],
    "bPlaceholder": "Write your #1 retirement or drawdown question in one line...",
    "bEmailPlaceholder": "Optional email to receive a saved copy",
    "bSubmit": "Save 1-Line Question & Open 2-Page PDF",
    "bDoneTitle": "Recorded. Open your complimentary 2-page SMH x XLV Summary PDF below.",
    "bBenefitLabel": "Open Free 2-Page SMH x XLV Summary PDF",
    "bBenefitHref": "/assets/downloads/tom_sample_2p.pdf",
    "errEmpty": "Please tap one option above or type a short one-line note.",
    "errNet": "Connection hiccup. Please try submitting again.",
    "sending": "Saving...",
    "bAnchorAfter": [
      "#tom-passwordless-club-signup",
      "#pwFreeBaselineSummaryView"
    ]
  },
  "KFG": {
    "isHero": false,
    "hasTrackA": true,
    "aKicker": "FIRST 8 PARENTS \u00b7 INSTANT 2-PAGE US CDC SUMMARY PDF",
    "aSlotTpl": "{rem} of {cap} spots open",
    "aPrompt": "Quick pause - tell us in one line what held you back, and unlock the 2-page US CDC Growth Summary PDF immediately (first 8 parents).",
    "aChips": [
      "Price feels high",
      "Unsure what is inside the guide",
      "Have a specific pediatrician question"
    ],
    "aPlaceholder": "Share one short line on what held you back (or tap a chip above)",
    "aEmailPlaceholder": "Optional email to keep your summary & checklist",
    "aSubmit": "Share 1 Line & Unlock 2-Page CDC PDF",
    "aDoneTitle": "Thank you. Your 2-page US CDC Growth Summary PDF is unlocked below.",
    "aBenefitLabel": "Open 2-Page US CDC Growth Summary PDF Now",
    "aBenefitHref": "/assets/downloads/kfg_sample_2p.pdf",
    "aCloseAria": "Close dialog",
    "bKicker": "1-CLICK + 1-LINE PARENT QUESTION \u00b7 FREE 2P CHECKLIST PDF",
    "bPrompt": "What is the #1 height or growth question you want clarity on before your next pediatrician visit?",
    "bChips": [
      "Height percentile drop / curve check",
      "Late bloomer vs bone-age timing",
      "Picky eating, protein & bedtime routine"
    ],
    "bPlaceholder": "Share your #1 height or pediatrician question in one line...",
    "bEmailPlaceholder": "Optional email to save your checklist copy",
    "bSubmit": "Share Question & Open Free 2-Page Checklist",
    "bDoneTitle": "Thank you. Open your complimentary 2-page US CDC Checklist PDF below.",
    "bBenefitLabel": "Open Free 2-Page US CDC Checklist PDF",
    "bBenefitHref": "/assets/downloads/kfg_sample_2p.pdf",
    "errEmpty": "Please select a chip above or enter a short one-line question.",
    "errNet": "Connection hiccup. Please tap submit once more.",
    "sending": "Saving...",
    "bAnchorAfter": [
      "#kfg-parent-growth-club",
      "#kfg-partial-baseline-summary"
    ]
  },
  "GBA": {
    "isHero": false,
    "hasTrackA": true,
    "aKicker": "\u5148\u77408\u540d\u69d8\u9650\u5b9a\u30fb\u697d\u5929\u30fbSBI \u5b89\u5168\u6ce8\u6587\u30c1\u30a7\u30c3\u30af\u30ea\u30b9\u30c8 2p\u8981\u7d04PDF \u7121\u6599\u516c\u958b",
    "aSlotTpl": "\u5148\u7740\u6b8b\u308a {rem}/{cap}\u540d\u69d8",
    "aPrompt": "\u3072\u3068\u3053\u3068\u3060\u3051\u6559\u3048\u3066\u304f\u3060\u3055\u3044\u3002\u8ff7\u308f\u308c\u305f\u7406\u7531\u30921\u884c\u304a\u66f8\u304d\u3044\u305f\u3060\u304f\u3068\u3001\u5148\u77408\u540d\u69d8\u306b\u3010\u697d\u5929\u30fbSBI \u5b89\u5168\u6ce8\u6587\u30c1\u30a7\u30c3\u30af\u30ea\u30b9\u30c8 2p\u8981\u7d04PDF\u3011\u3092\u305d\u306e\u5834\u3067\u7121\u6599\u516c\u958b\u3057\u307e\u3059\u3002",
    "aChips": [
      "\u4fa1\u683c\u304c\u6c17\u306b\u306a\u308b",
      "\u81ea\u5206\u306e\u65b0NISA\u306b\u5408\u3046\u304b\u4e0d\u5b89",
      "\u66b4\u843d\u6642\u306e\u51fa\u53e3\u624b\u9806\u3092\u3082\u3063\u3068\u77e5\u308a\u305f\u3044"
    ],
    "aPlaceholder": "\u8ff7\u308f\u308c\u305f\u7406\u7531\u30921\u884c\u3067\u304a\u66f8\u304d\u304f\u3060\u3055\u3044\uff08\u4e0a\u306e\u9078\u629e\u3060\u3051\u3067\u3082\u9001\u4fe1\u3067\u304d\u307e\u3059\uff09",
    "aEmailPlaceholder": "\u30e1\u30fc\u30eb\u30a2\u30c9\u30ec\u30b9\u5165\u529b\u3067\u8981\u7d04\u4fdd\u5b58\u30fb\u671d\u520a\u30ce\u30fc\u30c8\u9023\u643a\uff08\u4efb\u610f\uff09",
    "aSubmit": "1\u884c\u9001\u3063\u30662p\u8981\u7d04PDF\u3092\u4eca\u3059\u3050\u958b\u304f",
    "aDoneTitle": "\u3054\u56de\u7b54\u3042\u308a\u304c\u3068\u3046\u3054\u3056\u3044\u307e\u3059\u30022p\u5b89\u5168\u6ce8\u6587\u30c1\u30a7\u30c3\u30af\u30ea\u30b9\u30c8PDF\u3092\u516c\u958b\u3057\u307e\u3057\u305f\u3002",
    "aBenefitLabel": "\u697d\u5929\u30fbSBI \u5b89\u5168\u6ce8\u6587\u30c1\u30a7\u30c3\u30af\u30ea\u30b9\u30c8 2p\u8981\u7d04PDF\u3092\u958b\u304f",
    "aBenefitHref": "/jp/downloads/gba_jp_sample_2p.pdf",
    "aCloseAria": "\u9589\u3058\u308b",
    "bKicker": "1\u30af\u30ea\u30c3\u30af\uff0b1\u884c\u30e1\u30e2\u30fb\u9001\u4fe1\u5f8c\u3059\u3050\u306b2p\u5b89\u5168\u6ce8\u6587\u8981\u7d04PDF\u3092\u7121\u6599\u516c\u958b",
    "bPrompt": "\u4eca\u3001\u65b0NISA\u3084\u8001\u5f8c\u8cc7\u91d1\u3067\u4e00\u756a\u30e2\u30e4\u30e2\u30e4\u3057\u3066\u3044\u308b\u60a9\u307f\u306f\u3069\u308c\u3067\u3059\u304b\uff1f",
    "bChips": [
      "\u66b4\u843d\u6642\u306e\u72fc\u72fd\u58f2\u308a\u30fb\u5143\u672c\u5272\u308c\u304c\u6016\u3044",
      "\u73fe\u91d1\u30fb\u500b\u4eba\u5411\u3051\u56fd\u50b5\u306e\u5b89\u5168\u6bd4\u7387",
      "65\u6b73\u304b\u3089\u306e\u5b9a\u984d\u30fb\u5b9a\u7387\u53d6\u308a\u5d29\u3057\u624b\u9806"
    ],
    "bPlaceholder": "\u3044\u307e\u6c17\u306b\u306a\u3063\u3066\u3044\u308b\u70b9\u30921\u884c\u3067\u304a\u66f8\u304d\u304f\u3060\u3055\u3044\uff08\u4e0a\u306e\u9078\u629e\u3060\u3051\u3067\u3082\u53ef\uff09",
    "bEmailPlaceholder": "\u30e1\u30fc\u30eb\u30a2\u30c9\u30ec\u30b9\u5165\u529b\u3067\u7d50\u679c\u4fdd\u5b58\u30fb\u671d\u520a\u30ce\u30fc\u30c8\u9023\u643a\uff08\u4efb\u610f\uff09",
    "bSubmit": "1\u884c\u9001\u3063\u30662p\u5b89\u5168\u6ce8\u6587\u8981\u7d04PDF\u3092\u958b\u304f",
    "bDoneTitle": "\u8a18\u9332\u3044\u305f\u3057\u307e\u3057\u305f\u3002\u4e0b\u306e\u30dc\u30bf\u30f3\u304b\u3089\u7121\u65992p\u5b89\u5168\u6ce8\u6587\u8981\u7d04PDF\u3092\u3054\u89a7\u3044\u305f\u3060\u3051\u307e\u3059\u3002",
    "bBenefitLabel": "\u7121\u6599 2p \u5b89\u5168\u6ce8\u6587\u8981\u7d04PDF\u3092\u4eca\u3059\u3050\u958b\u304f",
    "bBenefitHref": "/jp/downloads/gba_jp_sample_2p.pdf",
    "errEmpty": "\u4e0a\u306e\u9805\u76ee\u3092\u9078\u3076\u304b\u30011\u884c\u30e1\u30e2\u3092\u3054\u5165\u529b\u304f\u3060\u3055\u3044\u3002",
    "errNet": "\u901a\u4fe1\u304c\u4e00\u6642\u7684\u306b\u6df7\u96d1\u3057\u3066\u3044\u307e\u3059\u3002\u3082\u3046\u4e00\u5ea6\u304a\u8a66\u3057\u304f\u3060\u3055\u3044\u3002",
    "sending": "\u9001\u4fe1\u4e2d...",
    "bAnchorAfter": [
      "#gba-jp-passwordless-signup",
      "#pwFreeBaselineSummaryJp"
    ]
  },
  "HERO": {
    "isHero": true,
    "hasTrackA": false,
    "bKicker": "3\ucd08 1\ud130\uce58 \ub9c8\uc74c \ub098\ub204\uae30 \u00b7 \uc624\ub298\uc758 \uc544\uce68 \uaf43\uce74\ub4dc\u00b7\ubc31\uc6b4\ud638 \ucd94\ucc9c\uace1 \uc120\ubb3c",
    "bPrompt": "\uc694\uc998 \ub9c8\uc74c\uc18d\uc5d0 \uac00\uc7a5 \uc790\uc8fc \ub5a0\uc624\ub974\ub294 \uc0dd\uac01\uc774\ub098 \ub4e3\uace0 \uc2f6\uc740 \uc0ac\uc5f0 \ub531 \ud55c \uac00\uc9c0\ub9cc \uace8\ub77c\uc8fc\uc138\uc694!",
    "bChips": [
      "\ub3cc\uc544\uac00\uc2e0 \uc5b4\uba38\ub2c8\u00b7\ubd80\ubaa8\ub2d8 \uadf8\ub9ac\uc6c0",
      "\uc790\uc2dd \uac71\uc815\u00b7\ub0b4 \uc138\uc6d4\uc758 \uc704\ub85c",
      "\uace0\ud5a5\uc9d1\u00b7\uc61b \ucd94\uc5b5 \ub178\ub798 \uc2e0\uccad"
    ],
    "bPlaceholder": "\uc804\ud558\uace0 \uc2f6\uc740 \ud55c \uc904 \uc0ac\uc5f0\uc774\ub098 \uc2e0\uccad\uace1\uc744 \ud3b8\ud558\uac8c \uc801\uc5b4\uc8fc\uc138\uc694 (\uc120\ud0dd)",
    "bEmailPlaceholder": "\uc774\uba54\uc77c \uc785\ub825 \uc2dc \uc544\uce68 \uaf43\uce74\ub4dc \uc6b0\ud3b8\ud568 \ubb34\ub8cc \uc5f0\ub3d9 (\uc120\ud0dd)",
    "bSubmit": "\ub9c8\uc74c \ud55c \uc904 \ub0a8\uae30\uace0 \uc624\ub298\uc758 \uaf43\uce74\ub4dc\u00b7\ucd94\ucc9c\uace1 \ubc1b\uae30",
    "bDoneTitle": "\uc5b4\uba38\ub2d8\u00b7\uc544\ubc84\ub2d8\uc758 \uc18c\uc911\ud55c \ub9c8\uc74c\uc774 \ubc29\uc1a1\uad6d \uc6b0\ud3b8\ud568\uc5d0 \uc548\uc804\ud558\uac8c \ub2f4\uacbc\uc2b5\ub2c8\ub2e4!",
    "bBenefitLabel": "\uc624\ub298\uc758 \uce74\ud1a1 \uc544\uce68 \uaf43\uce74\ub4dc \ubc14\ub85c \ubc1b\uae30",
    "bBenefitHref": "/vip",
    "bBenefit2Label": "\ubc31\uc6b4\ud638 \ucd94\ucc9c \ub300\ud45c\uace1 \ubc14\ub85c \ub4e3\uae30",
    "bBenefit2Href": "#hero-radio-section",
    "errEmpty": "\uc704 \uc138 \uac00\uc9c0 \uc911 \ud558\ub098\ub97c \ub204\ub974\uc2dc\uac70\ub098 \ud55c \uc904\uc744 \uc801\uc5b4 \uc8fc\uc138\uc694.",
    "errNet": "\uc7a0\uc2dc \uc5f0\uacb0\uc774 \ub2a6\uc5b4\uc84c\uc2b5\ub2c8\ub2e4. \ud55c \ubc88 \ub354 \ub20c\ub7ec \uc8fc\uc138\uc694.",
    "sending": "\uc548\uc804\ud558\uac8c \ub2f4\ub294 \uc911\uc785\ub2c8\ub2e4...",
    "bAnchorAfter": [
      "#hero-top-quick-club-box",
      "#hero-today-flower-card",
      "#hero-radio-section"
    ]
  }
};

  function injectVocStyles() {
    if (document.getElementById('dcVocCollectorStyle')) return;
    var st = document.createElement('style');
    st.id = 'dcVocCollectorStyle';
    st.textContent =
      '.dc-voc-box{box-sizing:border-box;max-width:100%;margin:16px 0 18px;padding:18px 18px;background:#FFFFFF;border:2px solid #064E3B;border-radius:14px;color:#0F172A;text-align:left;box-shadow:0 6px 20px rgba(6,78,59,0.08);}' +
      '.dc-voc-box *{box-sizing:border-box;}' +
      '.dc-voc-kicker{display:inline-block;padding:4px 10px;border-radius:999px;background:#ECFDF5;color:#064E3B;border:1px solid #064E3B;font-size:0.78rem;font-weight:800;letter-spacing:0.02em;margin-bottom:8px;line-height:1.35;}' +
      '.dc-voc-slot{display:inline-block;margin-left:6px;padding:4px 10px;border-radius:999px;background:#0F172A;color:#FFFFFF;font-size:0.76rem;font-weight:800;line-height:1.35;}' +
      '.dc-voc-prompt{margin:0 0 12px;font-size:1.03rem;font-weight:800;color:#0F172A;line-height:1.5;}' +
      '.dc-voc-chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 12px;}' +
      '.dc-voc-chip{appearance:none;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:9px 13px;border-radius:10px;border:1.5px solid #334155;background:#FFFFFF;color:#0F172A;font-family:inherit;font-size:0.9rem;font-weight:700;line-height:1.35;text-align:left;max-width:100%;word-break:keep-all;overflow-wrap:anywhere;transition:background-color 140ms ease,color 140ms ease,border-color 140ms ease;}' +
      '.dc-voc-chip:hover{background:#F1F5F9;}' +
      '.dc-voc-chip.is-selected{background:#064E3B;color:#FFFFFF;border-color:#064E3B;}' +
      '.dc-voc-input{display:block;width:100%;min-height:46px;padding:10px 13px;margin:0 0 8px;border:1.5px solid #475569;border-radius:10px;background:#FFFFFF;color:#0F172A;font-family:inherit;font-size:16px;line-height:1.45;}' +
      '.dc-voc-input::placeholder{color:#475569;opacity:1;}' +
      '.dc-voc-submit{appearance:none;cursor:pointer;display:inline-flex;align-items:center;justify-content:center;width:100%;min-height:48px;padding:12px 16px;border:2px solid #064E3B;border-radius:10px;background:#064E3B;color:#FFFFFF;font-family:inherit;font-size:0.95rem;font-weight:800;line-height:1.35;text-align:center;}' +
      '.dc-voc-submit:hover{background:#043A2C;border-color:#043A2C;}' +
      '.dc-voc-submit:disabled{opacity:0.7;cursor:wait;}' +
      '.dc-voc-err{display:none;margin:0 0 8px;padding:9px 12px;border-radius:8px;background:#FEF2F2;border:1.5px solid #991B1B;color:#7F1D1D;font-size:0.88rem;font-weight:700;line-height:1.45;}' +
      '.dc-voc-benefit{display:none;padding:14px 16px;border-radius:12px;background:#ECFDF5;border:2px solid #064E3B;color:#064E3B;}' +
      '.dc-voc-benefit-title{margin:0 0 10px;font-size:0.96rem;font-weight:800;color:#064E3B;line-height:1.5;}' +
      '.dc-voc-benefit-actions{display:flex;flex-wrap:wrap;gap:10px;}' +
      '.dc-voc-benefit-btn{display:inline-flex;align-items:center;justify-content:center;flex:1 1 200px;min-height:46px;padding:10px 16px;border-radius:10px;background:#064E3B;color:#FFFFFF !important;text-decoration:none !important;font-weight:800;font-size:0.94rem;line-height:1.35;text-align:center;}' +
      '.dc-voc-benefit-btn.is-alt{background:#FFFFFF;color:#064E3B !important;border:2px solid #064E3B;}' +
      '.dc-voc-box.is-hero{padding:18px 18px;border:3px solid #064E3B;border-radius:16px;background:#FFFFFF;color:#0F172A;}' +
      '.dc-voc-box.is-hero .dc-voc-kicker{font-size:20px;padding:6px 14px;background:#064E3B;color:#FFFFFF;border-color:#064E3B;}' +
      '.dc-voc-box.is-hero .dc-voc-prompt{font-size:22px;line-height:1.45;color:#0F172A;}' +
      '.dc-voc-box.is-hero .dc-voc-chips{display:grid;grid-template-columns:1fr;gap:10px;}' +
      '.dc-voc-box.is-hero .dc-voc-chip{width:100%;min-height:60px;padding:12px 16px;font-size:20px;font-weight:800;justify-content:flex-start;border-width:2px;}' +
      '.dc-voc-box.is-hero .dc-voc-input{min-height:60px;padding:12px 16px;font-size:20px;border-width:2px;border-color:#0F172A;}' +
      '.dc-voc-box.is-hero .dc-voc-submit{min-height:62px;font-size:21px;font-weight:900;}' +
      '.dc-voc-box.is-hero .dc-voc-err{font-size:20px;}' +
      '.dc-voc-box.is-hero .dc-voc-benefit-title{font-size:20px;}' +
      '.dc-voc-box.is-hero .dc-voc-benefit-btn{min-height:60px;font-size:20px;font-weight:900;}' +
      '.dc-voc-backdrop{position:fixed;inset:0;z-index:9600;background:rgba(15,23,42,0.58);display:flex;align-items:flex-end;justify-content:center;padding:12px;box-sizing:border-box;}' +
      '.dc-voc-sheet{position:relative;width:100%;max-width:520px;max-height:92vh;overflow-y:auto;background:#FFFFFF;border:2px solid #064E3B;border-radius:18px 18px 14px 14px;padding:20px 18px 18px;color:#0F172A;text-align:left;box-shadow:0 20px 50px rgba(15,23,42,0.32);}' +
      '.dc-voc-sheet *{box-sizing:border-box;}' +
      '.dc-voc-sheet-top{display:flex;align-items:flex-start;justify-content:space-between;gap:10px;margin-bottom:6px;}' +
      '.dc-voc-close{appearance:none;cursor:pointer;flex-shrink:0;min-width:44px;min-height:44px;border-radius:10px;border:1.5px solid #334155;background:#FFFFFF;color:#0F172A;font-size:22px;font-weight:800;line-height:1;display:inline-flex;align-items:center;justify-content:center;}' +
      '@media(min-width:640px){.dc-voc-backdrop{align-items:center;}.dc-voc-sheet{border-radius:16px;}}' +
      '@media(max-width:420px){.dc-voc-box{padding:15px 14px;}.dc-voc-sheet{padding:16px 14px;}}';
    document.head.appendChild(st);
  }

  function getVocVisitorId() {
    try {
      if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.getOrCreateVisitorProfile === 'function') {
        var p = window.DreamCompanyCRM.getOrCreateVisitorProfile();
        if (p && p.visitor_id) return String(p.visitor_id);
      }
      var v = window.localStorage && window.localStorage.getItem('dc_vid_v1');
      if (v) return String(v);
    } catch (_) {}
    return '';
  }

  function hasVerifiedPaidVault(divCode) {
    try {
      var raw = window.localStorage && window.localStorage.getItem('dc_paid_vault_' + divCode);
      if (raw && raw.length > 10) return true;
    } catch (_) {}
    return false;
  }

  function fetchVocStatus(divCode) {
    return fetch(VOC_API_BASE + '/api/voc/status?div=' + encodeURIComponent(divCode), { method: 'GET' })
      .then(function (r) { return r.json().catch(function () { return { ok: false }; }); })
      .catch(function () { return { ok: false }; });
  }

  function postVocSubmit(payload) {
    return fetch(VOC_API_BASE + '/api/voc/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
      .then(function (r) {
        return r.json().catch(function () { return { ok: r.ok, status: r.status }; }).then(function (j) {
          j._http_status = r.status;
          return j;
        });
      });
  }

  function wireVocInteractiveCard(container, opts) {
    var trackType = opts.trackType;
    var cfg = opts.cfg;
    var form = container.querySelector('form');
    var chips = container.querySelectorAll('.dc-voc-chip');
    var textInp = container.querySelector('.dc-voc-text-input');
    var emailInp = container.querySelector('.dc-voc-email-input');
    var errEl = container.querySelector('.dc-voc-err');
    var submitBtn = container.querySelector('.dc-voc-submit');
    var formWrap = container.querySelector('.dc-voc-form-wrap');
    var benefitEl = container.querySelector('.dc-voc-benefit');
    var selectedChip = '';

    for (var i = 0; i < chips.length; i++) {
      (function (btn) {
        btn.addEventListener('click', function () {
          var val = btn.getAttribute('data-voc-chip') || '';
          var wasSel = btn.classList.contains('is-selected');
          for (var j = 0; j < chips.length; j++) {
            chips[j].classList.remove('is-selected');
            chips[j].setAttribute('aria-pressed', 'false');
          }
          if (wasSel) {
            selectedChip = '';
          } else {
            selectedChip = val;
            btn.classList.add('is-selected');
            btn.setAttribute('aria-pressed', 'true');
            if (errEl) errEl.style.display = 'none';
          }
        });
      })(chips[i]);
    }

    if (!form) return;
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var rawText = textInp ? String(textInp.value || '').trim() : '';
      var emailVal = emailInp ? String(emailInp.value || '').trim().toLowerCase() : '';
      if (!selectedChip && !rawText) {
        if (errEl) {
          errEl.textContent = cfg.errEmpty;
          errEl.style.display = 'block';
        }
        if (textInp) { try { textInp.focus(); } catch (_) {} }
        return;
      }
      if (errEl) errEl.style.display = 'none';
      var origBtnText = submitBtn ? submitBtn.textContent : '';
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = cfg.sending;
      }

      var isInt = Boolean(isInternalOrBotTraffic());
      var payload = {
        div: DIV,
        track_type: trackType,
        chip_selected: selectedChip,
        raw_text: rawText || selectedChip,
        page_path: (window.location && window.location.pathname) || '/',
        source_url: (window.location && window.location.href) || '',
        visitor_id: getVocVisitorId(),
        email: emailVal,
        is_internal: isInt
      };

      postVocSubmit(payload).then(function (res) {
        window.__dcVocLastSubmit = { track_type: trackType, div: DIV, response: res, ts: Date.now() };
        if (res && res.ok) {
          if (formWrap) formWrap.style.display = 'none';
          if (benefitEl) benefitEl.style.display = 'block';
          if (trackType === 'track_a_exit') {
            try { window.sessionStorage && window.sessionStorage.setItem('dc_voc_a_done_' + DIV, '1'); } catch (_) {}
          } else {
            try { window.sessionStorage && window.sessionStorage.setItem('dc_voc_b_done_' + DIV, '1'); } catch (_) {}
          }
          if (typeof opts.onSubmitted === 'function') opts.onSubmitted(res);
          return;
        }
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = origBtnText;
        }
        if (errEl) {
          errEl.textContent = cfg.errNet;
          errEl.style.display = 'block';
        }
      }).catch(function () {
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = origBtnText;
        }
        if (errEl) {
          errEl.textContent = cfg.errNet;
          errEl.style.display = 'block';
        }
      });
    });
  }

  function mountVocTrackB() {
    if (!IS_MAIN) return;
    if (document.getElementById('dc-voc-track-b-box')) return;
    var cfg = VOC_CFG_MAP[DIV];
    if (!cfg || !cfg.bPrompt) return;

    var anchor = null;
    for (var i = 0; i < cfg.bAnchorAfter.length; i++) {
      var el = document.querySelector(cfg.bAnchorAfter[i]);
      if (el && el.parentNode) {
        anchor = el;
        break;
      }
    }
    if (!anchor || !anchor.parentNode) return;

    var box = document.createElement('section');
    box.id = 'dc-voc-track-b-box';
    box.className = 'dc-voc-box' + (cfg.isHero ? ' is-hero' : '');
    box.setAttribute('aria-label', 'Voice of Customer Quick Question');

    var chipsHtml = cfg.bChips.map(function (c, idx) {
      return '<button type="button" class="dc-voc-chip" data-voc-chip="' + esc(c) + '" id="dc-voc-b-chip-' + idx + '" aria-pressed="false">' + esc(c) + '</button>';
    }).join('');

    var benefit2Html = cfg.bBenefit2Href
      ? '<a class="dc-voc-benefit-btn is-alt" id="dc-voc-b-benefit-link2" href="' + esc(cfg.bBenefit2Href) + '">' + esc(cfg.bBenefit2Label) + '</a>'
      : '';
    var benefitTarget = (cfg.bBenefitHref && cfg.bBenefitHref.indexOf('.pdf') >= 0) ? ' target="_blank" rel="noopener"' : '';

    box.innerHTML =
      '<div class="dc-voc-form-wrap">' +
        '<div><span class="dc-voc-kicker">' + esc(cfg.bKicker) + '</span></div>' +
        '<h3 class="dc-voc-prompt" id="dc-voc-b-prompt">' + esc(cfg.bPrompt) + '</h3>' +
        '<div class="dc-voc-chips" role="group" aria-labelledby="dc-voc-b-prompt">' + chipsHtml + '</div>' +
        '<form id="dc-voc-track-b-form" novalidate>' +
          '<input type="text" id="dc-voc-b-text" class="dc-voc-input dc-voc-text-input" maxlength="300" placeholder="' + esc(cfg.bPlaceholder) + '" aria-label="' + esc(cfg.bPrompt) + '" />' +
          '<input type="email" id="dc-voc-b-email" class="dc-voc-input dc-voc-email-input" autocomplete="email" placeholder="' + esc(cfg.bEmailPlaceholder) + '" aria-label="' + esc(cfg.bEmailPlaceholder) + '" />' +
          '<div class="dc-voc-err" id="dc-voc-b-err" role="alert"></div>' +
          '<button type="submit" id="dc-voc-b-submit" class="dc-voc-submit">' + esc(cfg.bSubmit) + '</button>' +
        '</form>' +
      '</div>' +
      '<div class="dc-voc-benefit" id="dc-voc-b-benefit" role="status" aria-live="polite">' +
        '<p class="dc-voc-benefit-title">' + esc(cfg.bDoneTitle) + '</p>' +
        '<div class="dc-voc-benefit-actions">' +
          '<a class="dc-voc-benefit-btn" id="dc-voc-b-benefit-link" href="' + esc(cfg.bBenefitHref) + '"' + benefitTarget + '>' + esc(cfg.bBenefitLabel) + '</a>' +
          benefit2Html +
        '</div>' +
      '</div>';

    if (anchor.nextSibling) {
      anchor.parentNode.insertBefore(box, anchor.nextSibling);
    } else {
      anchor.parentNode.appendChild(box);
    }

    wireVocInteractiveCard(box, { trackType: 'track_b_result', cfg: cfg });
  }

  function openVocTrackASheet(statusData, forceShow) {
    var cfg = VOC_CFG_MAP[DIV];
    if (!cfg || !cfg.hasTrackA) return;
    if (document.getElementById('dc-voc-track-a-backdrop')) return;
    if (!forceShow) {
      if (!statusData || statusData.track_a_open !== true) return;
      if (hasVerifiedPaidVault(DIV)) return;
      try { if (window.sessionStorage && window.sessionStorage.getItem('dc_voc_a_done_' + DIV) === '1') return; } catch (_) {}
    }

    var rem = (statusData && typeof statusData.remaining_slots === 'number') ? statusData.remaining_slots : 8;
    var cap = (statusData && typeof statusData.track_a_cap === 'number') ? statusData.track_a_cap : 8;
    var slotText = String(cfg.aSlotTpl || '').replace('{rem}', String(rem)).replace('{cap}', String(cap));

    var backdrop = document.createElement('div');
    backdrop.id = 'dc-voc-track-a-backdrop';
    backdrop.className = 'dc-voc-backdrop';
    backdrop.setAttribute('role', 'dialog');
    backdrop.setAttribute('aria-modal', 'true');
    backdrop.setAttribute('aria-labelledby', 'dc-voc-a-prompt');

    var chipsHtml = cfg.aChips.map(function (c, idx) {
      return '<button type="button" class="dc-voc-chip" data-voc-chip="' + esc(c) + '" id="dc-voc-a-chip-' + idx + '" aria-pressed="false">' + esc(c) + '</button>';
    }).join('');

    backdrop.innerHTML =
      '<div id="dc-voc-track-a-sheet" class="dc-voc-sheet">' +
        '<div class="dc-voc-sheet-top">' +
          '<div>' +
            '<span class="dc-voc-kicker">' + esc(cfg.aKicker) + '</span>' +
            '<span class="dc-voc-slot" id="dc-voc-a-slot-badge">' + esc(slotText) + '</span>' +
          '</div>' +
          '<button type="button" class="dc-voc-close" id="dc-voc-a-close" aria-label="' + esc(cfg.aCloseAria) + '">&times;</button>' +
        '</div>' +
        '<div class="dc-voc-form-wrap">' +
          '<h3 class="dc-voc-prompt" id="dc-voc-a-prompt">' + esc(cfg.aPrompt) + '</h3>' +
          '<div class="dc-voc-chips" role="group" aria-labelledby="dc-voc-a-prompt">' + chipsHtml + '</div>' +
          '<form id="dc-voc-track-a-form" novalidate>' +
            '<input type="text" id="dc-voc-a-text" class="dc-voc-input dc-voc-text-input" maxlength="300" placeholder="' + esc(cfg.aPlaceholder) + '" aria-label="' + esc(cfg.aPrompt) + '" />' +
            '<input type="email" id="dc-voc-a-email" class="dc-voc-input dc-voc-email-input" autocomplete="email" placeholder="' + esc(cfg.aEmailPlaceholder) + '" aria-label="' + esc(cfg.aEmailPlaceholder) + '" />' +
            '<div class="dc-voc-err" id="dc-voc-a-err" role="alert"></div>' +
            '<button type="submit" id="dc-voc-a-submit" class="dc-voc-submit">' + esc(cfg.aSubmit) + '</button>' +
          '</form>' +
        '</div>' +
        '<div class="dc-voc-benefit" id="dc-voc-a-benefit" role="status" aria-live="polite">' +
          '<p class="dc-voc-benefit-title">' + esc(cfg.aDoneTitle) + '</p>' +
          '<div class="dc-voc-benefit-actions">' +
            '<a class="dc-voc-benefit-btn" id="dc-voc-a-benefit-link" href="' + esc(cfg.aBenefitHref) + '" target="_blank" rel="noopener">' + esc(cfg.aBenefitLabel) + '</a>' +
          '</div>' +
        '</div>' +
      '</div>';

    document.body.appendChild(backdrop);

    function closeSheet() {
      try { window.sessionStorage && window.sessionStorage.setItem('dc_voc_a_done_' + DIV, '1'); } catch (_) {}
      if (backdrop && backdrop.parentNode) backdrop.parentNode.removeChild(backdrop);
    }

    var closeBtn = backdrop.querySelector('#dc-voc-a-close');
    if (closeBtn) closeBtn.addEventListener('click', closeSheet);
    backdrop.addEventListener('click', function (ev) {
      if (ev.target === backdrop) closeSheet();
    });

    wireVocInteractiveCard(backdrop, { trackType: 'track_a_exit', cfg: cfg });
  }

  function initVocTrackA() {
    var cfg = VOC_CFG_MAP[DIV];
    if (!cfg || !cfg.hasTrackA) return;
    var clickKey = 'dc_checkout_clicked_' + DIV;
    var doneKey = 'dc_voc_a_done_' + DIV;
    var checking = false;

    // 1. Capture checkout clicks across Whop / Polar / Latpeed
    document.addEventListener('click', function (ev) {
      var el = ev.target && ev.target.closest ? ev.target.closest('a,button') : null;
      if (!el) return;
      var href = String(el.getAttribute('href') || '');
      var isCheckout =
        /whop\.com|buy\.polar\.sh|latpeed\.com/i.test(href) ||
        el.hasAttribute('data-kfk-paid-ebook') ||
        el.hasAttribute('data-whop-checkout') ||
        el.hasAttribute('data-tom-paid-plan') ||
        el.hasAttribute('data-gba-paid-plan') ||
        el.hasAttribute('data-kfg-paid-plan') ||
        el.classList.contains('whop-checkout-button') ||
        el.classList.contains('polar-checkout-button');
      if (isCheckout) {
        try { window.sessionStorage && window.sessionStorage.setItem(clickKey, String(Date.now())); } catch (_) {}
      }
    }, true);

    function maybeTriggerTrackA(forcePreview) {
      if (checking) return;
      if (document.getElementById('dc-voc-track-a-backdrop')) return;
      if (!forcePreview) {
        if (hasVerifiedPaidVault(DIV)) return;
        try {
          if (!window.sessionStorage) return;
          if (window.sessionStorage.getItem(doneKey) === '1') return;
          var clickedAt = Number(window.sessionStorage.getItem(clickKey) || 0);
          if (!clickedAt) return;
        } catch (_) { return; }
      }
      checking = true;
      fetchVocStatus(DIV).then(function (st) {
        checking = false;
        if (forcePreview) {
          openVocTrackASheet(st && st.ok ? st : { track_a_open: true, remaining_slots: 8, track_a_cap: 8 }, true);
        } else if (st && st.ok && st.track_a_open === true) {
          openVocTrackASheet(st, false);
        }
      }).catch(function () { checking = false; });
    }

    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'visible') maybeTriggerTrackA(false);
    });
    window.addEventListener('pageshow', function () { maybeTriggerTrackA(false); });
    window.addEventListener('focus', function () { maybeTriggerTrackA(false); });

    // Support same-session return on reload or ?internal_check=1&voc_preview=a QA preview
    try {
      var sp = new URLSearchParams((window.location && window.location.search) || '');
      if (sp.get('voc_preview') === 'a' && isInternalOrBotTraffic()) {
        setTimeout(function () { maybeTriggerTrackA(true); }, 350);
      } else {
        setTimeout(function () { maybeTriggerTrackA(false); }, 800);
      }
    } catch (_) {}

    window.__dcTriggerVocTrackA = function (forceFlag) {
      maybeTriggerTrackA(Boolean(forceFlag));
    };
  }

  function initVoiceOf8Collector() {
    injectVocStyles();
    mountVocTrackB();
    setTimeout(mountVocTrackB, 900);
    initVocTrackA();
  }
  /* === DC_VOC_8_END === */

  function boot() {
    injectStyles();
    mountFloatingPill();
    mountDiv1235Addons();
    mountOneTouchShareCard();
    setTimeout(mountOneTouchShareCard, 900);
    initVoiceOf8Collector();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
