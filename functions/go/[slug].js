/**
 * Cloudflare Pages Function: /go/[slug] (TOM — https://truthofmarket.com)
 * 1) Immediate 302 redirect (0ms blocking latency) to fixed same-origin destination with clean internal GA4 UTM.
 * 2) Non-blocking async telemetry via context.waitUntil -> https://api.truthofmarket.com/api/track-go
 *    with explicit `is_test` guard (?internal_test=1 or X-Internal-Test: 1) & `utm_content` passthrough.
 * Security: Strict same-origin allowlist (zero open redirect).
 */
const SITE_KEY = "TOM";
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
  "x": "https://truthofmarket.com/?utm_source=x&utm_medium=social&utm_campaign=go_x",
  "pdf": "https://truthofmarket.com/?utm_source=sample_pdf&utm_medium=pdf&utm_campaign=go_pdf#tom-retirement-architect",
  "pdf-pass": "https://truthofmarket.com/?utm_source=sample_pdf&utm_medium=pdf&utm_campaign=go_pdf_pass#pricing",
  "share": "https://truthofmarket.com/?utm_source=share_card&utm_medium=referral&utm_campaign=go_share"
};
const DEFAULT_PREFIX = "https://truthofmarket.com/?utm_source=go_link&utm_medium=referral&utm_campaign=";

function resolveDest(rawSlug) {
  const raw = String(rawSlug || 'yt').toLowerCase().trim();
  const slug = /^[a-z0-9_-]{1,32}$/.test(raw) ? raw : 'yt';
  let dest = Object.prototype.hasOwnProperty.call(SLUG_MAP, slug)
    ? SLUG_MAP[slug]
    : '';
  if (!dest && (slug === 'pin' || slug.startsWith('pin-'))) {
    dest = `https://truthofmarket.com/?utm_source=pinterest&utm_medium=social&utm_campaign=go_${encodeURIComponent(slug)}`;
  }
  if (!dest) {
    dest = DEFAULT_PREFIX + encodeURIComponent(slug);
  }
  return { slug, dest };
}

export async function onRequestHead(context) {
  const { dest } = resolveDest(context.params && context.params.slug);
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
  const { slug, dest } = resolveDest(context.params && context.params.slug);

  const reqUrl = new URL(context.request.url);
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
