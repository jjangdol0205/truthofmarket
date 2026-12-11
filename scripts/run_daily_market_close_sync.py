"""
scripts/run_daily_market_close_sync.py
Data-only daily US & JP market closing price pipeline for 1사업부 (truthofmarket.com) & 3사업부 (getbreakai.com):
1. Syncs US stocks + $SMH, $XLV, $QQQ, $SGOV via `1사업부/scripts/sync_live_market_data.py` & `build_smh_fear_greed_data.py` (DATA-ONLY, zero HTML/<head>/SEO edits).
2. Syncs 3사업부 US/TSE closing prices & USD/JPY via `3사업부/scripts/sync_getbreakai_live_data.py` (DATA-ONLY, zero HTML/<head>/SEO edits).
3. Mirrors updated JSON data files atomically to `jjangdol0205/truthofmarket` and `jjangdol0205/getbreakai` `origin/main` via GitHub Git Data API (immune to local git drift, zero HTML/SEO changes).
"""
import base64
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
HQ_DIR = ROOT_DIR.parent
DIV3_DIR = HQ_DIR / "3사업부"
SEMI_OVERVIEW_PATH = ROOT_DIR / "data" / "semi_overview.json"
SMH_FG_PATH = ROOT_DIR / "data" / "smh_fg_latest.json"


def run_cmd(args: list[str], cwd: Path = ROOT_DIR, timeout: int = 180) -> tuple[int, str]:
    proc = subprocess.run(
        args,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    return proc.returncode, out


def get_github_token() -> str:
    proc = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        capture_output=True,
        text=True,
        cwd=str(ROOT_DIR),
    )
    for line in (proc.stdout or "").splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    return ""


def push_data_files_via_github_api(repo: str, files_map: dict[str, Path], commit_msg: str, token: str) -> str:
    if not token:
        return f"{repo}: skipped(no_github_token)"

    def gh_req(method: str, path: str, payload=None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        hdrs = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "DC-MarketDataSync/2.0",
        }
        if data is not None:
            hdrs["Content-Type"] = "application/json"
        req = urllib.request.Request(f"https://api.github.com{path}", data=data, headers=hdrs, method=method)
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode("utf-8"))

    ref = gh_req("GET", f"/repos/{repo}/git/ref/heads/main")
    head_sha = ref["object"]["sha"]
    head_commit = gh_req("GET", f"/repos/{repo}/git/commits/{head_sha}")
    base_tree = head_commit["tree"]["sha"]

    tree_items = []
    for remote_path, local_path in files_map.items():
        if not local_path.is_file():
            continue
        raw = local_path.read_bytes()
        # Normalize LF for text JSON/YAML/Python/TXT files
        if local_path.suffix.lower() in {".json", ".yml", ".yaml", ".py", ".txt"}:
            raw = raw.replace(b"\r\n", b"\n")
        blob = gh_req("POST", f"/repos/{repo}/git/blobs", {
            "content": base64.b64encode(raw).decode("ascii"),
            "encoding": "base64",
        })
        tree_items.append({"path": remote_path, "mode": "100644", "type": "blob", "sha": blob["sha"]})

    if not tree_items:
        return f"{repo}: no_files"

    new_tree = gh_req("POST", f"/repos/{repo}/git/trees", {
        "base_tree": base_tree,
        "tree": tree_items,
    })
    if new_tree["sha"] == base_tree:
        return f"{repo}: up_to_date(0_changes)"

    new_commit = gh_req("POST", f"/repos/{repo}/git/commits", {
        "message": commit_msg,
        "tree": new_tree["sha"],
        "parents": [head_sha],
    })
    gh_req("PATCH", f"/repos/{repo}/git/refs/heads/main", {
        "sha": new_commit["sha"],
        "force": False,
    })
    return f"{repo}: pushed {new_commit['sha'][:7]} ({len(tree_items)} data files)"


def get_as_of_summary() -> str:
    try:
        fg = json.loads(SMH_FG_PATH.read_text(encoding="utf-8"))
        dt = fg.get("as_of_date", "N/A")
        pr = fg.get("prices") or {}
        ch = fg.get("changes_pct") or {}
        score = fg.get("score", "N/A")
        smh_ch = f" ({ch['SMH']:+.2f}%)" if "SMH" in ch else ""
        return (
            f"기준일 {dt} | SMH ${pr.get('SMH', 'N/A')}{smh_ch} · "
            f"XLV ${pr.get('XLV', 'N/A')} · SGOV ${pr.get('SGOV', 'N/A')} | "
            f"SMH 공포·탐욕 {score}/100 ({fg.get('label_en', '')})"
        )
    except Exception:
        return "최신 종가 데이터 동기화 완료"


def load_cf_env() -> dict[str, str]:
    env = dict(os.environ)
    env_file = HQ_DIR / ".env"
    if env_file.is_file():
        for raw in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = raw.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            k = k.strip()
            if k in {"CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"} and not env.get(k):
                env[k] = v.strip().strip('"').strip("'")
    return env


def deploy_cf_pages_if_changed(project: str, cwd: Path, out_dir: str, push_res: str, force: bool = False) -> str:
    if not force and "pushed " not in (push_res or ""):
        return f"{project}: skipped(no_data_change)"
    env = load_cf_env()
    if not env.get("CLOUDFLARE_API_TOKEN"):
        return f"{project}: skipped(no_cf_token)"
    # Hard guard 1: NEVER deploy corrupted HTML (e.g., octal regex J.0) to live Cloudflare Pages
    idx_check = cwd / out_dir / "index.html"
    if idx_check.is_file():
        idx_txt = idx_check.read_text(encoding="utf-8", errors="ignore")
        if "J.0" in idx_txt or "<span J.0" in idx_txt:
            return f"{project}: ABORT_CORRUPTED_HTML(J.0_detected_in_{out_dir}/index.html)"
    # Hard guard 2 (2026-12-12 P0 fix): NEVER deploy a stale local dist/cf_dist missing post-staging /success & /tools!
    required_rel = []
    if project == "tom-pages":
        required_rel = ["success.html", "tools/rmd-sgov-buffer.html", "tools/first-year-crash-survival.html"]
    elif project == "gba-pages":
        required_rel = ["jp/success.html", "jp/tools/nisa-taxable-withdrawal-order.html"]
    missing = [rel for rel in required_rel if not (cwd / out_dir / rel).is_file()]
    if missing:
        return f"{project}: ABORT_STALE_LOCAL_DIST_MISSING({','.join(missing)})"
    wrangler_js = Path.home() / "AppData/Local/npm-cache/_npx/32026684e21afda6/node_modules/wrangler/bin/wrangler.js"
    if wrangler_js.is_file():
        cmd = ["node", str(wrangler_js), "pages", "deploy", out_dir, "--project-name", project, "--branch", "main", "--commit-dirty=true"]
    else:
        cmd = ["npx.cmd" if os.name == "nt" else "npx", "--yes", "wrangler@4", "pages", "deploy", out_dir, "--project-name", project, "--branch", "main", "--commit-dirty=true"]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
        if proc.returncode == 0:
            for ln in (proc.stdout or "").splitlines():
                if ".pages.dev" in ln:
                    return f"{project}: deployed({ln.strip()[-60:]})"
            return f"{project}: deployed(OK)"
        err_tail = ((proc.stderr or "") + " " + (proc.stdout or "")).strip()[-180:]
        return f"{project}: deploy_failed(rc={proc.returncode}: {err_tail})"
    except Exception as exc:
        return f"{project}: deploy_error({exc})"


def main():
    do_notify = "--notify" in sys.argv
    fast_fg_only = "--fast-fg-only" in sys.argv
    force_cf = "--force-cf-deploy" in sys.argv
    skip_cf = "--skip-cf-deploy" in sys.argv

    # [1/3] ALWAYS build SMH Fear & Greed + SGOV JSON FIRST (4 ETFs, ~3s, zero HTML edits)
    print("[1/3] Building SMH Fear & Greed + SGOV JSON for 1사업부 & 3사업부 (DATA-ONLY, zero HTML edits)...", flush=True)
    c2, out2 = run_cmd([sys.executable, "scripts/build_smh_fear_greed_data.py"], timeout=90)
    print(out2[-400:] if out2 else f"build_smh_fear_greed_data rc={c2}", flush=True)

    # [2/3] Sync 72 US stocks & semi_overview.json (non-fatal on slow Yahoo timeout so FG sync NEVER stalls)
    if not fast_fg_only:
        print("[2/3] Syncing 1사업부 US market closing prices (DATA-ONLY)...", flush=True)
        try:
            c1, out1 = run_cmd([sys.executable, "scripts/sync_live_market_data.py"], timeout=240)
            print(out1[-300:] if out1 else f"sync_live_market_data rc={c1}", flush=True)
        except subprocess.TimeoutExpired:
            print("[WARN] sync_live_market_data timed out (240s) — continuing with existing semi_overview & fresh smh_fg_latest", flush=True)

        if (DIV3_DIR / "scripts" / "sync_getbreakai_live_data.py").exists():
            print("[3/3] Syncing 3사업부 US/TSE closing prices & USD/JPY JSON (DATA-ONLY)...", flush=True)
            try:
                c3, out3 = run_cmd([sys.executable, "scripts/sync_getbreakai_live_data.py"], cwd=DIV3_DIR, timeout=240)
                print(out3[-300:] if out3 else f"sync_getbreakai_live_data rc={c3}", flush=True)
            except subprocess.TimeoutExpired:
                print("[WARN] sync_getbreakai_live_data timed out (240s) — continuing with fresh smh_fg_latest", flush=True)

    # Mirror semi_overview.json locally across dist/frontend folders too
    if SEMI_OVERVIEW_PATH.is_file():
        so_bytes = SEMI_OVERVIEW_PATH.read_bytes()
        for dst in [
            ROOT_DIR / "dist" / "data" / "semi_overview.json",
            ROOT_DIR / "frontend" / "public" / "data" / "semi_overview.json",
            ROOT_DIR / "frontend" / "dist" / "data" / "semi_overview.json",
            ROOT_DIR / "static_api" / "semi_overview.json",
            ROOT_DIR / "dist" / "static_api" / "semi_overview.json",
            ROOT_DIR / "frontend" / "public" / "static_api" / "semi_overview.json",
            ROOT_DIR / "frontend" / "dist" / "static_api" / "semi_overview.json",
        ]:
            if dst.parent.parent.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(so_bytes)

    # Push ONLY JSON data files to origin/main for both TOM & GBA
    token = get_github_token()
    as_of = "latest"
    if SMH_FG_PATH.is_file():
        try:
            as_of = json.loads(SMH_FG_PATH.read_text(encoding="utf-8")).get("as_of_date", "latest")
        except Exception:
            pass

    tom_files = {
        "data/smh_fg_latest.json": ROOT_DIR / "data" / "smh_fg_latest.json",
        "dist/data/smh_fg_latest.json": ROOT_DIR / "dist" / "data" / "smh_fg_latest.json",
        "frontend/public/data/smh_fg_latest.json": ROOT_DIR / "frontend" / "public" / "data" / "smh_fg_latest.json",
        "frontend/dist/data/smh_fg_latest.json": ROOT_DIR / "frontend" / "dist" / "data" / "smh_fg_latest.json",
        "data/semi_overview.json": ROOT_DIR / "data" / "semi_overview.json",
        "dist/data/semi_overview.json": ROOT_DIR / "dist" / "data" / "semi_overview.json",
        "frontend/public/data/semi_overview.json": ROOT_DIR / "frontend" / "public" / "data" / "semi_overview.json",
        "frontend/dist/data/semi_overview.json": ROOT_DIR / "frontend" / "dist" / "data" / "semi_overview.json",
        "static_api/semi_overview.json": ROOT_DIR / "static_api" / "semi_overview.json",
        "dist/static_api/semi_overview.json": ROOT_DIR / "dist" / "static_api" / "semi_overview.json",
        "frontend/public/static_api/semi_overview.json": ROOT_DIR / "frontend" / "public" / "static_api" / "semi_overview.json",
        "frontend/dist/static_api/semi_overview.json": ROOT_DIR / "frontend" / "dist" / "static_api" / "semi_overview.json",
        "static_api/stocks_free.json": ROOT_DIR / "static_api" / "stocks_free.json",
        "dist/static_api/stocks_free.json": ROOT_DIR / "dist" / "static_api" / "stocks_free.json",
        "frontend/public/static_api/stocks_free.json": ROOT_DIR / "frontend" / "public" / "static_api" / "stocks_free.json",
        "llms.txt": ROOT_DIR / "llms.txt",
        "dist/llms.txt": ROOT_DIR / "dist" / "llms.txt",
        "frontend/public/llms.txt": ROOT_DIR / "frontend" / "public" / "llms.txt",
        "frontend/dist/llms.txt": ROOT_DIR / "frontend" / "dist" / "llms.txt",
        "public/llms.txt": ROOT_DIR / "public" / "llms.txt",
    }
    gba_files = {
        "data/smh_fg_latest.json": DIV3_DIR / "data" / "smh_fg_latest.json",
        "dist/data/smh_fg_latest.json": DIV3_DIR / "dist" / "data" / "smh_fg_latest.json",
        "cf_dist/data/smh_fg_latest.json": DIV3_DIR / "cf_dist" / "data" / "smh_fg_latest.json",
        "data/live_market_snapshot.json": DIV3_DIR / "data" / "live_market_snapshot.json",
        "static_api/stocks_free.json": DIV3_DIR / "static_api" / "stocks_free.json",
        "llms.txt": DIV3_DIR / "llms.txt",
        "dist/llms.txt": DIV3_DIR / "dist" / "llms.txt",
        "cf_dist/llms.txt": DIV3_DIR / "cf_dist" / "llms.txt",
        "jp/llms.txt": DIV3_DIR / "jp" / "llms.txt",
        "dist/jp/llms.txt": DIV3_DIR / "dist" / "jp" / "llms.txt",
        "cf_dist/jp/llms.txt": DIV3_DIR / "cf_dist" / "jp" / "llms.txt",
    }
    if (DIV3_DIR / "jp" / "llms.txt").is_file() and (DIV3_DIR / "cf_dist" / "jp").exists():
        (DIV3_DIR / "cf_dist" / "jp" / "llms.txt").write_bytes((DIV3_DIR / "jp" / "llms.txt").read_bytes())
    if (DIV3_DIR / "cf_dist" / "data").exists() and (DIV3_DIR / "data" / "live_market_snapshot.json").is_file():
        (DIV3_DIR / "cf_dist" / "data" / "live_market_snapshot.json").write_bytes(
            (DIV3_DIR / "data" / "live_market_snapshot.json").read_bytes()
        )
        gba_files["cf_dist/data/live_market_snapshot.json"] = DIV3_DIR / "cf_dist" / "data" / "live_market_snapshot.json"
    if (DIV3_DIR / "cf_dist" / "static_api").exists() and (DIV3_DIR / "static_api" / "stocks_free.json").is_file():
        (DIV3_DIR / "cf_dist" / "static_api" / "stocks_free.json").write_bytes(
            (DIV3_DIR / "static_api" / "stocks_free.json").read_bytes()
        )
        gba_files["cf_dist/static_api/stocks_free.json"] = DIV3_DIR / "cf_dist" / "static_api" / "stocks_free.json"

    # Hard guard 3 (2026-12-12 P0 fix): NEVER push stale local llms.txt missing /tools/ over origin/main
    if (ROOT_DIR / "llms.txt").is_file() and "/tools/" not in (ROOT_DIR / "llms.txt").read_text(encoding="utf-8", errors="ignore"):
        for k in list(tom_files.keys()):
            if k.endswith("llms.txt"):
                tom_files.pop(k, None)
    if (DIV3_DIR / "jp" / "llms.txt").is_file() and "/tools/" not in (DIV3_DIR / "jp" / "llms.txt").read_text(encoding="utf-8", errors="ignore"):
        for k in list(gba_files.keys()):
            if k.endswith("llms.txt"):
                gba_files.pop(k, None)

    tom_res = push_data_files_via_github_api(
        "jjangdol0205/truthofmarket",
        tom_files,
        f"chore(market-data): data-only daily US close sync ({as_of}, zero HTML/SEO edits)",
        token,
    )
    gba_res = push_data_files_via_github_api(
        "jjangdol0205/getbreakai",
        gba_files,
        f"chore(market-data): data-only daily US/JP close sync ({as_of}, zero HTML/SEO edits)",
        token,
    )
    cf_tom = "skipped(--skip-cf-deploy)" if skip_cf else deploy_cf_pages_if_changed("tom-pages", ROOT_DIR, "dist", tom_res, force=force_cf)
    cf_gba = "skipped(--skip-cf-deploy)" if skip_cf else deploy_cf_pages_if_changed("gba-pages", DIV3_DIR, "cf_dist", gba_res, force=force_cf)
    summary = get_as_of_summary()
    final_msg = (
        f"[1·3사업부 일일 종가 데이터 전용 동기화 완료 (HTML/SEO 0줄)]\n"
        f"• {summary}\n"
        f"• TOM: {tom_res} | CF: {cf_tom}\n"
        f"• GBA: {gba_res} | CF: {cf_gba}"
    )
    print(final_msg, flush=True)
    if do_notify:
        run_cmd(["node", "scripts/master_hq_telegram_bridge.js", "--notify", final_msg])


if __name__ == "__main__":
    main()
