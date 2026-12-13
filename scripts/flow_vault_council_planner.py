#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
scripts/flow_vault_council_planner.py
================================================================================
Dream Company — Autonomous Council-Driven Google Flow 24,990-Credit Vault Planner

Strictly enforces Confirmed Statement of Intent:
  `D:\드림컴퍼니\docs\intent\20261203-flow-24990-vault-burn-plan.md`

Core Invariants:
  1. Balanced 5-Division Allocation (40 / 40 / 20):
       HERO: 40% | KFK: 22% + KFG: 18% (= 40%) | TOM: 10% + GBA: 10% (= 20%)
  2. Hybrid Model Allocation:
       70% Veo 3.1 - Fast (rich reusable vault) + 30% Veo 3.1 - Quality (signature scenes)
       Auto-calibrates clip count to live Flow UI unit cost (10cr or 20cr Fast / 100cr Quality).
  3. 4-Wave Performance-Gated Compounding Burn (Zero Owner Manual Review):
       - Wave 1 (18% ~4,500 cr): Balanced seed grounded in Voice of 8 + Viral Playbook
       - 48h~7d Observation Gate -> `data/flow_vault_theme_scores.json`
       - Wave 2 (27% ~6,750 cr): 75% Winning Themes + 25% Fresh Challengers
       - Wave 3 (30% ~7,500 cr): Post-12/11 A/B Winner Scaling + 16:9 Longform Fill
       - Wave 4 (25% ~6,240 cr): Final Vault Completion + Reset D-3 Auto-Burn Safeguard
  4. Fail-Closed `@devil-critic` Sanctuary Gate (BEFORE spending 1 credit):
       - TOM/GBA: 0% AI human faces/portraits/elderly couples/traders/neon charts, Zero-Hangul
       - KFK/KFG: 0% grotesque 3D medical/anatomy/X-ray/skeleton CGI, KFG Zero-Hangul
       - HERO: Korean 2D/cinematic Baek Woon-ho only, 0 real celebrity names, 0 western 3D
       - Global: `EXTERNAL_PAID_VIDEO_API_ENABLED = False`, `SLOT_A` real-UI untouched.
================================================================================
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

KST = dt.timezone(dt.timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
HQ_CLOUD = ROOT / "cloud_automation"
DIV1_CLOUD = ROOT / "1사업부" / "cloud_automation"
# Prefer HQ root `cloud_automation` mirror first so git resets inside `1사업부` never break planner imports
for p in (str(ROOT / "shorts_automation_hq"), str(DIV1_CLOUD), str(HQ_CLOUD)):
    if Path(p).exists() and p not in sys.path:
        sys.path.insert(0, p)

from promo_hard_gate import (  # noqa: E402
    VEO_REQUIRED_FULL_BLEED_16X9_CLAUSE,
    VEO_REQUIRED_FULL_BLEED_9X16_CLAUSE,
    check_veo31_prompt_hard_gate,
)

DEFAULT_TOTAL_CREDITS = 24990
DEFAULT_RESET_DATE = "2026-12-25"  # Verified from Google Flow ULTRA UI: 2026-12-25 11:49 KST
DEFAULT_RESET_AT_KST = "2026-12-25T11:49:00+09:00"
DEFAULT_FAST_UNIT_COST = 20  # Conservative default; auto-calibrated from live Flow UI (10 or 20)
DEFAULT_QUALITY_UNIT_COST = 100
RESET_SAFEGUARD_DAYS = 3

STATE_PATH = ROOT / "data" / "flow_credit_burn_state.json"
QUEUE_PATH = ROOT / "data" / "flow_wave_queue.json"
THEME_SCORES_PATH = ROOT / "data" / "flow_vault_theme_scores.json"
LEDGER_MD_PATH = ROOT / "docs" / "flow_vault_burn_ledger.md"
MANIFEST_PATH = ROOT / "1사업부" / "data" / "flow_vault_manifest.json"
PLAYBOOK_JSON_PATH = ROOT / "data" / "promo_viral_playbook.json"
NICHE_PROFILES_PATH = ROOT / "config" / "niche_profiles.json"


def load_flow_credit_policy(path: Path = NICHE_PROFILES_PATH) -> Dict[str, Any]:
    """Read Wave 3+ credit gate and weekly per-division cap from niche_profiles.json."""
    pol = load_json(path, {}).get("flow_credit_policy")
    return pol if isinstance(pol, dict) else {}

# Confirmed Intent 40 / 40 / 20 balanced allocation
DIVISION_WEIGHTS: Dict[str, float] = {
    "HERO": 0.40,
    "KFK": 0.22,
    "KFG": 0.18,
    "TOM": 0.10,
    "GBA": 0.10,
}

# Quality-First Mandate (2026-12-06 Chairman Directive): 100% Veo 3.1 - Quality (0% Fast shimmer!)
FAST_CREDIT_SHARE = 0.00
QUALITY_CREDIT_SHARE = 1.00

# 2026-12-06 Supreme Kaizen Council (PSC-20261206-07 · #60 Full Burn before 12/25):
# Inter-wave observation hold shortened 48h -> 24h & hard Wave 2 unlock at 2026-12-09 08:15 KST!
WAVE2_HARD_UNLOCK_AT_KST = "2026-12-09T08:15:00+09:00"
# 2026-12-09 Supreme Kaizen Council (PSC-20261209-07):
# Wave 2 exact integer Quality clip allocation (`6,700cr` = 67 clips, leftover `47cr` rolled to Wave 3!)
WAVE2_EXACT_QUALITY_CLIPS: Dict[str, int] = {
    "HERO": 27,
    "KFK": 15,
    "KFG": 12,
    "GBA": 7,
    "TOM": 6,
}

WAVE_SPECS: List[Dict[str, Any]] = [
    {"wave_id": 1, "name": "Wave 1 — Initial Seed & 16:9 Fill", "share": 0.18, "winner_ratio": 0.50, "obs_hours_after": 24},
    {"wave_id": 2, "name": "Wave 2 — 1st Winner Compounding", "share": 0.27, "winner_ratio": 0.70, "obs_hours_after": 24, "exact_quality_clips": WAVE2_EXACT_QUALITY_CLIPS},
    {"wave_id": 3, "name": "Wave 3 — Post-12/11 A/B Scaling", "share": 0.30, "winner_ratio": 0.70, "obs_hours_after": 24},
    {"wave_id": 4, "name": "Wave 4 — Final Vault & D-3 Lock", "share": 0.25, "winner_ratio": 0.80, "obs_hours_after": 0},
]

# ---------------------------------------------------------------------------
# Fail-Closed `@devil-critic` Sanctuary Regexes
# ---------------------------------------------------------------------------
HANGUL_RE = re.compile(r"[\uAC00-\uD7A3]")

GROTESQUE_3D_MEDICAL_RE = re.compile(
    r"(brain|skull|skeleton|skeletal|x[-_ ]?ray|spine|spinal|vertebra|\borgans?\b|lungs?|translucent|"
    r"\bcells?\b|\bdna\b|neuron|neural|nerve|synapse|cartilage|femur|tibia|bone[_\s]matrix|"
    r"hormone|molecule|medical[_\s]anim|blood[_\s]vessel|syringe|injection|needle|hospital\s+surgery)",
    re.I,
)

# Strict 0% AI Face / Human Figure Guard for Financial Divisions (TOM & GBA)
NO_FACE_BROLL_FORBIDDEN_RE = re.compile(
    r"\b(face|faces|portrait|person|people|human|man|woman|men|women|couple|elderly|senior\s+man|"
    r"senior\s+woman|wife|husband|trader|investor|ceo|smiling|laughing|crying|talking\s+head|"
    r"close[- ]?up\s+hand|fingers|robe|bathrobe|coffee\s+cup|candlestick|neon\s+chart|"
    r"holographic\s+chart|trading\s+floor|wall\s+street\s+crowd)\b",
    re.I,
)

HERO_FORBIDDEN_RE = re.compile(
    r"(황영웅|영웅시대|파라다이스|임영웅|송가인|이찬원|western\s+3d|pixar|disney|photorealistic\s+celebrity)",
    re.I,
)

GLOBAL_FORBIDDEN_COPY_RE = re.compile(
    r"(최저가|특가|할인율|폭탄세일|lemonsqueezy|guaranteed\s+return|buy/sell\s+signal|clinical\s+diagnosis)",
    re.I,
)

# Zero-AI-Look Visual Slop Blocker (Chairman Mandate 2026-12-06: must look human-shot / hand-crafted, 0% glossy AI look)
AI_VISUAL_SLOP_PROMPT_RE = re.compile(
    r"\b(ultra[- ]?clean|photorealistic|hyper[- ]?realistic|unreal\s+engine|octane\s+render|8k\s+uhd|"
    r"floating\s+(?:amber\s+|golden\s+)?(?:light\s+)?dust|dust\s+motes|sun\s+flare|lens\s+flare|"
    r"magical\s+glow|ethereal\s+glow|radiant\s+glow|hdr\s+bloom|cinematic\s+glide|"
    r"smooth\s+cinema\s+camera|cyberpunk|holographic|volumetric\s+god\s+rays|"
    r"trending\s+on\s+artstation|anime\s+editorial|3d\s+render)\b",
    re.I,
)

# Per-Division Human Cinematographer / Physical Print-Studio Craft Lock (Standing Directive #61:
# ZERO "35mm", "film stock", "film strip", "vintage frame", "Kodak Portra" — full-bleed edge-to-edge only!)
HUMAN_CAMERA_LOOK_ANCHOR: Dict[str, str] = {
    "HERO": (
        "Hand-painted Korean matte watercolor and gouache frame on textured cold-press cotton paper, "
        "subtle graphite linework, 2900K warm tungsten room tone, authentic traditional 2D animation cadence, "
        "natural matte shadow falloff, zero glossy bloom, zero 3D plastic shading, zero silhouettes."
    ),
    "KFK": (
        "Real lived-in Korean apartment natural-light documentary live-action video with 50mm f/2.8 prime lens, "
        "natural window daylight or 2700K warm bedside lamp, authentic matte wood/fabric/ceramic textures, "
        "subtle natural sensor texture, unmanned interior, completely unoccupied still-life, zero cartoon look, zero glossy HDR sheen."
    ),
    "KFG": (
        "Real lived-in American home natural-light documentary live-action video with 50mm f/2.8 prime lens, "
        "natural morning window daylight or 2700K nightstand lamp, authentic paint/wood/cotton textures, "
        "subtle natural sensor texture, unmanned interior, completely unoccupied still-life, zero cartoon look, zero synthetic gloss."
    ),
    "TOM": (
        "Natural-light live-action documentary video with 50mm f/2.8 prime lens, subtle realistic handheld stabilization, "
        "natural overcast or dramatic side window daylight, muted true-to-life documentary colors, "
        "weathered real-world surfaces, completely unoccupied still-life, zero HDR sheen."
    ),
    "GBA": (
        "Natural-light Japanese live-action documentary video with 50mm f/2.8 prime lens, subtle organic camera breath, "
        "soft diffused morning rain or window daylight, muted calm timber and stone tones, "
        "real unpolished physical surfaces, completely unoccupied still-life, zero artificial gloss."
    ),
}

# ---------------------------------------------------------------------------
# Voice-of-8 Grounded Viral 0.5s Visual-Hook Master Theme Catalog (100% Veo 3.1 Quality)
# Standing Directive #61 Compliant: Unmanned real-world objects, ZERO 35mm/film borders,
# ZERO faces/spoons/rulers/clocks/silhouettes, mandatory full-bleed edge-to-edge clause!
# ---------------------------------------------------------------------------
THEME_LIBRARY: Dict[str, List[Dict[str, Any]]] = {
    "HERO": [
        {
            "theme_tag": "hero_stage_spotlight_baritone",
            "voice_id": "HERO-1",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Hand-painted Korean matte watercolor and gouache frame on heavy cotton paper: "
                "deep crimson velvet stage curtains parting gently in the first second to reveal a warm wooden "
                "vintage vacuum-tube radio booth lit by a soft 2900K desk lamp, warm steam curling upward from a celadon teacup "
                "beside the blank back of a folded cream letter envelope and a normal-proportion classic brushed-brass stand microphone "
                "in soft golden bokeh, slow steady push-in, completely unoccupied still-life, zero silhouettes, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "hero_hometown_autumn_persimmon",
            "voice_id": "HERO-4",
            "aspect_ratio": "16:9",
            "preferred_tier": "Quality",
            "prompt": (
                "Hand-painted Korean ink-and-watercolor wide shot on textured rice paper, crisp autumn wind sweeping "
                "bright orange persimmon leaves past weathered tiled hanok eaves and stone courtyard wall in late afternoon light, "
                "thin woodsmoke rising from a quiet chimney into pale twilight sky, slow contemplative pan, completely unoccupied still-life, "
                "full-bleed 16:9 widescreen, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "hero_mother_warm_kitchen_steam",
            "voice_id": "HERO-8",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Hand-painted Korean matte gouache close-up on textured cotton paper, heavy ceramic lid resting beside "
                "a dark earthenware pot of hot steaming seaweed soup on a scarred wooden kitchen table in pale dawn window light, "
                "thick honest wisps of warm steam curling upward in the first second, calm locked framing, completely unoccupied still-life, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "hero_country_road_lantern_evening",
            "voice_id": "HERO-3",
            "aspect_ratio": "16:9",
            "preferred_tier": "Quality",
            "prompt": (
                "Hand-painted Korean matte watercolor wide shot on rough cotton paper, gentle evening rain streaking "
                "across a nostalgic wooden local train window overlooking passing amber village lights and dark autumn hills at dusk, "
                "quiet rhythmic warmth of hometown memories, completely unoccupied still-life, "
                "full-bleed 16:9 widescreen, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "hero_starry_lake_reflection_calm",
            "voice_id": "HERO-6",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Hand-painted Korean night ink-and-gouache shot on heavy paper grain, single autumn leaf landing softly "
                "onto dark mountain lake water and sending slow concentric ripples through reflected amber shoreline lanterns "
                "under calm indigo sky, soothing nocturnal radio mood, completely unoccupied still-life, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
    ],
    "KFK": [
        {
            "theme_tag": "kfk_bedtime_930_cozy_lamp",
            "voice_id": "KFK-7",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned documentary live-action shot inside a quiet Korean apartment hallway at 10 PM: "
                "cool bluish tablet light spilling softly through the narrow crack of a slightly ajar bedroom door "
                "onto dark oak hallway flooring with long calm doorway shadows, completely empty frame, completely unoccupied still-life, unmanned interior, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "kfk_morning_jump_rope_park",
            "voice_id": "KFK-4",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned documentary live-action shot on a sunlit Korean apartment tiled entryway floor in crisp morning daylight: "
                "a pair of well-worn small junior canvas sneakers placed neatly side by side beside a larger brand-new pair "
                "with soft doorway sunlight drifting gently across the tiles, completely unoccupied still-life, zero logos, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "kfk_sunlit_birch_study_corner",
            "voice_id": "KFK-1",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned documentary side-angle shot inside a sunlit Korean apartment study corner: "
                "a birch wooden student desk and chair with open floor gap under the seat, "
                "warm morning daylight moving gently across matte wood grain and a sheer white curtain, completely unoccupied still-life, unmanned interior, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "kfk_balanced_breakfast_table",
            "voice_id": "KFK-5",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned documentary close-up of a real Korean home dining table in warm morning kitchen window light: "
                "handmade matte ceramic bowls holding steaming soft tofu stew and warm white rice with honest natural steam "
                "curling steadily upward in the first second, no hands, no people, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "kfk_desk_posture_sunlit_study",
            "voice_id": "KFK-2",
            "aspect_ratio": "16:9",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned documentary wide interior shot of a real Korean apartment elementary study corner: "
                "birch wooden desk adjusted low with a solid wooden footrest placed cleanly under an upright study chair, "
                "sheer white apartment window curtain fluttering slowly in natural afternoon breeze, completely unoccupied still-life, "
                "full-bleed 16:9 widescreen, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
    ],
    "KFG": [
        {
            "theme_tag": "kfg_family_growth_ruler_sunlight",
            "voice_id": "KFG-1",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned documentary live-action shot on a sunlit American home hardwood entryway floor in crisp morning daylight: "
                "a pair of scuffed small junior canvas sneakers resting neatly side by side beside a larger brand-new pair "
                "as warm window sunlight shifts gently across the wood planks, completely unoccupied still-life, unmanned interior, zero logos, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "kfg_calm_bedtime_reading_nook",
            "voice_id": "KFG-6",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned documentary handheld shot inside an empty American home hallway at 10 PM: "
                "cool blue tablet glow leaking out from the narrow crack of a slightly ajar bedroom door "
                "casting long soft shadows across quiet hallway hardwood, completely unoccupied still-life, unmanned interior, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "kfg_wholesome_protein_lunchbox",
            "voice_id": "KFG-5",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned documentary side-angle shot of an empty American elementary wooden study desk and chair in soft afternoon light: "
                "clean matte oak tabletop with blank cream sketchbook and a wooden footrest resting neatly underneath the chair, "
                "sheer curtain swaying lightly by the window, completely unoccupied still-life, zero hands, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "kfg_outdoor_backyard_active_play",
            "voice_id": "KFG-8",
            "aspect_ratio": "16:9",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned documentary daylight wide shot on a real sunlit suburban concrete driveway beside green lawn grass: "
                "a scuffed worn leather basketball drops cleanly into frame and bounces rhythmically in crisp afternoon tree shade, "
                "natural motion blur and authentic pavement texture, completely unoccupied still-life, "
                "full-bleed 16:9 widescreen, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
    ],
    "TOM": [
        {
            "theme_tag": "tom_calm_architecture_golden_light",
            "voice_id": "TOM-1",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned live-action documentary shot with 50mm lens, dramatic stormy gray North Atlantic ocean waves "
                "rolling steadily beside a weathered granite stone breakwater wall while the sheltered harbor water behind the wall "
                "stays remarkably calm and mirror-still under overcast morning light, muted documentary color, completely unoccupied still-life, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "tom_serene_coastal_horizon_dawn",
            "voice_id": "TOM-2",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned live-action macro documentary shot with 50mm f/2.8 lens, antique brushed-brass mechanical balance scale "
                "on a scarred dark walnut study desk: the left pan dips gently then settles smoothly back into steady horizontal equilibrium "
                "in natural overcast window light, authentic metal patina, completely unoccupied still-life, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "tom_private_library_oak_desk_detail",
            "voice_id": "TOM-8",
            "aspect_ratio": "16:9",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned live-action interior documentary shot with 50mm lens, heavy autumn rain streaking actively down tall mullioned wooden "
                "library windowpanes while inside on an unoccupied walnut desk a warm 3200K green glass banker lamp calmly lights "
                "a closed plain linen notebook and brass fountain pen, stark storm-versus-shelter contrast, completely unoccupied still-life, "
                "full-bleed 16:9 widescreen, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "tom_alpine_evergreen_mist_stability",
            "voice_id": "TOM-3",
            "aspect_ratio": "16:9",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned live-action close-up documentary shot with 50mm lens, crisp morning breeze through an open oak window "
                "gently fluttering blank cream pages of a closed plain linen journal beside a dark stoneware vase on matte oak wood, "
                "diffused overcast daylight, calm unpolished natural texture, completely unoccupied still-life, "
                "full-bleed 16:9 widescreen, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
    ],
    "GBA": [
        {
            "theme_tag": "gba_kyoto_quiet_cedar_garden_dawn",
            "voice_id": "GBA-1",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned Japanese live-action documentary shot with 50mm f/2.8 lens, real steady rain falling off dark weathered Kyoto "
                "cedar roof eaves into a wet granite water basin while the sheltered dry hinoki wood engawa veranda inside "
                "remains completely dry and quiet, high-contrast storm-versus-shelter stillness, completely unoccupied still-life, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "gba_tokyo_calm_skyline_golden_hour",
            "voice_id": "GBA-2",
            "aspect_ratio": "9:16",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned Japanese garden live-action documentary shot with 50mm lens, traditional weathered bamboo shishi-odoshi water rocker "
                "steadily filling with clear spring water and tipping cleanly downward onto dark wet river stones "
                "in soft overcast Kyoto daylight, calm natural rhythm, completely unoccupied still-life, "
                "full-bleed 9:16 vertical, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "gba_minimal_tatami_study_sunbeam",
            "voice_id": "GBA-4",
            "aspect_ratio": "16:9",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned Japanese interior live-action documentary shot with 50mm f/2.8 lens, matte black Nambu cast-iron kettle pouring "
                "a clean steaming stream of pale green tea into a handmade stoneware teacup resting on a low unfinished cedar table "
                "beside a closed plain cloth notebook in diffused shoji window daylight, completely unoccupied still-life, "
                "full-bleed 16:9 widescreen, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
        {
            "theme_tag": "gba_calm_stone_bridge_koi_pond",
            "voice_id": "GBA-8",
            "aspect_ratio": "16:9",
            "preferred_tier": "Quality",
            "prompt": (
                "Unmanned Japanese live-action documentary wide shot with 50mm lens, brisk natural autumn wind sweeping bright crimson maple leaves "
                "actively across dark rain-dampened stone temple steps beside quiet moss lanterns in diffused afternoon daylight, "
                "authentic unpolished natural color and gentle handheld camera breath, completely unoccupied still-life, "
                "full-bleed 16:9 widescreen, edge-to-edge frame, no black bars, zero text, zero numbers."
            ),
        },
    ],
}


def load_json(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def save_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def init_or_load_burn_state(
    state_path: Path = STATE_PATH,
    total_credits: int = DEFAULT_TOTAL_CREDITS,
    reset_date: str = DEFAULT_RESET_DATE,
) -> Dict[str, Any]:
    existing = load_json(state_path, None)
    if isinstance(existing, dict) and existing.get("schema_version") == "flow-vault-burn-state-v1":
        return existing

    now_iso = dt.datetime.now(KST).isoformat(timespec="seconds")
    div_budgets = {div: int(round(total_credits * wt)) for div, wt in DIVISION_WEIGHTS.items()}
    # Adjust rounding drift onto HERO so sum == total_credits exactly
    drift = total_credits - sum(div_budgets.values())
    div_budgets["HERO"] += drift

    state = {
        "schema_version": "flow-vault-burn-state-v1",
        "intent_ssot": "docs/intent/20261203-flow-24990-vault-burn-plan.md",
        "created_at_kst": now_iso,
        "updated_at_kst": now_iso,
        "starting_credits": total_credits,
        "remaining_credits": total_credits,
        "spent_credits": 0,
        "credits_reset_date": reset_date,
        "credits_reset_at_kst": DEFAULT_RESET_AT_KST if reset_date == DEFAULT_RESET_DATE else f"{reset_date}T11:49:00+09:00",
        "plan_tier": "ULTRA",
        "watermark_enabled": False,
        "unit_costs": {
            "Fast": DEFAULT_FAST_UNIT_COST,
            "Quality": DEFAULT_QUALITY_UNIT_COST,
            "calibrated_live": False,
        },
        "division_budgets": div_budgets,
        "division_spent": {div: 0 for div in DIVISION_WEIGHTS},
        "division_clips_added": {div: 0 for div in DIVISION_WEIGHTS},
        "current_wave": 1,
        "wave_status": {
            str(w["wave_id"]): {
                "name": w["name"],
                "budget_credits": int(round(total_credits * w["share"])),
                "spent_credits": 0,
                "clips_generated": 0,
                "status": "READY" if w["wave_id"] == 1 else "LOCKED",
                "started_at_kst": "",
                "completed_at_kst": "",
                "obs_unlock_at_kst": "",
            }
            for w in WAVE_SPECS
        },
        "history": [],
    }
    return state


def run_critic_sanctuary_gate(job: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Fail-closed `@devil-critic` gate executed BEFORE spending a single Flow credit."""
    reasons: List[str] = []
    div = str(job.get("division") or "").upper()
    prompt = str(job.get("prompt") or "")
    model_tier = str(job.get("model_tier") or "")
    ar = str(job.get("aspect_ratio") or "")
    voice_id = str(job.get("voice_id") or "")

    if div not in DIVISION_WEIGHTS:
        reasons.append(f"invalid_division:{div}")
    if model_tier not in ("Fast", "Quality"):
        reasons.append(f"invalid_model_tier:{model_tier}")
    if ar not in ("9:16", "16:9"):
        reasons.append(f"invalid_aspect_ratio:{ar}")
    if not voice_id:
        reasons.append("missing_voice_of_8_grounding")
    if len(prompt.strip()) < 60:
        reasons.append("prompt_too_vague_under_60chars")
    if GLOBAL_FORBIDDEN_COPY_RE.search(prompt):
        reasons.append("global_sanctuary_forbidden_term")
    if AI_VISUAL_SLOP_PROMPT_RE.search(prompt):
        reasons.append("ai_visual_slop_gloss_token_banned")
    if div in ("TOM", "KFG", "GBA") and HANGUL_RE.search(prompt):
        reasons.append("zero_hangul_violation_on_global_div")
    if div in ("TOM", "GBA") and NO_FACE_BROLL_FORBIDDEN_RE.search(prompt):
        reasons.append("ai_face_or_banned_cliche_on_financial_div")
    if div in ("KFK", "KFG") and GROTESQUE_3D_MEDICAL_RE.search(prompt):
        reasons.append("grotesque_3d_medical_cgi_banned")
    if div != "HERO":
        p_pos_d68 = re.sub(
            r"\b(?:no|zero|without|never|forbid(?:s|den)?)\s+(?:[a-z0-9-]+\s+){0,2}(?:clay|claymation|3d|pixar|cartoon|anime|doyun)\b",
            " ",
            f"{job.get('theme_tag','')} {prompt}",
            flags=re.I,
        )
        if re.search(r"(?:^|[^a-zA-Z0-9])(?:clay|claymation|3d|pixar|cartoon|anime|doyun)(?:$|[^a-zA-Z0-9])", p_pos_d68, re.I):
            reasons.append("directive68_3d_clay_character_banned")
    if div == "HERO" and HERO_FORBIDDEN_RE.search(prompt):
        reasons.append("hero_real_celebrity_or_western_3d_banned")
    if job.get("download_4k_50cr") is True:
        reasons.append("forbidden_4k_50cr_upscale")

    # Standing Directive #61 Veo 3.1 Fail-Closed Prompt Gate (0 film borders/35mm/banned subjects, mandatory full-bleed)
    ok_veo, veo_errs = check_veo31_prompt_hard_gate(prompt, aspect_ratio=ar, div=div)
    if not ok_veo:
        reasons.extend(veo_errs)

    return (len(reasons) == 0), reasons


def compute_days_until_reset(reset_date_str: str, today_kst: Optional[dt.date] = None) -> int:
    today = today_kst or dt.datetime.now(KST).date()
    try:
        rdate = dt.date.fromisoformat(reset_date_str)
        return (rdate - today).days
    except Exception:
        return 28


def evaluate_wave_gate(
    state: Dict[str, Any],
    now_kst: Optional[dt.datetime] = None,
) -> Dict[str, Any]:
    """Check whether current wave can execute now, is in 48h observation hold, or triggers Reset D-3 safeguard."""
    cur_dt = now_kst or dt.datetime.now(KST)
    rem = int(state.get("remaining_credits", 0))
    if rem <= 0:
        return {"can_run": False, "reason": "credits_exhausted", "reset_safeguard": False, "wave_id": state["current_wave"]}

    days_left = compute_days_until_reset(str(state.get("credits_reset_date") or DEFAULT_RESET_DATE), cur_dt.date())
    reset_safeguard = days_left <= RESET_SAFEGUARD_DAYS

    wid = int(state.get("current_wave", 1))
    wrec = state["wave_status"].get(str(wid), {})
    w_status = str(wrec.get("status") or "READY")

    if reset_safeguard:
        return {
            "can_run": True,
            "reason": f"reset_d3_safeguard_active(days_left={days_left})",
            "reset_safeguard": True,
            "days_until_reset": days_left,
            "wave_id": 4,
        }

    if w_status == "OBSERVING":
        # 2026-12-06 PSC-07 Hard Wave 2 Unlock: 2026-12-09 08:15 KST overrides lingering Wave 1 hold
        if wid == 1:
            try:
                hard_w2 = dt.datetime.fromisoformat(WAVE2_HARD_UNLOCK_AT_KST)
                if cur_dt >= hard_w2:
                    return {
                        "can_run": True,
                        "reason": "wave_2_hard_unlock_20261209_0815_kst",
                        "reset_safeguard": False,
                        "days_until_reset": days_left,
                        "wave_id": 2,
                    }
            except Exception:
                pass
        unlock_raw = str(wrec.get("obs_unlock_at_kst") or "")
        if unlock_raw:
            try:
                unlock_dt = dt.datetime.fromisoformat(unlock_raw)
                if unlock_dt.tzinfo is None:
                    unlock_dt = unlock_dt.replace(tzinfo=KST)
                if cur_dt < unlock_dt:
                    return {
                        "can_run": False,
                        "reason": f"wave_{wid}_observing_until_{unlock_dt.isoformat(timespec='minutes')}",
                        "reset_safeguard": False,
                        "days_until_reset": days_left,
                        "wave_id": wid,
                    }
            except Exception:
                pass
        # Observation window completed -> advance wave cleanly!
        next_wid = min(4, wid + 1)
        target_wid, ready_reason = next_wid, f"wave_{wid}_obs_complete_advance_to_{next_wid}"
    else:
        target_wid, ready_reason = wid, f"wave_{wid}_ready"

    pol = load_flow_credit_policy()
    wave3_at_raw = str(pol.get("wave3_active_from_kst") or "").strip()
    wave3_from = str(pol.get("wave3_active_from") or "").strip()
    if target_wid >= 3 and (wave3_at_raw or wave3_from):
        # KZN-20261214-01 (PSC-20261214-07): enforce exact KST timestamp (08:15 KST, never 00:00 date-only unlock!)
        gate_iso = wave3_at_raw or (f"{wave3_from}T08:15:00+09:00" if len(wave3_from) == 10 else wave3_from)
        try:
            gate_dt = dt.datetime.fromisoformat(gate_iso)
            if gate_dt.tzinfo is None:
                gate_dt = gate_dt.replace(tzinfo=KST)
            if cur_dt < gate_dt:
                return {
                    "can_run": False,
                    "reason": f"wave_{target_wid}_locked_until_{gate_dt.isoformat(timespec='minutes')}",
                    "reset_safeguard": False,
                    "days_until_reset": days_left,
                    "wave_id": target_wid,
                }
        except Exception:
            if wave3_from and cur_dt.date().isoformat() < wave3_from:
                return {"can_run": False, "reason": f"wave_{target_wid}_locked_until_{wave3_from}", "reset_safeguard": False, "days_until_reset": days_left, "wave_id": target_wid}

    return {"can_run": True, "reason": ready_reason, "reset_safeguard": False, "days_until_reset": days_left, "wave_id": target_wid}


def load_theme_weights(theme_scores_path: Path = THEME_SCORES_PATH) -> Dict[str, float]:
    """
    Load 48h/7d empirical performance multipliers per theme_tag (default 1.0; >=1.5x -> 2.0, demoted -> 0.0).
    2026-12-06 PSC-07 Fallback: when fewer than 4 themes have matured in `flow_vault_theme_scores.json`,
    overlays empirical winner weights from `promo_viral_playbook.json` / `promo_post_metrics` (70:30 split)
    so Wave 2 unlocks cleanly on 2026-12-09 08:15 KST without stalling on empty 48h theme scores.
    """
    data = load_json(theme_scores_path, {})
    weights: Dict[str, float] = {}
    themes = data.get("themes") if isinstance(data, dict) else None
    if isinstance(themes, dict):
        for tag, info in themes.items():
            if not isinstance(info, dict):
                continue
            verdict = str(info.get("verdict") or "").upper()
            if verdict == "PROMOTED_CHAMPION":
                weights[tag] = 2.0
            elif verdict == "DEMOTED_035X":
                weights[tag] = 0.0  # Exclude proven losers from future credit burn
            else:
                weights[tag] = max(0.5, min(2.0, float(info.get("weight", 1.0) or 1.0)))

    if len(weights) < 4:
        # Empirical winner fallback grounded in promo_post_metrics & promo_viral_playbook (2026-12-06)
        empirical_winners = {
            "kfk_desk_posture_sunlit_study": 2.0,       # 521 views (17.4x median)
            "kfk_bedtime_930_cozy_lamp": 1.7,           # High-retention 0.8s light-off hook
            "tom_calm_architecture_golden_light": 2.0,  # 74 views (10.6x) + Bluesky 20 clicks
            "tom_serene_coastal_horizon_dawn": 1.6,     # Balance / cash-drag series
            "kfg_family_growth_ruler_sunlight": 2.0,    # 184 views (17.5x) + /yt-sample 6 clicks
            "kfg_calm_bedtime_reading_nook": 1.6,       # 3.5x yt-list winner pairing
            "gba_kyoto_quiet_cedar_garden_dawn": 2.0,   # GBA catch-up priority + 18.5x yt-list
            "gba_tokyo_calm_skyline_golden_hour": 1.7,  # Shishi-odoshi 0.5s visual hook
            "hero_stage_spotlight_baritone": 2.0,       # HERO core 82.0 median anchor
            "hero_hometown_autumn_persimmon": 1.7,      # 16:9 Friday longform anchor
        }
        for tag, wt in empirical_winners.items():
            weights.setdefault(tag, wt)
    return weights


def plan_wave_jobs(
    state: Dict[str, Any],
    wave_id: Optional[int] = None,
    theme_weights: Optional[Dict[str, float]] = None,
    reset_safeguard: bool = False,
) -> Dict[str, Any]:
    """
    Generate the complete council-approved clip queue for a wave strictly respecting:
      - 40 / 40 / 20 balanced division split
      - 70% Fast / 30% Quality hybrid credit split
      - 100% `@devil-critic` sanctuary validation
    """
    wid = int(wave_id or state.get("current_wave", 1))
    wspec = next((w for w in WAVE_SPECS if w["wave_id"] == wid), WAVE_SPECS[0])
    fast_cost = max(1, int(state["unit_costs"].get("Fast", DEFAULT_FAST_UNIT_COST)))
    qual_cost = max(1, int(state["unit_costs"].get("Quality", DEFAULT_QUALITY_UNIT_COST)))
    rem_credits = int(state.get("remaining_credits", DEFAULT_TOTAL_CREDITS))

    if reset_safeguard:
        wave_budget = rem_credits
    else:
        wrec = state["wave_status"].get(str(wid), {})
        planned_total = int(wrec.get("budget_credits") or round(state["starting_credits"] * wspec["share"]))
        already_spent = int(wrec.get("spent_credits") or 0)
        wave_budget = min(rem_credits, max(0, planned_total - already_spent))

    weights = theme_weights if theme_weights is not None else load_theme_weights()
    weekly_cap = int(load_flow_credit_policy().get("max_new_flow_clips_per_div_per_week") or 0)
    jobs: List[Dict[str, Any]] = []
    rejected_jobs: List[Dict[str, Any]] = []
    div_summary: Dict[str, Dict[str, int]] = {}

    exact_q_map = wspec.get("exact_quality_clips") if (not reset_safeguard and isinstance(wspec.get("exact_quality_clips"), dict)) else None
    for div, share in DIVISION_WEIGHTS.items():
        if exact_q_map and div in exact_q_map and FAST_CREDIT_SHARE == 0.0:
            n_qual = int(exact_q_map[div])
            n_fast = 0
            div_budget = n_qual * qual_cost
        else:
            div_budget = int(round(wave_budget * share))
            qual_budget = int(round(div_budget * QUALITY_CREDIT_SHARE))
            fast_budget = max(0, div_budget - qual_budget)

            n_qual = qual_budget // qual_cost
            n_fast = fast_budget // fast_cost
            # Under 100% Quality-First mode, NEVER downgrade leftover budget into cheap Fast clips!
            if FAST_CREDIT_SHARE > 0.0:
                leftover = (qual_budget - n_qual * qual_cost) + (fast_budget - n_fast * fast_cost)
                n_fast += leftover // fast_cost
            else:
                n_fast = 0
                # Ensure every division gets at least 1 Quality clip if wave_budget permits
                if n_qual == 0 and div_budget >= qual_cost // 2 and rem_credits >= qual_cost:
                    n_qual = 1
        if wid >= 3 and not reset_safeguard and weekly_cap > 0:
            n_qual = min(n_qual, weekly_cap)

        div_themes = THEME_LIBRARY[div]
        # Filter out demoted (weight == 0.0); rank winners first
        active_themes = [t for t in div_themes if weights.get(t["theme_tag"], 1.0) > 0.0] or div_themes
        active_themes.sort(key=lambda t: -weights.get(t["theme_tag"], 1.0))

        qual_themes = [t for t in active_themes if t.get("preferred_tier") == "Quality"] or active_themes
        fast_themes = [t for t in active_themes if t.get("preferred_tier") == "Fast"] or active_themes

        camera_variants = (
            "Natural diffused morning window light, locked-off 50mm tripod framing with subtle ambient environmental movement.",
            "Soft overcast daylight, gentle slow lateral track on wooden rail, muted true-to-life color grade.",
            "Quiet north-facing daylight, steady eye-level 50mm documentary composition with organic matte texture.",
            "Warm 3200K practical room lamp lighting, calm static observational framing with natural soft shadow falloff.",
            "Crisp natural daylight with gentle cloud-filtered shadows, subtle realistic lens depth of field, matte unpolished finish.",
        )
        look_anchor = HUMAN_CAMERA_LOOK_ANCHOR.get(div, "")
        seq = 1
        div_planned_cr = 0
        for tier, count, pool, unit_c in (
            ("Quality", n_qual, qual_themes, qual_cost),
            ("Fast", n_fast, fast_themes, fast_cost),
        ):
            for i in range(count):
                th = pool[i % len(pool)]
                variant_note = camera_variants[(i // max(1, len(pool))) % len(camera_variants)]
                fb_clause = VEO_REQUIRED_FULL_BLEED_9X16_CLAUSE if th["aspect_ratio"] == "9:16" else VEO_REQUIRED_FULL_BLEED_16X9_CLAUSE
                assembled_prompt = f"{th['prompt']} {variant_note} {look_anchor}".strip()
                if fb_clause not in assembled_prompt.lower():
                    assembled_prompt = f"{assembled_prompt} {fb_clause}."
                job = {
                    "job_id": f"W{wid}_{div}_{tier[0]}{seq:03d}",
                    "wave_id": wid,
                    "division": div,
                    "model_tier": tier,
                    "flow_model_label": "Veo 3.1 - Quality" if tier == "Quality" else "Veo 3.1 - Fast",
                    "credit_cost": unit_c,
                    "aspect_ratio": th["aspect_ratio"],
                    "theme_tag": th["theme_tag"],
                    "voice_id": th["voice_id"],
                    "theme_weight": weights.get(th["theme_tag"], 1.0),
                    "prompt": assembled_prompt,
                    "human_look_v2": True,
                    "download_4k_50cr": False,
                    "status": "PENDING",
                }
                ok, errs = run_critic_sanctuary_gate(job)
                if ok:
                    jobs.append(job)
                    div_planned_cr += unit_c
                    seq += 1
                else:
                    rejected_jobs.append({"job_id": job["job_id"], "reasons": errs})

        div_summary[div] = {
            "budget_target": div_budget,
            "planned_credits": div_planned_cr,
            "quality_clips": sum(1 for j in jobs if j["division"] == div and j["model_tier"] == "Quality"),
            "fast_clips": sum(1 for j in jobs if j["division"] == div and j["model_tier"] == "Fast"),
            "ar_16x9_clips": sum(1 for j in jobs if j["division"] == div and j["aspect_ratio"] == "16:9"),
        }

    total_planned_cr = sum(j["credit_cost"] for j in jobs)
    qual_cr = sum(j["credit_cost"] for j in jobs if j["model_tier"] == "Quality")
    fast_cr = sum(j["credit_cost"] for j in jobs if j["model_tier"] == "Fast")

    return {
        "ok": len(rejected_jobs) == 0,
        "generated_at_kst": dt.datetime.now(KST).isoformat(timespec="seconds"),
        "wave_id": wid,
        "wave_name": wspec["name"],
        "reset_safeguard": reset_safeguard,
        "wave_budget_credits": wave_budget,
        "planned_credits": total_planned_cr,
        "fast_credits": fast_cr,
        "quality_credits": qual_cr,
        "fast_share_pct": round((fast_cr / total_planned_cr) * 100, 1) if total_planned_cr else 0.0,
        "quality_share_pct": round((qual_cr / total_planned_cr) * 100, 1) if total_planned_cr else 0.0,
        "total_jobs": len(jobs),
        "rejected_count": len(rejected_jobs),
        "rejected_jobs": rejected_jobs,
        "division_summary": div_summary,
        "jobs": jobs,
    }


def render_burn_ledger_md(state: Dict[str, Any], wave_plan: Optional[Dict[str, Any]] = None) -> str:
    now_str = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    days_left = compute_days_until_reset(str(state.get("credits_reset_date") or DEFAULT_RESET_DATE))
    reset_at = str(state.get("credits_reset_at_kst") or state.get("credits_reset_date") or DEFAULT_RESET_DATE)
    wm_label = "OFF" if state.get("watermark_enabled") is False else "ON"
    lines = [
        "# Dream Company — Google Flow 24,990 크레딧 위원회 자율 소진 원장 (`docs/flow_vault_burn_ledger.md`)",
        "",
        f"> **최종 갱신**: `{now_str}` · **근거 의도서**: `docs/intent/20261203-flow-24990-vault-burn-plan.md`",
        f"> **크레딧 현황**: 초기 `{state['starting_credits']:,} cr` ({state.get('plan_tier', 'ULTRA')} · 워터마크 `{wm_label}`) · 소진 `{state['spent_credits']:,} cr` · **잔여 `{state['remaining_credits']:,} cr`** · 초기화 `{reset_at}` (`D-{days_left}`, D-3 안전소진 자동 발동)",
        f"> **실측 모델 단가**: `Veo 3.1 - Fast = {state['unit_costs']['Fast']} cr` · `Veo 3.1 - Quality = {state['unit_costs']['Quality']} cr` (`calibrated_live={state['unit_costs']['calibrated_live']}` · 다운로드 `1080p/720p 0cr` · `4K 50cr` 영구 차단)",
        "",
        "## 1. 5개 사업부 균형 배분 현황 (40 / 40 / 20 · `SLOT_A` 100% 불변)",
        "",
        "| 사업부 | 목표 비중 | 총 배정 크레딧 | 누적 소진 | 신규 적재 클립 | 성역 가드 |",
        "| :---: | :---: | :---: | :---: | :---: | :--- |",
    ]
    guards = {
        "HERO": "한국 2D·백운호 고유 IP · 실존 가수 0건",
        "KFK": "혐오 3D 해부/의료 CGI 0건 · SLOT_A 불변",
        "KFG": "Zero-Hangul · 혐오 3D CGI 0건 · SLOT_A 불변",
        "TOM": "AI 인물/얼굴 0% 무인물 B-roll · Zero-Hangul",
        "GBA": "AI 인물/얼굴 0% 무인물 B-roll · Zero-Hangul",
    }
    for div, wt in DIVISION_WEIGHTS.items():
        b = state["division_budgets"].get(div, 0)
        s = state["division_spent"].get(div, 0)
        c = state["division_clips_added"].get(div, 0)
        lines.append(f"| **{div}** | `{int(wt*100)}%` | `{b:,} cr` | `{s:,} cr` | `{c}` | {guards[div]} |")

    lines.extend([
        "",
        "## 2. 4-웨이브(Wave) 성과 피드백 소진 현황",
        "",
        "| Wave | 명칭 | 배정 크레딧 | 소진 크레딧 | 생성 클립 | 상태 | 관측 해제 시각 (KST) |",
        "| :---: | :--- | :---: | :---: | :---: | :---: | :---: |",
    ])
    for w in WAVE_SPECS:
        ws = state["wave_status"][str(w["wave_id"])]
        lines.append(
            f"| `Wave {w['wave_id']}` | {ws['name']} | `{ws['budget_credits']:,} cr` | `{ws['spent_credits']:,} cr` | "
            f"`{ws['clips_generated']}` | `{ws['status']}` | {ws['obs_unlock_at_kst'] or '-'} |"
        )

    if wave_plan:
        lines.extend([
            "",
            f"## 3. 활성 큐 요약 (`Wave {wave_plan['wave_id']}` — 총 `{wave_plan['total_jobs']}`클립 · `{wave_plan['planned_credits']:,} cr` · Fast `{wave_plan['fast_share_pct']}%` / Quality `{wave_plan['quality_share_pct']}%` · Critic 기각 `{wave_plan['rejected_count']}건`)",
            "",
            "| 사업부 | 배정 목표 | 계획 크레딧 | Quality 클립 | Fast 클립 | 16:9 롱폼 클립 |",
            "| :---: | :---: | :---: | :---: | :---: | :---: |",
        ])
        for div in DIVISION_WEIGHTS:
            ds = wave_plan["division_summary"][div]
            lines.append(
                f"| **{div}** | `{ds['budget_target']:,} cr` | `{ds['planned_credits']:,} cr` | "
                f"`{ds['quality_clips']}` | `{ds['fast_clips']}` | `{ds['ar_16x9_clips']}` |"
            )

    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Dream Company Flow 24,990-Credit Autonomous Council Planner")
    parser.add_argument("--plan-wave", type=int, default=0, help="Wave ID to plan (0 = auto current wave)")
    parser.add_argument("--reset-date", type=str, default="", help="Optional YYYY-MM-DD monthly credit reset date")
    parser.add_argument("--write", action="store_true", help="Write state JSON, wave queue JSON, and ledger MD")
    parser.add_argument("--dry-run", action="store_true", help="Print plan JSON without modifying disk files")
    parser.add_argument("--json", action="store_true", help="Output pure JSON")
    args = parser.parse_args()

    state = init_or_load_burn_state(
        state_path=STATE_PATH,
        total_credits=DEFAULT_TOTAL_CREDITS,
        reset_date=args.reset_date or DEFAULT_RESET_DATE,
    )
    if args.reset_date:
        state["credits_reset_date"] = args.reset_date

    gate = evaluate_wave_gate(state)
    target_wave = args.plan_wave if args.plan_wave > 0 else int(gate["wave_id"])
    plan = plan_wave_jobs(state, wave_id=target_wave, reset_safeguard=bool(gate.get("reset_safeguard")))

    if args.write and not args.dry_run:
        state["updated_at_kst"] = dt.datetime.now(KST).isoformat(timespec="seconds")
        save_json_atomic(STATE_PATH, state)
        save_json_atomic(QUEUE_PATH, plan)
        LEDGER_MD_PATH.parent.mkdir(parents=True, exist_ok=True)
        LEDGER_MD_PATH.write_text(render_burn_ledger_md(state, plan), encoding="utf-8")

    out = {"gate": gate, "plan_summary": {k: v for k, v in plan.items() if k != "jobs"}, "sample_jobs": plan["jobs"][:5]}
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(
            f"[Flow Council Planner] Wave {plan['wave_id']} ({plan['wave_name']}) | "
            f"Gate={gate['reason']} | Jobs={plan['total_jobs']} | Credits={plan['planned_credits']:,} "
            f"(Fast {plan['fast_share_pct']}% / Quality {plan['quality_share_pct']}%) | CriticRejected={plan['rejected_count']}"
        )
    return 0 if plan["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
