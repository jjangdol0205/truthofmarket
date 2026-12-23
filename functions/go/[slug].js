/**
 * Cloudflare Pages Function: /go/[slug] (TOM - https://truthofmarket.com)
 * 1) SNS preview crawlers (facebookexternalhit, Meta-ExternalAgent, Facebot, Twitterbot, LinkedInBot, kakaotalk-scrap)
 *    receive HTTP 200 lightweight Open Graph HTML (Cache-Control: public, max-age=300, Vary: User-Agent, no X-Robots-Tag)
 *    without polluting real-user D1 click logs.
 * 2) Normal visitors, Googlebot, and Bingbot receive an immediate 302 redirect (0ms blocking latency) to a fixed
 *    same-origin destination with clean internal GA4 UTM + X-Robots-Tag: noindex, nofollow + Cache-Control: no-store.
 * 3) Non-blocking async telemetry via context.waitUntil -> https://api.truthofmarket.com/api/track-go
 *    with explicit `is_test` guard (?internal_test=1 or X-Internal-Test: 1) & `utm_content` passthrough.
 * Security: Strict same-origin allowlist (zero open redirect).
 */
const SITE_KEY = "TOM";
const SNS_PREVIEW_UA_RE = /facebookexternalhit|meta-externalagent|facebot|twitterbot|linkedinbot|kakaotalk-scrap/i;
const TOOL_ALIAS_MAP = {
  "t-4pct": "4-percent-rule-bear-market-start",
  "t-crash": "first-year-crash-survival",
  "t-swr": "safe-withdrawal-rate-crash-tester",
  "t-rmd": "rmd-sgov-buffer",
  "t-sweep": "sgov-cash-sweep-drag-calculator",
  "t-smhxlv": "smh-xlv-drawdown-recovery-calculator",
  "t-irmaa": "irmaa-2026-bracket-cliff",
  "t-irmaa63": "medicare-irmaa-property-sale-63",
  "t-r62": "retire-at-62-401k-withdrawal",
  "t-rule55": "rule-of-55-401k-bridge",
  "t-aca58": "retire-at-58-aca-subsidy-bridge",
  "t-roth62": "roth-conversion-ladder-62",
  "t-rothb": "roth-conversion-ladder-bracket-estimator",
  "t-ss2": "social-security-62-vs-67-breakeven",
  "t-ss3": "social-security-62-vs-67-vs-70-breakeven",
  "t-health": "retirement-healthcare-inflation-after-60",
  "t-div": "dividend-trap-vs-total-return-buffer",
  "t-tladder": "treasury-ladder-vs-sgov-yield",
  "t-pension": "pension-lump-sum-vs-annuity-calculator",
  "t-couple": "couple-retirement-longevity-gap-planner"
};
const ALLOWED_TOOL_SLUGS = Object.create(null);
Object.keys(TOOL_ALIAS_MAP).forEach((k) => {
  ALLOWED_TOOL_SLUGS[TOOL_ALIAS_MAP[k]] = true;
});
const TOOL_PASSTHROUGH_SLUGS = {
  "threads": true,
  "yt": true,
  "ig": true
};
const SLUG_MAP = {
  "yt": "https://truthofmarket.com/?utm_source=youtube&utm_medium=video&utm_campaign=go_yt",
  "yt-a": "https://truthofmarket.com/?utm_source=youtube&utm_medium=video&utm_campaign=go_yt&utm_content=slot_a_realui",
  "yt-b": "https://truthofmarket.com/?utm_source=youtube&utm_medium=video&utm_campaign=go_yt&utm_content=slot_b_flowchar",
  "yt-fg": "https://truthofmarket.com/smh-fear-greed?utm_source=youtube&utm_medium=video&utm_campaign=go_yt_fg",
  "yt-fg-a": "https://truthofmarket.com/smh-fear-greed?utm_source=youtube&utm_medium=video&utm_campaign=go_yt_fg&utm_content=slot_a_realui",
  "yt-fg-b": "https://truthofmarket.com/smh-fear-greed?utm_source=youtube&utm_medium=video&utm_campaign=go_yt_fg&utm_content=slot_b_flowchar",
  "yt-sample": "https://truthofmarket.com/assets/downloads/tom_sample_2p.pdf",
  "yt-guides": "https://truthofmarket.com/guides/?utm_source=youtube&utm_medium=video&utm_campaign=go_yt_guides",
  "ig": "https://truthofmarket.com/?utm_source=instagram&utm_medium=social&utm_campaign=go_ig",
  "ig-b": "https://truthofmarket.com/?utm_source=instagram&utm_medium=social&utm_campaign=go_ig&utm_content=slot_b_flowchar",
  "pin": "https://truthofmarket.com/?utm_source=pinterest&utm_medium=social&utm_campaign=go_pin",
  "pin-fg": "https://truthofmarket.com/smh-fear-greed?utm_source=pinterest&utm_medium=social&utm_campaign=go_pin-fg",
  "pin-guides": "https://truthofmarket.com/guides/?utm_source=pinterest&utm_medium=social&utm_campaign=go_pin-guides",
  "pin-sample": "https://truthofmarket.com/assets/downloads/tom_sample_2p.pdf",
  "pin-rmd": "https://truthofmarket.com/tools/rmd-sgov-buffer?utm_source=pinterest&utm_medium=social&utm_campaign=go_pin-rmd",
  "bsky": "https://truthofmarket.com/?utm_source=bluesky&utm_medium=social&utm_campaign=go_bsky",
  "bsky-card": "https://truthofmarket.com/?utm_source=bluesky&utm_medium=social&utm_campaign=go_bsky_card&utm_content=bsky_card",
  "bsky-reply": "https://truthofmarket.com/?utm_source=bluesky&utm_medium=social&utm_campaign=go_bsky_reply&utm_content=bsky_reply",
  "threads": "https://truthofmarket.com/?utm_source=threads&utm_medium=social&utm_campaign=go_threads",
  "threads-tools": "https://truthofmarket.com/tools/?utm_source=threads&utm_medium=social&utm_campaign=go_threads_tools",
  "t-tools": "https://truthofmarket.com/tools/?utm_source=go_link&utm_medium=referral&utm_campaign=go_t_tools",
  "x": "https://truthofmarket.com/?utm_source=x&utm_medium=social&utm_campaign=go_x",
  "pdf": "https://truthofmarket.com/?utm_source=sample_pdf&utm_medium=pdf&utm_campaign=go_pdf#tom-retirement-architect",
  "pdf-pass": "https://truthofmarket.com/?utm_source=sample_pdf&utm_medium=pdf&utm_campaign=go_pdf_pass#pricing",
  "share": "https://truthofmarket.com/?utm_source=share_card&utm_medium=referral&utm_campaign=go_share"
};
const DEFAULT_PREFIX = "https://truthofmarket.com/?utm_source=go_link&utm_medium=referral&utm_campaign=";

function resolveDest(rawSlug, reqUrl) {
  const raw = String(rawSlug || 'yt').toLowerCase().trim();
  const slug = /^[a-z0-9_-]{1,32}$/.test(raw) ? raw : 'yt';
  let baseDest = '';
  if (Object.prototype.hasOwnProperty.call(TOOL_ALIAS_MAP, slug)) {
    const toolSlug = TOOL_ALIAS_MAP[slug];
    baseDest = `https://truthofmarket.com/tools/${toolSlug}?utm_source=go_link&utm_medium=referral&utm_campaign=go_${encodeURIComponent(slug.replace(/-/g, '_'))}`;
  } else if (Object.prototype.hasOwnProperty.call(SLUG_MAP, slug)) {
    baseDest = SLUG_MAP[slug];
  } else if (slug === 'pin' || slug.startsWith('pin-')) {
    baseDest = `https://truthofmarket.com/?utm_source=pinterest&utm_medium=social&utm_campaign=go_${encodeURIComponent(slug)}`;
  } else {
    baseDest = DEFAULT_PREFIX + encodeURIComponent(slug);
  }
  try {
    const destUrl = new URL(baseDest);
    if (destUrl.origin !== 'https://truthofmarket.com') {
      return { slug, dest: DEFAULT_PREFIX + encodeURIComponent(slug) };
    }
    if (reqUrl && reqUrl.searchParams) {
      if (Object.prototype.hasOwnProperty.call(TOOL_PASSTHROUGH_SLUGS, slug)) {
        const toolRaw = String(reqUrl.searchParams.get('tool') || '').toLowerCase().trim();
        let resolvedTool = '';
        if (toolRaw && Object.prototype.hasOwnProperty.call(ALLOWED_TOOL_SLUGS, toolRaw)) {
          resolvedTool = toolRaw;
        } else if (toolRaw && Object.prototype.hasOwnProperty.call(TOOL_ALIAS_MAP, toolRaw)) {
          resolvedTool = TOOL_ALIAS_MAP[toolRaw];
        }
        if (resolvedTool) {
          destUrl.pathname = `/tools/${resolvedTool}`;
        }
      }
      const cParam = String(reqUrl.searchParams.get('c') || '').trim();
      if (cParam && /^[a-zA-Z0-9_-]{1,64}$/.test(cParam) && !destUrl.pathname.endsWith('.pdf')) {
        destUrl.searchParams.set('utm_content', cParam);
      }
    }
    if (destUrl.origin !== 'https://truthofmarket.com') {
      return { slug, dest: DEFAULT_PREFIX + encodeURIComponent(slug) };
    }
    return { slug, dest: destUrl.toString() };
  } catch (_) {
    return { slug, dest: DEFAULT_PREFIX + encodeURIComponent(slug) };
  }
}

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function isSnsPreviewCrawler(request) {
  const ua = String((request && request.headers && request.headers.get('user-agent')) || '');
  return SNS_PREVIEW_UA_RE.test(ua);
}

function getOgMeta(slug, dest) {
  const destStr = String(dest || '');
  if (destStr.includes('/tools/')) {
    let canonical = 'https://truthofmarket.com/tools/';
    try {
      const parsed = new URL(destStr);
      canonical = `https://truthofmarket.com${parsed.pathname}`;
    } catch (_) {}
    return {
      siteName: 'Truth of Market',
      title: 'Retirement Crash & Sequence-Risk Calculators | TruthOfMarket',
      description: 'Free interactive 2000-2025 retirement crash calculators covering 4% rule survival, SGOV buffers, Roth ladders, and IRMAA cliffs.',
      image: 'https://truthofmarket.com/assets/og/og-share-tom-smh.png',
      imageAlt: 'Truth of Market retirement crash and sequence-risk calculators',
      canonical
    };
  }
  if (destStr.includes('/smh-fear-greed')) {
    return {
      siteName: 'Truth of Market',
      title: 'Daily SMH Semiconductor Fear & Greed Index | TruthOfMarket',
      description: 'Live SMH semiconductor momentum, volatility, and historical 2000-2025 defensive regime context.',
      image: 'https://truthofmarket.com/assets/og/og-share-tom-smh.png',
      imageAlt: 'Truth of Market SMH Fear and Greed Index overview',
      canonical: 'https://truthofmarket.com/smh-fear-greed'
    };
  }
  return {
    siteName: 'Truth of Market',
    title: 'Independent Market Data & Educational Research | TruthOfMarket',
    description: 'Free 2000-2025 retirement crash stress-test, daily SMH Fear & Greed data, and SMH, XLV, and T-Bill historical workbook.',
    image: 'https://truthofmarket.com/assets/og/og-share-tom-smh.png',
    imageAlt: 'Truth of Market 2000-2025 retirement crash stress-test overview',
    canonical: 'https://truthofmarket.com/'
  };
}

function buildOgResponse(slug, dest, method) {
  const meta = getOgMeta(slug, dest);
  const ogUrl = `https://truthofmarket.com/go/${encodeURIComponent(slug)}`;
  const headers = {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'public, max-age=300',
    'Vary': 'User-Agent',
    'X-Content-Type-Options': 'nosniff'
  };
  if (method === 'HEAD') {
    return new Response(null, { status: 200, headers });
  }
  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>${escapeHtml(meta.title)}</title>
  <meta name="description" content="${escapeHtml(meta.description)}">
  <link rel="canonical" href="${escapeHtml(meta.canonical)}">
  <meta property="og:type" content="website">
  <meta property="og:locale" content="en_US">
  <meta property="og:site_name" content="${escapeHtml(meta.siteName)}">
  <meta property="og:title" content="${escapeHtml(meta.title)}">
  <meta property="og:description" content="${escapeHtml(meta.description)}">
  <meta property="og:url" content="${escapeHtml(ogUrl)}">
  <meta property="og:image" content="${escapeHtml(meta.image)}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="${escapeHtml(meta.imageAlt)}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="${escapeHtml(meta.title)}">
  <meta name="twitter:description" content="${escapeHtml(meta.description)}">
  <meta name="twitter:image" content="${escapeHtml(meta.image)}">
</head>
<body>
  <main>
    <h1>${escapeHtml(meta.title)}</h1>
    <p>${escapeHtml(meta.description)}</p>
    <p><a href="${escapeHtml(meta.canonical)}">Open ${escapeHtml(meta.siteName)}</a></p>
  </main>
</body>
</html>
`;
  return new Response(html, { status: 200, headers });
}

export async function onRequestHead(context) {
  const reqUrl = new URL(context.request.url);
  const { slug, dest } = resolveDest(context.params && context.params.slug, reqUrl);
  if (isSnsPreviewCrawler(context.request)) {
    return buildOgResponse(slug, dest, 'HEAD');
  }
  return new Response(null, {
    status: 302,
    headers: {
      'Location': dest,
      'Cache-Control': 'no-store, no-cache, must-revalidate, max-age=0',
      'X-Robots-Tag': 'noindex, nofollow',
      'X-Content-Type-Options': 'nosniff'
    }
  });
}

export async function onRequestGet(context) {
  const reqUrl = new URL(context.request.url);
  const { slug, dest } = resolveDest(context.params && context.params.slug, reqUrl);
  if (isSnsPreviewCrawler(context.request)) {
    return buildOgResponse(slug, dest, 'GET');
  }

  const ic = reqUrl.searchParams.get('internal_check');
  const od = reqUrl.searchParams.get('owner_device');
  const cookieHeader = String(context.request.headers.get('cookie') || '');
  const hasOwnerCookie = /(?:^|;\s*)dc_internal_exclude=1(?:;|$)/.test(cookieHeader);
  const isOwnerParam = ic === '1' || od === '1';
  const isOwnerReset = ic === '0' || od === '0';
  const isOwnerDevice = isOwnerParam || (!isOwnerReset && hasOwnerCookie);
  const isTest = isOwnerDevice
    || reqUrl.searchParams.get('internal_test') === '1'
    || reqUrl.searchParams.get('smoke_test') === '1'
    || String(context.request.headers.get('x-internal-test') || '').trim() === '1'
    || String(context.request.headers.get('x-owner-device') || '').trim() === '1';
  let utmContent = '';
  try {
    utmContent = new URL(dest).searchParams.get('utm_content') || '';
  } catch (_) {}

  const ref = String(context.request.headers.get('referer') || '').slice(0, 240);
  const ua = String(context.request.headers.get('user-agent') || '').slice(0, 140);
  const isBotUa = /bluesky|cardyb|atproto|twitterbot|facebookexternalhit|meta-externalagent|slackbot|discordbot|whatsapp|telegrambot|linkedinbot|pinterest|googlebot|bingbot|yandex|duckduckbot|applebot|bot|crawl|spider|preview|unfurl|curl|wget|python-requests|headlesschrome|lighthouse/i.test(ua);
  const isTestOrBot = isTest || isBotUa;
  const clientIp = String(context.request.headers.get('cf-connecting-ip') || '').trim();

  if (typeof context.waitUntil === 'function') {
    const trackHeaders = { 'Content-Type': 'application/json' };
    if (isTestOrBot) trackHeaders['X-Internal-Test'] = '1';
    if (clientIp) trackHeaders['X-Original-Visitor-IP'] = clientIp;
    context.waitUntil(
      fetch('https://api.truthofmarket.com/api/track-go', {
        method: 'POST',
        headers: trackHeaders,
        body: JSON.stringify({
          site: SITE_KEY,
          slug: slug,
          utm_content: utmContent,
          is_test: isTestOrBot,
          owner_device: isOwnerDevice,
          client_ip: clientIp,
          ref: ref,
          ua: ua,
          ts: new Date().toISOString()
        })
      }).catch(() => {})
    );
  }

  const respHeaders = {
    'Location': dest,
    'Cache-Control': 'no-store, no-cache, must-revalidate, max-age=0',
    'X-Robots-Tag': 'noindex, nofollow',
    'X-Content-Type-Options': 'nosniff'
  };
  if (isOwnerParam) {
    respHeaders['Set-Cookie'] = 'dc_internal_exclude=1; Max-Age=31536000; Path=/; SameSite=Lax; Secure';
  } else if (isOwnerReset) {
    respHeaders['Set-Cookie'] = 'dc_internal_exclude=; Max-Age=0; Path=/; SameSite=Lax; Secure';
  }
  return new Response(null, {
    status: 302,
    headers: respHeaders
  });
}
