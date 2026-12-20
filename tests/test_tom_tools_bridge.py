import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HQ_ROOT = Path(r"D:\드림컴퍼니")
if str(HQ_ROOT / "cloud_automation") not in sys.path:
    sys.path.insert(0, str(HQ_ROOT / "cloud_automation"))

from de_ai_writing_gate import check_en_de_ai_writing  # noqa: E402

AVOID_AI_CLI = HQ_ROOT / ".agent" / "skills" / "avoid-ai-writing" / "bin" / "avoid-ai-writing.js"

# Representative risk + calm snapshots for all 20 TOM calculators
ALL_20_TEST_CASES = [
    ("4-percent-rule-bear-market-start", "risk", {"inA": 1000000, "inB": 4.5, "inC": 32, "k1": "$912,000", "k2": "$704,000", "k3": "+$208,000"}),
    ("4-percent-rule-bear-market-start", "calm", {"inA": 1000000, "inB": 3.2, "inC": 20, "k1": "$1,120,000", "k2": "$1,085,000", "k3": "+$35,000"}),
    ("irmaa-2026-bracket-cliff", "risk", {"k1": "Tier 1 IRMAA", "k2": "$2,297/yr", "k3": "$49,000 buffer", "note": "ALERT: Adding $15,000 crosses an IRMAA cliff"}),
    ("irmaa-2026-bracket-cliff", "calm", {"k1": "Tier 0 (Standard)", "k2": "$0/yr", "k3": "$18,000 buffer", "note": "Combined MAGI stays inside Tier 0"}),
    ("roth-conversion-ladder-62", "risk", {"inC": 24, "k1": "$715,000", "k2": "$171,600", "k3": "$48,500/yr lower"}),
    ("roth-conversion-ladder-62", "calm", {"inC": 12, "k1": "$220,000", "k2": "$26,400", "k3": "$14,900/yr lower"}),
    ("social-security-62-vs-67-breakeven", "risk", {"k1": "$2,100 vs $3,000", "k2": "Age 79", "k3": "+$118,400"}),
    ("treasury-ladder-vs-sgov-yield", "risk", {"inA": 200000, "k1": "$5,840/yr", "k3": "+$720 vs HYSA"}),
    ("safe-withdrawal-rate-crash-tester", "risk", {"inB": 4.5, "inC": 18, "k2": "$890,000", "k3": "+$210,000"}),
    ("safe-withdrawal-rate-crash-tester", "calm", {"inB": 3.5, "inC": 30, "k2": "$1,090,000", "k3": "+$160,000"}),
    ("smh-xlv-drawdown-recovery-calculator", "risk", {"inA": 60, "inB": 30, "k1": "-44.8%", "k2": "34 months", "k3": "10% SGOV cash"}),
    ("smh-xlv-drawdown-recovery-calculator", "calm", {"inA": 25, "inB": 45, "k1": "-26.4%", "k2": "19 months", "k3": "30% SGOV cash"}),
    ("social-security-62-vs-67-vs-70-breakeven", "calm", {"k1": "$1,960/mo vs $3,472/mo", "k2": "Age 81", "k3": "$72,000 (3-yr SGOV sleeve)"}),
    ("sgov-cash-sweep-drag-calculator", "risk", {"inA": 150000, "k1": "$5,445/yr", "k3": "$64,300"}),
    ("retirement-healthcare-inflation-after-60", "risk", {"inC": 6.0, "k1": "$14,400/yr", "k2": "$23,600/yr", "k3": "$189,400"}),
    ("roth-conversion-ladder-bracket-estimator", "risk", {"k1": "$12,000", "k2": "$10,000", "k3": "$10,000"}),
    ("roth-conversion-ladder-bracket-estimator", "calm", {"k1": "$85,000", "k2": "$90,000", "k3": "$85,000"}),
    ("pension-lump-sum-vs-annuity-calculator", "risk", {"k1": "6.65%/yr", "k2": "Year 15", "k3": "$0 left @ Y24"}),
    ("pension-lump-sum-vs-annuity-calculator", "calm", {"k1": "4.80%/yr", "k2": "Year 21", "k3": "$490,000 left @ Y24"}),
    ("retire-at-58-aca-subsidy-bridge", "risk", {"k1": "7 years to 65", "k2": "$448,000", "k3": "$128,000 shortfall"}),
    ("retire-at-58-aca-subsidy-bridge", "calm", {"k1": "5 years to 65", "k2": "$300,000", "k3": "Fully Covered"}),
    ("dividend-trap-vs-total-return-buffer", "risk", {"k1": "$315,000", "k2": "$572,000", "k3": "+$257,000"}),
    ("couple-retirement-longevity-gap-planner", "risk", {"k1": "-$2,100/mo", "k2": "$31,500/yr", "k3": "$94,500 (3-yr reserve)"}),
    ("first-year-crash-survival", "risk", {"inDrop": 35, "inBuf": 24, "k1": "$100,000", "k4": "+$284,120"}),
    ("medicare-irmaa-property-sale-63", "risk", {"k1": "$180,000", "k3": "Tier 2 (+$441/mo)", "k4": "$5,292/yr"}),
    ("medicare-irmaa-property-sale-63", "calm", {"k1": "$0", "k3": "Tier 0 ($0 IRMAA)", "k4": "$0/yr"}),
    ("retire-at-62-401k-withdrawal", "risk", {"inSsAge": 67, "k1": "$290,000", "k2": "$116,000", "k3": "6.82% -> 3.53%", "k4": "5 yrs"}),
    ("retire-at-62-401k-withdrawal", "calm", {"inSsAge": 65, "k1": "$120,000", "k2": "$80,000", "k3": "4.00% -> 1.80%", "k4": "3 yrs"}),
    ("rule-of-55-401k-bridge", "risk", {"k1": "4.5 yrs", "k3": "$21,600", "k4": "$96,000"}),
    ("rmd-sgov-buffer", "risk", {"rmdAge": 75, "rmdAnnual": "$40,650", "bufferStatus": "Shortfall $48,000 (12.0 mos funded)", "targetLabel": "24-Month SGOV Target", "targetAmt": "$96,000"}),
    ("rmd-sgov-buffer", "calm", {"rmdAge": 73, "rmdAnnual": "$37,736", "bufferStatus": "Covered +$12,000 surplus (27.0 mos)", "targetLabel": "24-Month SGOV Target", "targetAmt": "$96,000"}),
]


def _run_node_bridge_cases(cases):
    bridge_path = str(REPO_ROOT / "assets" / "dc-tom-tools-bridge.js")
    runner = r"""
const fs = require('fs');
const vm = require('vm');
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
const code = fs.readFileSync(process.argv[1], 'utf8');
const sandbox = {
  window: {
    location: { pathname: '/tools/4-percent-rule-bear-market-start' },
    document: {
      readyState: 'loading',
      addEventListener: () => {},
      getElementById: () => null,
      querySelector: () => null,
    },
    addEventListener: () => {},
  },
};
sandbox.globalThis = sandbox.window;
vm.runInNewContext(code, sandbox);
const api = sandbox.window.__dcTomToolsBridge;
const out = cases.map(([slug, expectedState, snap]) => ({
  slug,
  expectedState,
  result: api.buildBridgeCopy(slug, snap),
}));
process.stdout.write(JSON.stringify(out));
"""
    proc = subprocess.run(
        ["node", "-e", runner, bridge_path],
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(proc.stdout)


def test_all_20_calculators_bridge_copy_and_de_ai_gate():
    outputs = _run_node_bridge_cases(ALL_20_TEST_CASES)
    assert len(outputs) == len(ALL_20_TEST_CASES)
    all_prose_blocks = []
    for item in outputs:
        res = item["result"]
        assert res is not None, f"Bridge returned null for {item['slug']}"
        assert res["state"] == item["expectedState"], f"State mismatch on {item['slug']}: {res}"
        for key in ("emailBadge", "emailCopy", "simBadge", "simCopy"):
            txt = res[key]
            assert txt and len(txt) >= 12, f"Empty {key} on {item['slug']}"
            assert "\u2014" not in txt and " -- " not in txt, f"Em-dash in {item['slug']}.{key}: {txt}"
            assert not re.search(r"[가-힣]", txt), f"Hangul in {item['slug']}.{key}: {txt}"
        combined = f"{res['emailBadge']}. {res['emailCopy']}\n{res['simBadge']}. {res['simCopy']}"
        gate = check_en_de_ai_writing(combined, context="marketing", surface="tom_tools_bridge", use_node_cli=True)
        assert gate["ok"], f"De-AI Gate failed for {item['slug']} ({item['expectedState']}): {gate['violations']}"
        assert gate["violation_count"] == 0 and gate["score"] == 0, f"Non-zero De-AI score for {item['slug']}: {gate}"
        all_prose_blocks.append(combined)

    # Also verify full concatenated corpus directly via official avoid-ai-writing.js CLI
    proc = subprocess.run(
        ["node", str(AVOID_AI_CLI), "--context", "marketing"],
        input="\n\n".join(all_prose_blocks),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    cli_json = json.loads(proc.stdout)
    assert int(cli_json.get("score") or 0) == 0, f"CLI score > 0: {cli_json}"
    assert len(cli_json.get("issues") or []) == 0, f"CLI issues found: {cli_json.get('issues')}"


def test_zero_data_leakage_and_path_guard():
    src = (REPO_ROOT / "assets" / "dc-tom-tools-bridge.js").read_text(encoding="utf-8")
    forbidden_apis = [
        "fetch(",
        "sendBeacon(",
        "XMLHttpRequest",
        "localStorage",
        "sessionStorage",
        "document.cookie",
        "pushState",
        "replaceState",
        "api.truthofmarket.com",
        "innerHTML",
    ]
    for token in forbidden_apis:
        assert token not in src, f"Forbidden token {token!r} found in dc-tom-tools-bridge.js"

    # Verify pathname guard blocks non-/tools/ paths (e.g. main index.html)
    runner = r"""
const fs = require('fs');
const vm = require('vm');
const code = fs.readFileSync(process.argv[1], 'utf8');
function checkPath(pathname) {
  let domListened = false;
  const sandbox = {
    window: {
      location: { pathname },
      document: { readyState: 'loading', addEventListener: () => { domListened = true; } },
      addEventListener: () => {},
    },
  };
  vm.runInNewContext(code, sandbox);
  return { isTools: sandbox.window.__dcTomToolsBridge.isToolsPath(), domListened };
}
process.stdout.write(JSON.stringify({
  root: checkPath('/'),
  guide: checkPath('/guides/60-40-vs-smh-xlv-sgov'),
  hub: checkPath('/tools/'),
  calc: checkPath('/tools/4-percent-rule-bear-market-start'),
}));
"""
    proc = subprocess.run(
        ["node", "-e", runner, str(REPO_ROOT / "assets" / "dc-tom-tools-bridge.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    res = json.loads(proc.stdout)
    assert res["root"] == {"isTools": False, "domListened": False}
    assert res["guide"] == {"isTools": False, "domListened": False}
    assert res["hub"] == {"isTools": True, "domListened": True}
    assert res["calc"] == {"isTools": True, "domListened": True}


def test_crm_whop_sim12_tier_mapping_and_zero_financial_leakage():
    crm_path = str(REPO_ROOT / "hq_member_crm_client.js")
    runner = r"""
const fs = require('fs');
const vm = require('vm');
const code = fs.readFileSync(process.argv[1], 'utf8');
function testClick(pathname, href) {
  let clickCb = null;
  let captured = [];
  const sandbox = {
    URL,
    URLSearchParams,
    Date,
    Math,
    Promise,
    Response: function (b) { return { ok: true, status: 200, json: () => Promise.resolve(JSON.parse(b)) }; },
    setTimeout: () => 0,
    setInterval: () => 0,
    clearInterval: () => {},
    navigator: { userAgent: 'Mozilla/5.0', webdriver: false },
    localStorage: { _m: {}, getItem(k) { return this._m[k] || null; }, setItem(k, v) { this._m[k] = String(v); }, removeItem(k) { delete this._m[k]; } },
    sessionStorage: { _m: {}, getItem(k) { return this._m[k] || null; }, setItem(k, v) { this._m[k] = String(v); } },
    fetch: (url, init) => {
      captured.push({ url: String(url), body: init && init.body ? JSON.parse(init.body) : null });
      return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ ok: true }) });
    },
    window: null,
  };
  const doc = {
    cookie: '',
    referrer: '',
    querySelector: () => null,
    addEventListener: (ev, fn) => { if (ev === 'click') clickCb = fn; },
  };
  let domCb = null;
  const win = {
    location: { hostname: 'truthofmarket.com', pathname, search: '', protocol: 'https:', origin: 'https://truthofmarket.com', href: 'https://truthofmarket.com' + pathname },
    document: doc,
    navigator: sandbox.navigator,
    localStorage: sandbox.localStorage,
    sessionStorage: sandbox.sessionStorage,
    fetch: sandbox.fetch,
    addEventListener: (ev, fn) => { if (ev === 'DOMContentLoaded') domCb = fn; },
  };
  sandbox.window = win;
  vm.runInNewContext(code, sandbox);
  if (domCb) domCb();
  const fakeAnchor = {
    id: '',
    getAttribute: (k) => (k === 'href' ? href : ''),
    hasAttribute: () => false,
    closest: () => fakeAnchor,
  };
  if (clickCb) clickCb({ target: fakeAnchor });
  return captured.filter((c) => c.url.includes('/api/analytics/event') && c.body && c.body.event_name === 'checkout_click');
}
process.stdout.write(JSON.stringify({
  sim12Tool: testClick('/tools/4-percent-rule-bear-market-start', 'https://whop.com/checkout/plan_hCBWEBBRq7WwD?utm_source=pseo_tool'),
  sim12Hub: testClick('/tools/', 'https://whop.com/checkout/plan_hCBWEBBRq7WwD?utm_source=pseo_hub'),
  starter9: testClick('/tools/4-percent-rule-bear-market-start', 'https://whop.com/checkout/plan_xIpLzFNR8SlMz'),
  monthly29: testClick('/tools/4-percent-rule-bear-market-start', 'https://whop.com/checkout/plan_xVJeNwyrDef8T'),
  annual199: testClick('/tools/4-percent-rule-bear-market-start', 'https://whop.com/checkout/plan_9sdgFI753ucXQ'),
}));
"""
    proc = subprocess.run(["node", "-e", runner, crm_path], capture_output=True, text=True, encoding="utf-8", check=True)
    res = json.loads(proc.stdout)
    assert res["sim12Tool"][0]["body"]["event_meta"] == "sim12"
    assert res["sim12Tool"][0]["body"]["div_code"] == "TOM"
    assert res["sim12Tool"][0]["body"]["page_path"] == "/tools/4-percent-rule-bear-market-start"
    assert res["sim12Hub"][0]["body"]["event_meta"] == "sim12"
    assert res["sim12Hub"][0]["body"]["page_path"] == "/tools/"
    assert res["starter9"][0]["body"]["event_meta"] == "starter9"
    assert res["monthly29"][0]["body"]["event_meta"] == "step3_core"
    assert res["annual199"][0]["body"]["event_meta"] == "step4_premium"


def test_tools_type_a_and_web03_zero_em_dash_and_21_page_parity():
    type_a = (REPO_ROOT / "assets" / "tools-type-a.js").read_text(encoding="utf-8")
    assert "\u2014" not in type_a, "Em-dash still present in assets/tools-type-a.js"
    web03 = (REPO_ROOT / "assets" / "dc-web03-tom-calculators.js").read_text(encoding="utf-8")
    assert "\u2014" not in web03, "Em-dash still present in assets/dc-web03-tom-calculators.js"
    assert "unlocks tax-free" not in web03.lower()

    tool_htmls = sorted((REPO_ROOT / "tools").glob("*.html"))
    assert len(tool_htmls) == 21
    for p in tool_htmls:
        raw = p.read_text(encoding="utf-8")
        assert "/assets/dc-tom-tools-bridge.css?v=20261219bridge" in raw
        assert "/assets/dc-tom-tools-bridge.js?v=20261220care1" in raw
        assert "data-dc-editor-memo-form=\"1\"" in raw
        assert "plan_hCBWEBBRq7WwD" in raw
        assert not re.search(r"[가-힣]", raw)
        dist_p = REPO_ROOT / "dist" / "tools" / p.name
        assert dist_p.read_bytes() == p.read_bytes(), f"dist mirror desync: {p.name}"
