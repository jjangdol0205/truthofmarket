/**
 * Dream Company OWASP 2025 Edge Security, Paywall Guard & Fail-Open CRO Slot SSR Middleware (TOM — Division 1)
 * - Blocks direct public access to paid vault PDFs, retired GAS configs, dotfiles, lockfiles, and retired legacy APIs.
 * - For GET / only: applies Sanctuary-safe text-only (html:false) Edge HTMLRewriter slots from R2 with 450ms Fail-Open timeout.
 */
const BLOCKED_EXACT = new Set([
  '/hq-mailing-endpoint.json',
  '/jp/hq-mailing-endpoint.json',
  '/assets/downloads/kfg_cdc_growth_guide.pdf',
  '/assets/downloads/tom_master_workbook_2000_2025_14p.pdf',
  '/jp/downloads/gba_jp_nisa_workbook_full.pdf',
  '/assets/downloads/kfk_tier1_masterbook.pdf',
  '/assets/downloads/kfk_tier2_fullpackage.pdf',
  '/samples/kidsfit_master_guide_17p.pdf',
  '/package.json',
  '/package-lock.json',
  '/pnpm-lock.yaml',
  '/yarn.lock',
  '/docker-compose.yml',
  '/.env',
  '/.npmrc',
  '/.yarnrc.yml',
]);

const BLOCKED_PREFIXES = [
  '/.git',
  '/api/lemonsqueezy',
  '/api/cloud-sync',
  '/api/auth/',
  '/api/stocks',
  '/api/backtest',
  '/api/research',
  '/products/',
  '/stocks',
  '/compare',
  '/pro-swing',
];

const R2_CRO_BASE = 'https://pub-c1592ad8d860431c9bf3d4dd12c228ef.r2.dev/cro';
const ALLOWED_DENSITY = new Set(['cro-pad-compact', 'cro-pad-airy']);
const SLOT_SELECTORS_TOM = [
  ['hero_h1', 'h1.pw-serif-h1'],
  ['cta_primary', '#btnStartPwStepUp'],
  ['cta_bottom', '#btnStartPwStepUpBottom'],
  ['gate_cta', '#btnPwGateSubmit'],
  ['pricing_h2', '#pwPricingHeadline'],
  ['pricing_sub', '#pwPricingSubcopy'],
];

async function fetchLatestSmhFgJson(context, url) {
  try {
    if (!context || !context.env || !context.env.ASSETS || typeof context.env.ASSETS.fetch !== 'function') {
      return null;
    }
    const jsonUrl = new URL('/data/smh_fg_latest.json', url);
    const r = await context.env.ASSETS.fetch(new Request(jsonUrl.toString(), {
      method: 'GET',
      headers: { Accept: 'application/json' },
    }));
    if (!r || !r.ok) return null;
    const d = await r.json();
    if (!d || typeof d.score !== 'number' || !Number.isFinite(d.score) || !d.as_of_date) {
      return null;
    }
    return d;
  } catch (_) {
    return null;
  }
}

function buildSmhFgStrings(d) {
  if (!d || typeof d !== 'object') return null;
  const asOf = String(d.as_of_date || '').replace(/[^0-9\-]/g, '').slice(0, 10);
  if (!asOf) return null;
  const scNum = Math.max(0, Math.min(100, Number(d.score)));
  const scStr = scNum.toFixed(1);
  const labelEn = String(d.label_en || 'Neutral').replace(/[<>]/g, '').replace(/[\uAC00-\uD7A3]/g, '').trim() || 'Neutral';
  const prices = (d.prices && typeof d.prices === 'object') ? d.prices : {};
  const smhP = (typeof prices.SMH === 'number' && Number.isFinite(prices.SMH)) ? `$${prices.SMH.toFixed(2)}` : '';
  const xlvP = (typeof prices.XLV === 'number' && Number.isFinite(prices.XLV)) ? `$${prices.XLV.toFixed(2)}` : '';
  const sgovP = (typeof prices.SGOV === 'number' && Number.isFinite(prices.SGOV)) ? `$${prices.SGOV.toFixed(2)}` : '';
  const sgovY = (typeof d.sgov_yield_12m_pct === 'number' && Number.isFinite(d.sgov_yield_12m_pct))
    ? ` (${d.sgov_yield_12m_pct.toFixed(2)}%)`
    : '';
  const priceLine = (smhP && xlvP)
    ? `SMH ${smhP} | XLV ${xlvP}${sgovP ? ` | SGOV ${sgovP}${sgovY}` : ''}`
    : '';
  return {
    asOf,
    liveTempText: `Data As Of: ${asOf} | SMH Fear & Greed: ${scStr} / 100 (${labelEn}) \u2192`,
    miniDate: `US Close ${asOf}`,
    miniScore: `${scStr} / 100`,
    miniLabel: labelEn,
    miniPrice: priceLine,
    markerLeftPct: `${scStr}%`,
  };
}

async function fetchCroSlotConfig(div, previewId, bypassCache) {
  const ctrl = new AbortController();
  const timeoutMs = (previewId || bypassCache) ? 2500 : 1200;
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const targetUrl = previewId
      ? `${R2_CRO_BASE}/${div}_staging_${previewId}.json?nc=${Date.now()}`
      : (bypassCache
          ? `${R2_CRO_BASE}/${div}_active.json?nc=${Date.now()}`
          : `${R2_CRO_BASE}/${div}_active.json`);
    const opts = {
      signal: ctrl.signal,
      headers: { Accept: 'application/json' },
    };
    if (previewId || bypassCache) {
      opts.cf = { cacheTtl: 0 };
    } else {
      opts.cf = { cacheTtl: 30, cacheEverything: true };
    }
    const r = await fetch(targetUrl, opts);
    if (!r || !r.ok) return null;
    const j = await r.json();
    if (!j || typeof j !== 'object') return null;
    return j;
  } catch (_) {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

export async function onRequest(context) {
  const url = new URL(context.request.url);
  if (url.hostname.toLowerCase() === 'www.truthofmarket.com') {
    return Response.redirect('https://truthofmarket.com' + url.pathname + url.search, 301);
  }
  const p = url.pathname.toLowerCase();

  // Consolidate legacy duplicate proof essays to canonical 2026-11-26 clean URL (301)
  if (
    p === '/insights/tom-s2-proof-2026-11-23' ||
    p === '/insights/tom-s2-proof-2026-11-23.html' ||
    p === '/insights/tom-s2-proof-2026-11-25' ||
    p === '/insights/tom-s2-proof-2026-11-25.html'
  ) {
    return Response.redirect('https://truthofmarket.com/insights/tom-s2-proof-2026-11-26', 301);
  }

  // Permanent 301 redirect from legacy /semi-fear-greed path to canonical /smh-fear-greed
    // GSC-FIX-02: Redirect retired 2026-12-07 RMD note and legacy /article/* & /preset/* 404s cleanly (301)
  if (p === '/insights/tom-dec-rmd-sgov-2026-12-07' || p === '/insights/tom-dec-rmd-sgov-2026-12-07.html') {
    return Response.redirect('https://truthofmarket.com/tools/rmd-sgov-buffer', 301);
  }
  if (p.startsWith('/article/')) {
    return Response.redirect('https://truthofmarket.com/insights/', 301);
  }
  if (p.startsWith('/preset/')) {
    return Response.redirect('https://truthofmarket.com/', 301);
  }

  if (p === '/semi-fear-greed' || p === '/semi-fear-greed.html' || p === '/semi-fear-greed/') {
    return Response.redirect('https://truthofmarket.com/smh-fear-greed', 301);
  }

  // Member Vault direct entry (/vault -> 200 OK auto-open verified restore modal or unlocked Vault)
  if (context.request.method === 'GET' && (p === '/vault' || p === '/vault/' || p === '/vault.html')) {
    const assetUrl = new URL('/', url);
    const baseResp = await context.env.ASSETS.fetch(new Request(assetUrl.toString(), context.request));
    if (baseResp && baseResp.status === 200) {
      const rw = new HTMLRewriter()
        .on('head', {
          element(el) {
            el.append('<meta name="robots" content="noindex, nofollow">', { html: true });
          },
        })
        .on('body', {
          element(el) {
            el.setAttribute('data-auto-open-vault', '1');
          },
        })
        .transform(baseResp);
      const vh = new Headers(rw.headers);
      vh.set('X-Robots-Tag', 'noindex, nofollow');
      vh.set('Cache-Control', 'no-store, max-age=0');
      return new Response(rw.body, { status: 200, headers: vh });
    }
  }

  const isBlockedDotfile = p.startsWith('/.') && !p.startsWith('/.well-known/');
  const isBlockedPrefix = BLOCKED_PREFIXES.some((pre) => p === pre || p.startsWith(pre + '/') || (pre.endsWith('/') && p.startsWith(pre)));
  if (BLOCKED_EXACT.has(p) || isBlockedDotfile || isBlockedPrefix) {
    return new Response('410 Gone', {
      status: 410,
      headers: {
        'Content-Type': 'text/plain; charset=utf-8',
        'Cache-Control': 'no-store, no-cache, must-revalidate, max-age=0',
        'X-Content-Type-Options': 'nosniff',
        'X-Frame-Options': 'DENY',
        'X-Robots-Tag': 'noindex, nofollow',
      },
    });
  }

  let resp = await context.next();

  // Global Division 1 (TOM) Pinterest domain verification env slot (injected ONLY when env var is set)
  const pinVerifyTom = String((context.env && context.env.PINTEREST_DOMAIN_VERIFY_TOM) || '').replace(/[^A-Za-z0-9_-]/g, '').trim();
  const baseCt = String(resp.headers.get('Content-Type') || '').toLowerCase();
  if (pinVerifyTom && context.request.method === 'GET' && resp.status === 200 && baseCt.includes('text/html')) {
    resp = new HTMLRewriter()
      .on('head', {
        element(el) {
          el.append(`<meta name="p:domain_verify" content="${pinVerifyTom}">`, { html: true });
        },
      })
      .transform(resp);
  }

  // Fail-Open Edge Live SMH F&G HTML Sync + CRO Slot SSR — strictly GET / or /index.html returning 200 text/html only
  if (context.request.method !== 'GET' || (p !== '/' && p !== '/index.html')) {
    return resp;
  }
  const ct = String(resp.headers.get('Content-Type') || '').toLowerCase();
  if (resp.status !== 200 || !ct.includes('text/html')) {
    return resp;
  }

  const rawPreview = String(url.searchParams.get('cro_preview') || '').trim();
  const previewId = /^[A-Za-z0-9_\-]{4,64}$/.test(rawPreview) ? rawPreview : '';
  const bypassCache = Boolean(
    previewId ||
    url.searchParams.has('nocache') ||
    String(context.request.headers.get('Cache-Control') || '').toLowerCase().includes('no-cache')
  );

  const [smhFgData, cfg] = await Promise.all([
    fetchLatestSmhFgJson(context, url),
    fetchCroSlotConfig('TOM', previewId, bypassCache),
  ]);

  const fgStrings = buildSmhFgStrings(smhFgData);
  const slots = (cfg && cfg.slots && typeof cfg.slots === 'object') ? cfg.slots : {};
  const density = (cfg && ALLOWED_DENSITY.has(String(cfg.density || ''))) ? String(cfg.density) : '';
  const expId = cfg ? String(cfg.active_exp_id || '').replace(/[^A-Za-z0-9_,\-]/g, '').slice(0, 100) : '';
  const hasAnySlot = SLOT_SELECTORS_TOM.some(([k]) => typeof slots[k] === 'string' && slots[k].trim().length >= 3);

  if (!fgStrings && !hasAnySlot && !density) {
    return resp;
  }

  try {
    let rewriter = new HTMLRewriter();

    // 1) Permanent Fail-Open Live SMH Fear & Greed SSR Sync (prevents stale pre-JS HTML dates/prices)
    if (fgStrings) {
      rewriter = rewriter
        .on('#tomLiveTempText', {
          element(el) {
            el.setInnerContent(fgStrings.liveTempText, { html: false });
          },
        })
        .on('#tomMiniFgDate', {
          element(el) {
            el.setInnerContent(fgStrings.miniDate, { html: false });
          },
        })
        .on('#tomMiniFgScore', {
          element(el) {
            el.setInnerContent(fgStrings.miniScore, { html: false });
          },
        })
        .on('#tomMiniFgLabel', {
          element(el) {
            el.setInnerContent(fgStrings.miniLabel, { html: false });
          },
        })
        .on('#tomMiniFgMarker', {
          element(el) {
            const st = String(el.getAttribute('style') || '');
            if (/(left\s*:\s*)[\d.]+%/i.test(st)) {
              el.setAttribute('style', st.replace(/(left\s*:\s*)[\d.]+%/i, `$1${fgStrings.markerLeftPct}`));
            }
          },
        });
      if (fgStrings.miniPrice) {
        rewriter = rewriter.on('#tomMiniFgPrice', {
          element(el) {
            el.setInnerContent(fgStrings.miniPrice, { html: false });
          },
        });
      }
    }

    // 2) Optional Edge CRO Slots (when R2 config is active)
    if (expId) {
      rewriter = rewriter.on('head', {
        element(el) {
          el.append(`<meta name="dc-cro-exp" content="${expId}">`, { html: true });
        },
      });
    }
    if (density) {
      rewriter = rewriter.on('body', {
        element(el) {
          el.setAttribute('data-cro-density', density);
        },
      });
    }
    for (const [slotKey, selector] of SLOT_SELECTORS_TOM) {
      const val = typeof slots[slotKey] === 'string' ? slots[slotKey].trim() : '';
      if (val && val.length <= 220 && !/[<>]/.test(val) && !/[\uAC00-\uD7A3]/.test(val)) {
        rewriter = rewriter.on(selector, {
          element(el) {
            el.setInnerContent(val, { html: false });
          },
        });
      }
    }
    const transformed = rewriter.transform(resp);
    const outHeaders = new Headers(transformed.headers);
    if (fgStrings) outHeaders.set('X-TOM-FG-Sync', fgStrings.asOf);
    if (expId) outHeaders.set('X-DC-CRO-Exp', expId);
    if (previewId) outHeaders.set('Cache-Control', 'no-store, max-age=0');
    return new Response(transformed.body, {
      status: transformed.status,
      statusText: transformed.statusText,
      headers: outHeaders,
    });
  } catch (_) {
    return resp;
  }
}
