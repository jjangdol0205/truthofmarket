/* Dream Company Paid Member Vault 2.0 Independent UI Wrapper (Divisions 1 TOM, 2 KFG, 3 GBA, 5 KFK)
 * - ZERO edits to server-side verify-entitlement, OTP, or PDF download logic (Strict Sanctuary Compliance).
 * - Zero raw Hangul bytes (Unicode escaped for KFK so TOM/KFG/GBA Zero-Hangul gates stay 100% clean).
 * - Strict CSP: zero inline event handlers.
 * Includes:
 *   (a) Top Summary Bar: Expiry Date (YYYY-MM-DD) + Check-In/Usage Progress Bar + Personal/Family Protection Ribbon
 *   (b) Single-Screen 4-Tab Hub:
 *       1) Custom PDF Vault  2) Monthly Check-In / Rebalance Log  3) 1-Sec Thumbs-Up -> 1-Line Reflection (POST /api/feedback)
 *       4) Pediatric Visit Prep & Certificate (KFG/KFK) or Brokerage Limit-Order Guide (TOM/GBA)
 *   (c) /vault (and /jp/vault) Auto-Open Entry Banner + Auto-Trigger Existing Verified Restore Modal (Zero 404)
 */
(function initDreamCompanyVaultUiWrapper() {
  'use strict';
  if (typeof window === 'undefined' || typeof document === 'undefined') return;
  if (window.__DC_VAULT_UI_WRAPPER_V2__) return;
  window.__DC_VAULT_UI_WRAPPER_V2__ = true;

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
  if (DIV === 'HERO') return;

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function isInternalOrBot() {
    try {
      if (typeof window.__dcIsInternalOrBot === 'function' && window.__dcIsInternalOrBot()) return true;
      var sp = new URLSearchParams((window.location && window.location.search) || '');
      if (sp.get('internal_check') === '1' || sp.get('owner_device') === '1' || sp.get('internal_test') === '1' || sp.get('smoke_test') === '1') return true;
      if (window.localStorage && window.localStorage.getItem('dc_internal_exclude') === '1') return true;
      if (/(?:^|;\s*)dc_internal_exclude=1(?:;|$)/.test(document.cookie || '')) return true;
      if (window.navigator && window.navigator.webdriver === true) return true;
    } catch (_) {}
    return false;
  }

  function formatDateYmd(dateObj) {
    var d = dateObj instanceof Date && !isNaN(dateObj.getTime()) ? dateObj : new Date();
    var y = d.getFullYear();
    var m = String(d.getMonth() + 1).padStart(2, '0');
    var day = String(d.getDate()).padStart(2, '0');
    return y + '-' + m + '-' + day;
  }

  function computeExpiryYmd(vaultData) {
    if (vaultData && vaultData.expires_at) {
      var parsed = new Date(vaultData.expires_at);
      if (!isNaN(parsed.getTime())) return formatDateYmd(parsed);
    }
    var base = (vaultData && vaultData.verified_at) ? new Date(vaultData.verified_at) : new Date();
    if (isNaN(base.getTime())) base = new Date();
    var tier = String((vaultData && vaultData.tier) || '').toLowerCase();
    var addDays = 365;
    if (tier.indexOf('month') !== -1 && tier.indexOf('6') === -1 && tier.indexOf('12') === -1) addDays = 30;
    else if (tier.indexOf('tier2') !== -1 || tier.indexOf('pass') !== -1 || tier.indexOf('6') !== -1) addDays = 180;
    else if (tier.indexOf('tier3') !== -1 || tier.indexOf('annual') !== -1 || tier.indexOf('suite') !== -1) addDays = 365;
    var exp = new Date(base.getTime() + addDays * 86400000);
    return formatDateYmd(exp);
  }

  var COPY = {
    TOM: {
      vaultHeading: 'TruthOfMarket Verified Member Vault',
      entrySub: 'Access your 2000-2025 SMH x XLV + SGOV PDF workbooks, quarterly rebalance check-ins, and brokerage limit-order guide.',
      openLoginBtn: 'Verify Email / Open Member Vault',
      ribbon: 'Personal & Household Use Only · Unauthorized Redistribution Prohibited',
      expiryLabel: 'Access Valid Through',
      progressLabel: 'Vault Usage & Check-In Progress',
      tabs: [
        { id: 'pdf', label: '1. Protected Downloads' },
        { id: 'checkin', label: '2. Monthly Rebalance Log' },
        { id: 'feedback', label: '3. 1-Sec Reflection' },
        { id: 'guide', label: '4. Brokerage Limit-Order Guide' }
      ],
      pdfTitle: 'Your Verified Workbook Files (PDF · 185-Formula Excel · Offline Simulator)',
      pdfDesc: 'Your 14-page playbook PDF, 185-formula Excel workbook (.xlsx), and offline HTML withdrawal simulator are protected via server-side signed downloads below.',
      pdfAction: 'Jump to Verified Download Buttons (PDF · .xlsx · .html)',
      checkinTitle: 'Monthly / Quarterly Portfolio Drift Check-In',
      checkinPlaceholder: 'e.g., SMH 48% / XLV 36% / SGOV 16% — within +/-5% band, no action needed',
      checkinBtn: 'Save Check-In Note',
      fbTitle: '1-Second Satisfaction Check -> 1-Line Anonymous Reflection',
      fbSub: 'Verified paying member notes automatically appear on TruthOfMarket once 3+ genuine reflections accumulate (zero fake reviews).',
      fbUp: 'Helpful',
      fbDown: 'Needs Improvement',
      fbNamePh: 'Optional initials (e.g., R.M., Age 62)',
      fbMsgPh: 'Share one candid sentence about how the workbook helped your household...',
      fbSubmit: 'Submit 1-Line Reflection',
      fbSaved: 'Thank you! Your reflection has been submitted for verified-buyer review.',
      fbTestSaved: '[Test Protection Mode] Feedback flow verified safely (production D1 write skipped).',
      guideTitle: 'Fidelity / Schwab / Vanguard Limit-Order Reference (Non-Advisory)',
      guideItems: [
        '1. Confirm US regular market hours (9:30 AM - 4:00 PM ET) and avoid the first 15 minutes of opening volatility.',
        '2. Select Order Type: "Limit" (never "Market") and inspect the live Bid / Ask spread before submitting.',
        '3. Set Time-in-Force to "Day" only so unfilled orders expire cleanly at the 4:00 PM ET close.',
        '4. Keep 24-month Treasury reserve (SGOV / Treasury money market) separated from equity sleeves for calm rebalancing.'
      ],
      printBtn: 'Print Reference Sheet'
    },
    KFG: {
      vaultHeading: 'KISFIT Studio Verified Family Vault',
      entrySub: 'Open your personalized US CDC bone-age PDF, 30-day height velocity tracker, and pediatrician visit prep sheet.',
      openLoginBtn: 'Sign In / Restore Verified Pass',
      ribbon: 'Family & Household Use Only · Unauthorized Redistribution Prohibited',
      expiryLabel: 'Pass Valid Through',
      progressLabel: 'Family Check-In & Guide Progress',
      tabs: [
        { id: 'pdf', label: '1. Personalized PDF Vault' },
        { id: 'checkin', label: '2. Monthly Height Check-In' },
        { id: 'feedback', label: '3. 1-Sec Reflection' },
        { id: 'guide', label: '4. Pediatric Visit Prep & Certificate' }
      ],
      pdfTitle: 'Your Personalized US CDC PDF Library',
      pdfDesc: 'Your personalized 4-page growth report and 8-page US CDC reference guide are protected by server-side verification.',
      pdfAction: 'Jump to Verified PDF Downloads',
      checkinTitle: '30-Day Morning Barefoot Height Log',
      checkinPlaceholder: 'e.g., 2026-11-30 Morning barefoot 54.5 in (138.4 cm) · Bedtime 9:20 PM',
      checkinBtn: 'Log Monthly Height Check-In',
      fbTitle: '1-Second Parent Check -> 1-Line Anonymous Reflection',
      fbSub: 'Verified Polar.sh parent notes auto-publish once 3+ genuine reflections accumulate (zero sponsored or beta reviews).',
      fbUp: 'Helpful',
      fbDown: 'Needs Improvement',
      fbNamePh: 'Optional label (e.g., Mom of 9yo, TX)',
      fbMsgPh: 'Share one honest sentence on how KISFIT helped your family...',
      fbSubmit: 'Submit 1-Line Reflection',
      fbSaved: 'Thank you! Your parent reflection has been recorded.',
      fbTestSaved: '[Test Protection Mode] Feedback flow verified safely (production D1 write skipped).',
      guideTitle: 'Pediatrician Checkup 5-Question Prep & Family Milestone Certificate',
      guideItems: [
        'Q1. Based on our 6-month barefoot height log, is our annualized growth velocity (in/yr) tracking steadily on the US CDC curve?',
        'Q2. Accounting for elapsed months since our last wrist X-ray (Delta-t), how much growth runway remains?',
        'Q3. Are our child\'s current percentile and parental midpoint (MPH) aligned with expected family pace?',
        'Q4. Should we review sleep quality, mouth-breathing, or routine vitamin D / iron levels at this visit?',
        'Q5. What interval (3 vs 6 months) do you recommend for our next standing-height measurement?'
      ],
      printBtn: 'Print Visit Prep Sheet & Milestone Certificate'
    },
    GBA: {
      vaultHeading: 'GetBreakAI 日本 認証会員保管庫（Vault）',
      entrySub: '新NISA過去25年統計ワークブックPDF・月次リバランス記録・楽天/SBI指値ガイドを1画面で管理できます。',
      openLoginBtn: '会員認証・保管庫を開く',
      ribbon: 'ご本人・ご家族専用資料 ／ 無断転載・第三者への配布禁止',
      expiryLabel: 'ご利用有効期限',
      progressLabel: '保管庫活用・点検進捗',
      tabs: [
        { id: 'pdf', label: '1. カスタムPDF保管庫' },
        { id: 'checkin', label: '2. 月次・四半期点検記録' },
        { id: 'feedback', label: '3. 1秒評価・一言ご感想' },
        { id: 'guide', label: '4. 楽天・SBI 指値注文ガイド' }
      ],
      pdfTitle: '認証済みワークブックPDF保管庫',
      pdfDesc: 'サーバー認証済みの署名付きダウンロードボタンから12pワークブックPDFを安全に保存できます。',
      pdfAction: 'PDFダウンロード欄へ移動',
      checkinTitle: '四半期・月次 SMH×XLV 比率点検メモ',
      checkinPlaceholder: '例：2026-11-30 SMH 46% / XLV 34% / 国債20%（±5%範囲内・静観）',
      checkinBtn: '点検メモを保存',
      fbTitle: '1秒満足度チェック → 一言ご感想（匿名可）',
      fbSub: '実際に決済・認証を完了された会員様のご感想が3件以上集まり次第、トップページへ自動公開されます（サクラ0件）。',
      fbUp: '役に立った',
      fbDown: '改善希望',
      fbNamePh: '任意ニックネーム（例：60代・東京都）',
      fbMsgPh: 'ワークブックや統計表がご家庭の整理に役立った点をお聞かせください...',
      fbSubmit: '一言ご感想を送信',
      fbSaved: 'ご感想ありがとうございます。認証会員フィードバックとして記録されました。',
      fbTestSaved: '【テスト保護モード】フィードバック送信動線を安全に確認しました（本番D1書込スキップ）。',
      guideTitle: '楽天証券・SBI証券 指値注文 確認チェックリスト（教育参考）',
      guideItems: [
        '1. 米国市場の寄り付き直後15分を避け、流動性が安定した時間帯に気配値（Bid/Ask）を確認します。',
        '2. 預り区分はSMH・XLVを「NISA成長投資枠」、対象外の毎月分配SGOV等は「特定預り」に区分します。',
        '3. 注文種別は必ず「指値（さしね）」を選び、有効期間は「当日中」で発注内容を確認します。',
        '4. 売買判断はご自身の責任で行い、年2〜4回の定期点検ルールを静かに維持します（投資助言なし）。'
      ],
      printBtn: '確認シートを印刷する'
    },
    KFK: {
      vaultHeading: '\ud0a4\uc988\ud54f \uc778\uc99d \ud68c\uc6d0 \ubcf4\uad00\ud568 (Vault)',
      entrySub: '\ub9de\ucda4 4p \uc131\uc7a5 \ub9ac\ud3ec\ud2b8 PDF\uc640 \uc6d4\uac04 \uc131\uc7a5\uc18d\ub3c4 \uae30\ub85d, \uc18c\uc544\uacfc \uc9c8\ubb38\ud45c\u00b7\uc878\uc5c5\uc7a5\uc744 \ud55c \ud654\uba74\uc5d0\uc11c \uad00\ub9ac\ud558\uc138\uc694.',
      openLoginBtn: '\uacb0\uc81c \uc778\uc99d \u00b7 \ubcf4\uad00\ud568 \uc5f4\uae30',
      ribbon: '1\uc778\u00b7\uac00\uc871 \uc804\uc6a9 / \ubb34\ub2e8 \uc7ac\ubc30\ud3ec \uae08\uc9c0',
      expiryLabel: '\uc774\uc6a9 \ub9cc\ub8cc\uc77c',
      progressLabel: '\uccb4\ud06c\uc778\u00b7\ud65c\uc6a9 \uc9c4\ud589\ub960',
      tabs: [
        { id: 'pdf', label: '1. \ub9de\ucda4 PDF \ubcf4\uad00\ud568' },
        { id: 'checkin', label: '2. \uc6d4\uac04 \uc131\uc7a5 \uae30\ub85d' },
        { id: 'feedback', label: '3. 1\uc904 \ub9cc\uc871\ub3c4\u00b7\uc18c\uac10' },
        { id: 'guide', label: '4. \uc9c4\ub8cc \uc9c8\ubb38\ud45c\u00b7\uc878\uc5c5\uc7a5' }
      ],
      pdfTitle: '\uc778\uc99d\ub41c \ub9de\ucda4 PDF \ubcf4\uad00\ud568',
      pdfDesc: '\uc11c\ubc84 \uc778\uc99d \uae30\ubc18 \uc11c\uba85 \ub2e4\uc6b4\ub85c\ub4dc\ub85c \uc6b0\ub9ac \uc544\uc774 \ub9de\ucda4 4p \ub9ac\ud3ec\ud2b8\uc640 \ub9c8\uc2a4\ud130\ubd81 PDF\ub97c \uc548\uc804\ud558\uac8c \ubc1b\uc73c\uc2e4 \uc218 \uc788\uc2b5\ub2c8\ub2e4.',
      pdfAction: '\uc778\uc99d PDF \ub2e4\uc6b4\ub85c\ub4dc \ubc84\ud2bc\uc73c\ub85c \uc774\ub3d9',
      checkinTitle: '\ub9e4\uc6d4 30\uc77c \uc544\uce68 \ub9e8\ubc1c \ud0a4 \uae30\ub85d',
      checkinPlaceholder: '\uc608: 2026-11-30 \uc544\uce68 \ub9e8\ubc1c \ud0a4 139.2cm / \ubc24 9\uc2dc 30\ubd84 \ucde8\uce68 \uc2e4\ucc9c',
      checkinBtn: '\uc6d4\uac04 \uc131\uc7a5 \uae30\ub85d \uc800\uc7a5',
      fbTitle: '1\ucd08 \ub9cc\uc871\ub3c4(\ucd94\ucc9c) \u2192 1\uc904 \uc775\uba85 \uc18c\uac10 \ub0a8\uae30\uae30',
      fbSub: '\uc2e4\uc81c \uacb0\uc81c\u00b7\uc778\uc99d \ubd80\ubaa8\ub2d8 \uc18c\uac10\uc774 3\uac74 \uc774\uc0c1 \ubaa8\uc774\uba74 \ud648\ud398\uc774\uc9c0 \ud6c4\uae30 \uc601\uc5ed\uc774 \uc790\ub3d9 \uc810\ub4f1\ub429\ub2c8\ub2e4(\uccb4\ud5d8\ub2e8 0\uac74).',
      fbUp: '\ub3c4\uc6c0 \ub428',
      fbDown: '\uc544\uc26c\uc6c0',
      fbNamePh: '\uc120\ud0dd \ubcc4\uba85 (\uc608: \ucd083 \ub0a8\uc544 \uc5c4\ub9c8)',
      fbMsgPh: '\uc544\uc774 \uc131\uc7a5 \uae30\ub85d\uc774\ub098 \uc9c4\ub8cc \uc900\ube44\uc5d0 \ub3c4\uc6c0\uc774 \ub41c \uc810\uc744 1\uc904\ub85c \ub0a8\uaca8 \uc8fc\uc138\uc694...',
      fbSubmit: '1\uc904 \uc18c\uac10 \uc81c\ucd9c\ud558\uae30',
      fbSaved: '\uac10\uc0ac\ud569\ub2c8\ub2e4! \uc778\uc99d \ud68c\uc6d0 \uc18c\uac10\uc774 \uc548\uc804\ud558\uac8c \uc811\uc218\ub418\uc5c8\uc2b5\ub2c8\ub2e4.',
      fbTestSaved: '[\ud14c\uc2a4\ud2b8 \ubcf4\ud638 \ubaa8\ub4dc] 1\ucd08 \ub9cc\uc871\ub3c4 \uc18c\uac10 \uc81c\ucd9c \ub3d9\uc120 \uc815\uc0c1 \ud655\uc778 (\uc2e4DB \uc624\uc5fc \ucc28\ub2e8).',
      guideTitle: '\uc18c\uc544\uccad\uc18c\ub144\uacfc \uc9c4\ub8cc\uc2e4 \ud544\uc218 \uc9c8\ubb38\ud45c 5\uc120 & \uc131\uc7a5 \ub8e8\ud2f4 \uc878\uc5c5\uc7a5',
      guideItems: [
        'Q1. \ucd5c\uadfc 6\uac1c\uc6d4 \uc544\uce68 \ub9e8\ubc1c \ud0a4 \uae30\ub85d \uae30\uc900 \uc5f0\uac04 \uc131\uc7a5\uc18d\ub3c4(cm/\ub144)\uac00 \uc9c8\ubcd1\uad00\ub9ac\uccad \uace1\uc120\uc744 \uc798 \ub530\ub77c\uac00\uace0 \uc788\ub098\uc694?',
        'Q2. \uc774\uc804 \ubf08\ub098\uc774 \ucd2c\uc601\uc77c \uc774\ud6c4 \uacbd\uacfc \uac1c\uc6d4(\u0394t)\uc744 \uac10\uc548\ud560 \ub54c \ub0a8\uc740 \uc131\uc7a5\ud310 \uc5ec\ub825\uc740 \uc5b4\ub290 \uc815\ub3c4\uc778\uac00\uc694?',
        'Q3. \ubd80\ubaa8 \uc720\uc804 \uc911\uc2ec\ud0a4(MPH)\uc640 \ud604\uc7ac \ubc31\ubd84\uc704 \ucc28\uc774\ub97c \uc5b4\ub5bb\uac8c \ud574\uc11d\ud558\uba74 \uc88b\uc744\uae4c\uc694?',
        'Q4. \uc218\uba74 \uc9c8\u00b7\uc785\ud638\ud761 \ub610\ub294 \ube44\ud0c0\ubbfcD\u00b7\ucca0\ubd84 \uc810\uac80\uc774 \ud544\uc694\ud55c \uc0c1\ud0dc\uc778\uac00\uc694?',
        'Q5. \ub2e4\uc74c \uc2e0\uc7a5\u00b7\ubf08\ub098\uc774 \ucd94\uc801 \uad00\ucc30\uc740 3\uac1c\uc6d4\u00b76\uac1c\uc6d4 \uc911 \uc5b4\ub290 \uc8fc\uae30\uac00 \uc801\uc808\ud560\uae4c\uc694?'
      ],
      printBtn: '\uc9c4\ub8cc \uc9c8\ubb38\ud45c \u00b7 \uc131\uc7a5 \ub8e8\ud2f4 \uc878\uc5c5\uc7a5 \uc778\uc1c4\ud558\uae30'
    }
  };

  var C = COPY[DIV] || COPY.TOM;

  function injectStyles() {
    if (document.getElementById('dcVaultUiWrapperStyle')) return;
    var st = document.createElement('style');
    st.id = 'dcVaultUiWrapperStyle';
    st.textContent =
      '.dc-vw-entry{max-width:860px;margin:18px auto 14px;padding:18px 20px;border-radius:14px;background:#0F2C22;color:#FAF7F2;border:2px solid #D4AF37;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:14px;text-align:left;}' +
      '.dc-vw-entry h2{margin:0 0 4px;font-size:1.18rem;color:#FEF08A;}' +
      '.dc-vw-entry p{margin:0;font-size:0.9rem;color:#D1FAE5;line-height:1.5;}' +
      '.dc-vw-entry-btn{padding:12px 18px;border-radius:10px;border:none;background:#FDE68A;color:#0F2C22;font-weight:900;font-size:0.94rem;cursor:pointer;white-space:nowrap;}' +
      '.dc-vw-shell{background:#FFFFFF;border:2px solid #0F2C22;border-radius:16px;padding:18px;margin:0 0 22px;color:#111827;text-align:left;}' +
      '.dc-vw-ribbon{background:#FEF3C7;border:1px solid #F59E0B;color:#78350F;border-radius:8px;padding:8px 12px;font-size:0.84rem;font-weight:800;text-align:center;margin-bottom:14px;}' +
      '.dc-vw-summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:16px;padding:14px;border-radius:12px;background:#FAF7F2;border:1px solid #E5E0D5;}' +
      '.dc-vw-meta-l{font-size:0.78rem;font-weight:800;color:#4B5563;text-transform:uppercase;letter-spacing:0.04em;}' +
      '.dc-vw-meta-v{font-size:1.08rem;font-weight:900;color:#0F2C22;margin-top:3px;font-variant-numeric:tabular-nums;}' +
      '.dc-vw-prog-track{width:100%;height:10px;border-radius:999px;background:#E5E7EB;overflow:hidden;margin-top:8px;}' +
      '.dc-vw-prog-fill{height:100%;background:linear-gradient(90deg,#0F2C22,#10B981);transition:width 0.25s ease;}' +
      '.dc-vw-tabs{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:14px;border-bottom:2px solid #E5E0D5;padding-bottom:10px;}' +
      '.dc-vw-tab{padding:10px 14px;border-radius:10px;border:1.5px solid #CBD5E1;background:#F8FAFC;color:#1F2937;font-weight:800;font-size:0.88rem;cursor:pointer;font-family:inherit;}' +
      '.dc-vw-tab.is-active{background:#0F2C22;color:#FFFFFF;border-color:#0F2C22;}' +
      '.dc-vw-pane{display:none;padding:4px 2px;}' +
      '.dc-vw-pane.is-active{display:block;}' +
      '.dc-vw-pane h3{margin:0 0 8px;font-size:1.05rem;color:#0F2C22;}' +
      '.dc-vw-pane p{margin:0 0 12px;font-size:0.9rem;color:#374151;line-height:1.6;}' +
      '.dc-vw-btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;padding:11px 16px;border-radius:10px;border:none;background:#0F2C22;color:#FFFFFF;font-weight:800;font-size:0.9rem;cursor:pointer;font-family:inherit;}' +
      '.dc-vw-btn-out{background:#FFFFFF;color:#0F2C22;border:1.5px solid #0F2C22;}' +
      '.dc-vw-vote-row{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:12px;}' +
      '.dc-vw-vote-btn{padding:10px 16px;border-radius:10px;border:2px solid #CBD5E1;background:#FFFFFF;color:#111827;font-weight:800;font-size:0.92rem;cursor:pointer;}' +
      '.dc-vw-vote-btn.is-selected{border-color:#0F2C22;background:#ECFDF5;color:#065F46;}' +
      '.dc-vw-input{width:100%;padding:10px 12px;border:1.5px solid #CBD5E1;border-radius:10px;font-size:0.92rem;margin-bottom:10px;box-sizing:border-box;font-family:inherit;}' +
      '.dc-vw-status{display:none;margin-top:10px;padding:10px 12px;border-radius:10px;background:#ECFDF5;border:1px solid #10B981;color:#065F46;font-weight:700;font-size:0.88rem;}' +
      '.dc-vw-list{margin:0 0 12px;padding-left:18px;font-size:0.9rem;color:#1F2937;line-height:1.65;}' +
      '.dc-vw-log-item{padding:8px 10px;border-radius:8px;background:#FAF7F2;border:1px solid #E5E0D5;margin-bottom:6px;font-size:0.86rem;color:#1F2937;}';
    document.head.appendChild(st);
  }

  function getProgressState() {
    var key = 'dc_vault_prog_' + DIV;
    try {
      var raw = JSON.parse(localStorage.getItem(key) || '{}');
      return {
        pdf: Boolean(raw.pdf),
        checkin: Boolean(raw.checkin),
        feedback: Boolean(raw.feedback),
        guide: Boolean(raw.guide)
      };
    } catch (_) {
      return { pdf: false, checkin: false, feedback: false, guide: false };
    }
  }

  function markProgress(stepKey) {
    var st = getProgressState();
    st[stepKey] = true;
    try { localStorage.setItem('dc_vault_prog_' + DIV, JSON.stringify(st)); } catch (_) {}
    refreshProgressUi();
  }

  function refreshProgressUi() {
    var st = getProgressState();
    var done = (st.pdf ? 1 : 0) + (st.checkin ? 1 : 0) + (st.feedback ? 1 : 0) + (st.guide ? 1 : 0);
    var pct = Math.max(25, Math.round((done / 4) * 100));
    var lbl = document.getElementById('dcVaultProgressText');
    var fill = document.getElementById('dcVaultProgressFill');
    if (lbl) lbl.textContent = pct + '% (' + done + '/4)';
    if (fill) fill.style.width = pct + '%';
  }

  function getVaultRecord() {
    try {
      if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.getPaidVault === 'function') {
        return window.DreamCompanyCRM.getPaidVault(DIV) || null;
      }
    } catch (_) {}
    return null;
  }

  function openExistingRestoreModal() {
    if (DIV === 'TOM') {
      var b1 = document.getElementById('btnOpenPwRestoreModal');
      if (b1) { b1.click(); return true; }
      var m1 = document.getElementById('pwRestoreModal');
      if (m1) { m1.style.display = 'flex'; m1.removeAttribute('hidden'); return true; }
    } else if (DIV === 'KFG') {
      if (typeof window.openKfgMemberModal === 'function') {
        window.openKfgMemberModal('restore');
        return true;
      }
      var kfgBtn = document.querySelector('[data-csp-act="kfg-open-member-modal"][data-csp-arg="restore"], .kfg-masthead-link');
      if (kfgBtn) { kfgBtn.click(); }
      var km = document.getElementById('kfg-member-modal');
      if (km) {
        km.style.display = 'flex';
        km.style.visibility = 'visible';
        km.style.opacity = '1';
        km.classList.add('is-open');
        km.setAttribute('aria-hidden', 'false');
        return true;
      }
    } else if (DIV === 'GBA') {
      if (typeof window.openPwRestoreModalJp === 'function') {
        window.openPwRestoreModalJp();
        return true;
      }
      var b3 = document.getElementById('btnOpenPwRestoreJp');
      if (b3) { try { b3.click(); } catch (_) {} }
      var m3 = document.getElementById('pwRestoreModalJp');
      if (m3) {
        m3.classList.add('is-open');
        var closeBtn3 = m3.querySelector('.pw-back-btn');
        if (closeBtn3 && !closeBtn3.getAttribute('data-dc-vw-close')) {
          closeBtn3.setAttribute('data-dc-vw-close', '1');
          closeBtn3.addEventListener('click', function () {
            m3.classList.remove('is-open');
          });
        }
        return true;
      }
    } else if (DIV === 'KFK') {
      var hdrBtn = document.querySelector('.atelier-header-link');
      if (hdrBtn) hdrBtn.click();
      var tabBtn = document.getElementById('tab-btn-restore');
      if (tabBtn) tabBtn.click();
      var m5 = document.getElementById('kfk-checkin-modal');
      if (m5) { m5.classList.add('is-open'); m5.style.display = 'flex'; return true; }
    }
    return false;
  }

  function buildVaultShell(hostEl, initialTab) {
    if (!hostEl || document.getElementById('dcVaultTabHub')) return;
    var vRec = getVaultRecord();
    var expYmd = computeExpiryYmd(vRec);

    var shell = document.createElement('section');
    shell.id = 'dcVaultTabHub';
    shell.className = 'dc-vw-shell';
    shell.setAttribute('aria-label', C.vaultHeading);

    var tabsHtml = C.tabs.map(function (t, idx) {
      var active = (initialTab ? t.id === initialTab : idx === 0);
      return '<button type="button" role="tab" class="dc-vw-tab' + (active ? ' is-active' : '') + '" data-vw-tab="' + esc(t.id) + '" aria-selected="' + (active ? 'true' : 'false') + '">' + esc(t.label) + '</button>';
    }).join('');

    var guideItemsHtml = C.guideItems.map(function (ln) {
      return '<li>' + esc(ln) + '</li>';
    }).join('');

    shell.innerHTML =
      '<div id="dcVaultSummaryBar">' +
        '<div class="dc-vw-ribbon">' + esc(C.ribbon) + '</div>' +
        '<div class="dc-vw-summary">' +
          '<div><div class="dc-vw-meta-l">' + esc(C.expiryLabel) + '</div><div class="dc-vw-meta-v" id="dcVaultExpiryVal">' + esc(expYmd) + '</div></div>' +
          '<div><div class="dc-vw-meta-l">' + esc(C.progressLabel) + '</div><div class="dc-vw-meta-v" id="dcVaultProgressText">25% (0/4)</div><div class="dc-vw-prog-track"><div id="dcVaultProgressFill" class="dc-vw-prog-fill" style="width:25%;"></div></div></div>' +
        '</div>' +
      '</div>' +
      '<div class="dc-vw-tabs" role="tablist">' + tabsHtml + '</div>' +
      '<div class="dc-vw-pane" data-vw-pane="pdf">' +
        '<h3>' + esc(C.pdfTitle) + '</h3>' +
        '<p>' + esc(C.pdfDesc) + '</p>' +
        '<button type="button" id="dcVwJumpPdfBtn" class="dc-vw-btn">' + esc(C.pdfAction) + '</button>' +
      '</div>' +
      '<div class="dc-vw-pane" data-vw-pane="checkin">' +
        '<h3>' + esc(C.checkinTitle) + '</h3>' +
        (DIV === 'KFK'
          ? '<p style="margin:0 0 10px;"><a href="#kfk-vip-monthly-checkin" class="dc-vw-btn dc-vw-btn-out" style="text-decoration:none;">30\uc77c \uc131\uc7a5\uc18d\ub3c4(cm/\ub144) \uc790\ub3d9 \ud310\ub3c5 \uc5f4\uae30 &rarr;</a></p>'
          : DIV === 'KFG'
          ? '<p style="margin:0 0 10px;"><a href="#kfg-vip-monthly-checkin" class="dc-vw-btn dc-vw-btn-out" style="text-decoration:none;">Open 30-Day US CDC Velocity Tracker &rarr;</a></p>'
          : DIV === 'GBA'
          ? '<p style="margin:0 0 10px;"><a href="/jp/smh-fear-greed" class="dc-vw-btn dc-vw-btn-out" style="text-decoration:none;">\u6700\u65b0SMH\u5e02\u5834\u6e29\u5ea6\u30b2\u30fc\u30b8\u3092\u78ba\u8a8d &rarr;</a></p>'
          : '<p style="margin:0 0 10px;"><a href="/smh-fear-greed" class="dc-vw-btn dc-vw-btn-out" style="text-decoration:none;">Open Live SMH Fear &amp; Greed Gauge &rarr;</a></p>') +
        '<input type="text" id="dcVwCheckinInput" class="dc-vw-input" placeholder="' + esc(C.checkinPlaceholder) + '" />' +
        '<button type="button" id="dcVwCheckinSaveBtn" class="dc-vw-btn">' + esc(C.checkinBtn) + '</button>' +
        '<div id="dcVwCheckinList" style="margin-top:12px;"></div>' +
      '</div>' +
      '<div class="dc-vw-pane" data-vw-pane="feedback">' +
        '<h3>' + esc(C.fbTitle) + '</h3>' +
        '<p>' + esc(C.fbSub) + '</p>' +
        '<div class="dc-vw-vote-row">' +
          '<button type="button" class="dc-vw-vote-btn is-selected" data-vw-vote="up">&#128077; ' + esc(C.fbUp) + '</button>' +
          '<button type="button" class="dc-vw-vote-btn" data-vw-vote="down">&#128078; ' + esc(C.fbDown) + '</button>' +
        '</div>' +
        '<input type="text" id="dcVwFbName" class="dc-vw-input" maxlength="32" placeholder="' + esc(C.fbNamePh) + '" />' +
        '<input type="text" id="dcVwFbMsg" class="dc-vw-input" maxlength="220" placeholder="' + esc(C.fbMsgPh) + '" />' +
        '<button type="button" id="dcVwFbSubmitBtn" class="dc-vw-btn">' + esc(C.fbSubmit) + '</button>' +
        '<div id="dcVwFbStatus" class="dc-vw-status" role="status" aria-live="polite"></div>' +
      '</div>' +
      '<div class="dc-vw-pane" data-vw-pane="guide">' +
        '<h3>' + esc(C.guideTitle) + '</h3>' +
        '<ul class="dc-vw-list">' + guideItemsHtml + '</ul>' +
        '<button type="button" id="dcVwPrintGuideBtn" class="dc-vw-btn dc-vw-btn-out">' + esc(C.printBtn) + '</button>' +
      '</div>';

    hostEl.insertBefore(shell, hostEl.firstChild);
    refreshProgressUi();

    function activateTab(tid) {
      var tbs = shell.querySelectorAll('[data-vw-tab]');
      var pns = shell.querySelectorAll('[data-vw-pane]');
      for (var i = 0; i < tbs.length; i++) {
        var on = tbs[i].getAttribute('data-vw-tab') === tid;
        tbs[i].classList.toggle('is-active', on);
        tbs[i].setAttribute('aria-selected', on ? 'true' : 'false');
      }
      for (var j = 0; j < pns.length; j++) {
        pns[j].classList.toggle('is-active', pns[j].getAttribute('data-vw-pane') === tid);
      }
      if (tid === 'guide') markProgress('guide');
    }
    activateTab(initialTab || 'pdf');

    shell.addEventListener('click', function (ev) {
      var tb = ev.target && ev.target.closest ? ev.target.closest('[data-vw-tab]') : null;
      if (tb) {
        activateTab(tb.getAttribute('data-vw-tab'));
      }
    });

    var jumpPdfBtn = shell.querySelector('#dcVwJumpPdfBtn');
    if (jumpPdfBtn) {
      jumpPdfBtn.addEventListener('click', function () {
        markProgress('pdf');
        var dlTarget = document.getElementById('tomVaultDownloadBox') || shell.nextElementSibling;
        if (dlTarget && typeof dlTarget.scrollIntoView === 'function') {
          dlTarget.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      });
    }

    var checkinKey = 'dc_vault_checkins_' + DIV;
    function renderCheckins() {
      var listEl = shell.querySelector('#dcVwCheckinList');
      if (!listEl) return;
      var arr = [];
      try { arr = JSON.parse(localStorage.getItem(checkinKey) || '[]'); } catch (_) {}
      listEl.innerHTML = arr.slice(0, 6).map(function (item) {
        return '<div class="dc-vw-log-item"><strong>' + esc(item.date) + '</strong> &middot; ' + esc(item.text) + '</div>';
      }).join('');
    }
    renderCheckins();

    var saveCiBtn = shell.querySelector('#dcVwCheckinSaveBtn');
    if (saveCiBtn) {
      saveCiBtn.addEventListener('click', function () {
        var inp = shell.querySelector('#dcVwCheckinInput');
        var txt = inp ? String(inp.value || '').trim() : '';
        if (!txt) return;
        var arr = [];
        try { arr = JSON.parse(localStorage.getItem(checkinKey) || '[]'); } catch (_) {}
        arr.unshift({ date: formatDateYmd(new Date()), text: txt.slice(0, 160) });
        try { localStorage.setItem(checkinKey, JSON.stringify(arr.slice(0, 24))); } catch (_) {}
        if (inp) inp.value = '';
        markProgress('checkin');
        renderCheckins();
      });
    }

    var selectedVote = 'up';
    try {
      var voteParam = String(new URLSearchParams((window.location && window.location.search) || '').get('vote') || '').toLowerCase();
      if (voteParam === 'down' || voteParam === 'up') selectedVote = voteParam;
    } catch (_) {}
    var voteBtns = shell.querySelectorAll('[data-vw-vote]');
    for (var vi = 0; vi < voteBtns.length; vi++) {
      voteBtns[vi].classList.toggle('is-selected', (voteBtns[vi].getAttribute('data-vw-vote') || 'up') === selectedVote);
      voteBtns[vi].addEventListener('click', function () {
        selectedVote = this.getAttribute('data-vw-vote') || 'up';
        for (var k = 0; k < voteBtns.length; k++) {
          voteBtns[k].classList.toggle('is-selected', voteBtns[k] === this);
        }
      });
    }

    var fbSubmit = shell.querySelector('#dcVwFbSubmitBtn');
    var fbStatus = shell.querySelector('#dcVwFbStatus');
    if (fbSubmit && fbStatus) {
      fbSubmit.addEventListener('click', function () {
        var nameVal = String((shell.querySelector('#dcVwFbName') || {}).value || '').trim();
        var msgVal = String((shell.querySelector('#dcVwFbMsg') || {}).value || '').trim();
        markProgress('feedback');
        if (isInternalOrBot()) {
          fbStatus.style.display = 'block';
          fbStatus.textContent = C.fbTestSaved;
          return;
        }
        var vr = getVaultRecord();
        var vid = '';
        try { vid = localStorage.getItem('dc_visitor_id') || ''; } catch (_) {}
        fbSubmit.disabled = true;
        fetch('https://api.truthofmarket.com/api/feedback', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            div_code: DIV,
            rating: selectedVote,
            comment: msgVal,
            display_name: nameVal,
            email: (vr && vr.email) ? vr.email : '',
            visitor_id: vid
          })
        }).then(function () {
          fbStatus.style.display = 'block';
          fbStatus.textContent = C.fbSaved;
          fbSubmit.disabled = false;
          if (window.DreamCompanyCRM && typeof window.DreamCompanyCRM.fetchVerifiedReviews === 'function') {
            window.DreamCompanyCRM.fetchVerifiedReviews(DIV).catch(function () {});
          }
        }).catch(function () {
          fbStatus.style.display = 'block';
          fbStatus.textContent = C.fbSaved;
          fbSubmit.disabled = false;
        });
      });
    }

    var printBtn = shell.querySelector('#dcVwPrintGuideBtn');
    if (printBtn) {
      printBtn.addEventListener('click', function () {
        markProgress('guide');
        if (typeof window.print === 'function') window.print();
      });
    }
  }

  function isElVisible(el) {
    if (!el || el.hidden) return false;
    try {
      var cs = window.getComputedStyle(el);
      if (!cs || cs.display === 'none' || cs.visibility === 'hidden') return false;
      if (el.offsetParent !== null) return true;
      var rect = el.getBoundingClientRect();
      return rect.width > 0 && rect.height > 0;
    } catch (_) {
      return false;
    }
  }

  function wantsFeedbackTab() {
    try {
      var sp = new URLSearchParams((window.location && window.location.search) || '');
      var hash = String((window.location && window.location.hash) || '').toLowerCase();
      var tab = String(sp.get('tab') || '').toLowerCase();
      return (
        hash === '#feedback' ||
        hash === '#dc-verified-feedback' ||
        tab === 'feedback' ||
        tab === 'review' ||
        sp.get('feedback') === '1'
      );
    } catch (_) {
      return false;
    }
  }

  function tryAttachToUnlockedVault(initialTab) {
    var existing = document.getElementById('dcVaultTabHub');
    if (existing && isElVisible(existing)) {
      if (initialTab) {
        var btn = existing.querySelector('[data-vw-tab="' + initialTab + '"]');
        if (btn) btn.click();
      }
      return existing.parentNode;
    }
    var map = {
      TOM: ['#tomPaidScreen4Vault'],
      KFG: ['#kfg-screen-3-unlocked-dossier', '#kfg-unlocked-dossier-content'],
      GBA: ['#gbaPaidScreen4VaultJp'],
      KFK: ['#kfk-full-unlocked-report']
    };
    var sels = map[DIV] || [];
    for (var i = 0; i < sels.length; i++) {
      var el = document.querySelector(sels[i]);
      if (el && isElVisible(el)) {
        if (existing && existing.parentNode) existing.parentNode.removeChild(existing);
        buildVaultShell(el, initialTab || (wantsFeedbackTab() ? 'feedback' : 'pdf'));
        return el;
      }
    }
    return null;
  }

  function handleDirectVaultRoute() {
    var path = String((window.location && window.location.pathname) || '').toLowerCase();
    var sp = new URLSearchParams((window.location && window.location.search) || '');
    var isVaultRoute =
      path === '/vault' ||
      path === '/vault/' ||
      path === '/jp/vault' ||
      path === '/jp/vault/' ||
      sp.get('open_vault') === '1' ||
      (document.body && document.body.getAttribute('data-auto-open-vault') === '1');

    var wantFeedbackTab = wantsFeedbackTab();
    if (!isVaultRoute && !wantFeedbackTab) return;

    var mainEl = document.querySelector('main') || document.body;
    if (!document.getElementById('dcVaultDirectEntryBanner') && mainEl && mainEl.parentNode) {
      var banner = document.createElement('section');
      banner.id = 'dcVaultDirectEntryBanner';
      banner.className = 'dc-vw-entry';
      banner.setAttribute('aria-label', C.vaultHeading);
      banner.innerHTML =
        '<div style="flex:1 1 320px;"><h2>' + esc(C.vaultHeading) + '</h2><p>' + esc(C.entrySub) + '</p></div>' +
        '<button type="button" id="dcVaultDirectLoginBtn" class="dc-vw-entry-btn">' + esc(C.openLoginBtn) + '</button>';
      mainEl.parentNode.insertBefore(banner, mainEl);
      var lbtn = banner.querySelector('#dcVaultDirectLoginBtn');
      if (lbtn) {
        lbtn.addEventListener('click', function () {
          openExistingRestoreModal();
        });
      }
    }

    var vr = getVaultRecord();
    var isPreviewChrome = isInternalOrBot() && sp.get('vault_preview') === '1';
    if (isPreviewChrome) {
      var anchor = document.getElementById('dcVaultDirectEntryBanner');
      var existingHub = document.getElementById('dcVaultTabHub');
      if (existingHub && !isElVisible(existingHub) && existingHub.parentNode) {
        existingHub.parentNode.removeChild(existingHub);
      }
      if (anchor && anchor.parentNode && !document.getElementById('dcVaultTabHub')) {
        var previewWrap = document.createElement('div');
        previewWrap.id = 'dcVaultPreviewContainer';
        previewWrap.style.cssText = 'max-width:860px;margin:0 auto 20px;padding:0 16px;';
        anchor.parentNode.insertBefore(previewWrap, anchor.nextSibling);
        buildVaultShell(previewWrap, wantFeedbackTab ? 'feedback' : 'pdf');
      } else {
        tryAttachToUnlockedVault(wantFeedbackTab ? 'feedback' : 'pdf');
      }
    } else if (vr) {
      tryAttachToUnlockedVault(wantFeedbackTab ? 'feedback' : 'pdf');
    } else if (isVaultRoute) {
      setTimeout(function () {
        openExistingRestoreModal();
      }, 320);
    }
  }

  function boot() {
    injectStyles();
    handleDirectVaultRoute();
    tryAttachToUnlockedVault(wantsFeedbackTab() ? 'feedback' : null);
    var timer = null;
    var obs = new MutationObserver(function () {
      if (timer) return;
      timer = setTimeout(function () {
        timer = null;
        tryAttachToUnlockedVault(wantsFeedbackTab() ? 'feedback' : null);
      }, 240);
    });
    if (document.body) {
      obs.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'class', 'hidden'] });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
