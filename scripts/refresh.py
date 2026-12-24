#!/usr/bin/env python3
"""
Refresh ForeverEcon prices into assets/data.js

Reads the public item pages on foreverecon.com (robots.txt allows /), pulls the
same five numbers the site shows -- current price, lowest buyout, listed depth,
estimated sold/day, 7-day trend and vendor price -- for the fishing, alchemy,
cooking, engineering and leatherworking catalogs, and rewrites assets/data.js.

Market
------
Every request carries the `fe_market=us-pvp-alliance` cookie, which is how the
public pages render the US PvP Alliance market ("Prices for PvP Alliance US").
The scraper checks that label on every page and refuses to save data if the
site ever stops honouring it, so the board can never silently mix markets.

Design notes
------------
* No third-party packages. GitHub Actions has Python preinstalled.
* ~1,239 unique item pages per run (all items referenced by the five catalogs;
  shared materials are fetched once), one persistent HTTPS connection with at
  least 0.55 s between request starts, a descriptive UA, gzip and retries. If
  too many pages fail, the source challenges us (HTTP 403/429), or buyouts stop
  parsing, the run exits non-zero and keeps the last good snapshot.
* A failed page never blanks the board: the previous value is kept from
  data/latest.json, and the item is flagged as stale.
* Every run appends one line to data/history.jsonl so you build your own trend.

Usage
-----
    python3 scripts/refresh.py            # normal refresh
    python3 scripts/refresh.py --dry-run  # fetch + print, write nothing
"""

from __future__ import annotations

import argparse
import gzip
import html as html_mod
import http.client
import json
import re
import sys
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from alchemy_catalog import ALCHEMY_ITEMS, ALCHEMY_RECIPES  # noqa: E402
from cooking_catalog import COOKING_CATS, COOKING_ITEMS, COOKING_RECIPES  # noqa: E402
from engineering_catalog import (  # noqa: E402
    ENGINEERING_CATS, ENGINEERING_ITEMS, ENGINEERING_RECIPES,
)
from leatherworking_catalog import (  # noqa: E402
    LEATHERWORKING_CATS, LEATHERWORKING_ITEMS, LEATHERWORKING_RECIPES,
)

ROOT = SCRIPT_DIR.parent
DATA_DIR = ROOT / "data"
HISTORY = DATA_DIR / "history.jsonl"
CACHE = DATA_DIR / "latest.json"
OUT_JS = ROOT / "assets" / "data.js"
CONFIG = ROOT / "assets" / "config.js"

BASE = "https://foreverecon.com"
HOST = "foreverecon.com"
MARKET_ID = "us-pvp-alliance"
MARKET = "PvP Alliance US"          # how ForeverEcon labels this market
COOKIE = f"fe_market={MARKET_ID}"
UA = (
    "GuildProfitBoard/2.0 (personal guild dashboard; "
    "reads ~1,239 public pages every 30 min; contact: set-your-email-here)"
)
# Deliberately one request at a time on one keep-alive connection; measure the
# gap from request start to request start. 1239 pages then take ~11 minutes.
MIN_INTERVAL = 0.55
TIMEOUT = 25
REQUEST_HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Cookie": COOKIE,
    "Connection": "keep-alive",
}

ALCHEMY_CATS = {
    "flask": "Flasks",
    "elixir": "Potions & elixirs",
    "transmute": "Transmutes",
    "goods": "Trade goods",
}
COOLDOWN_SOURCE = "ForeverEcon /cooldowns, client build 1.60.1.70938"

# --------------------------------------------------------------------------
# Catalog.  slug = the /item/<slug> path on foreverecon.com.
# kind: fish | clam | pearl | meat | cooked | reagent
# zones/skill are the site's Classic-era data (not re-verified in Forever).
# --------------------------------------------------------------------------
CATALOG = [
    # ---- fish -------------------------------------------------------------
    dict(key="darkclaw-lobster", slug="i-darkclaw-lobster", name="Darkclaw Lobster",
         kind="fish", skill=205, water="Open water",
         zones=["Tanaris", "Feralas", "Azshara", "Dustwallow Marsh", "Swamp of Sorrows"]),
    dict(key="whitescale-salmon", slug="i-raw-whitescale-salmon", name="Raw Whitescale Salmon",
         kind="fish", skill=330, water="Open water",
         zones=["Azshara", "Winterspring"]),
    dict(key="sunscale-salmon", slug="i-raw-sunscale-salmon", name="Raw Sunscale Salmon",
         kind="fish", skill=330, water="Pools & open water", note="Daytime only",
         zones=["Azshara", "Feralas", "Winterspring"]),
    dict(key="nightfin-snapper", slug="raw-nightfin-snapper", name="Raw Nightfin Snapper",
         kind="fish", skill=330, water="Pools & open water", note="Night only",
         zones=["Feralas", "Moonglade", "Western Plaguelands", "Azshara"]),
    dict(key="winter-squid", slug="winter-squid", name="Winter Squid",
         kind="fish", skill=330, water="Open water", note="Winterspring only",
         zones=["Winterspring"]),
    dict(key="stonescale-eel", slug="i-stonescale-eel", name="Stonescale Eel",
         kind="fish", skill=230, water="Pools & open water",
         zones=["Azshara", "Feralas", "Tanaris", "Blasted Lands"]),
    dict(key="glossy-mightfish", slug="i-raw-glossy-mightfish", name="Raw Glossy Mightfish",
         kind="fish", skill=230, water="Open water",
         zones=["Azshara", "Feralas", "Tanaris"]),
    dict(key="spotted-yellowtail", slug="i-raw-spotted-yellowtail", name="Raw Spotted Yellowtail",
         kind="fish", skill=205, water="Open water",
         zones=["Stranglethorn Vale", "Tanaris", "Feralas", "Azshara"]),
    dict(key="mithril-head-trout", slug="i-mithril-head-trout", name="Raw Mithril Head Trout",
         kind="fish", skill=205, water="Open water",
         zones=["Stranglethorn Vale", "Badlands", "Swamp of Sorrows", "Desolace", "Dustwallow Marsh"]),
    dict(key="deviate-fish", slug="i-deviate-fish", name="Deviate Fish",
         kind="fish", skill=55, water="Pools & open water",
         zones=["The Barrens"]),
    dict(key="greater-sagefish", slug="i-raw-greater-sagefish", name="Raw Greater Sagefish",
         kind="fish", skill=230, water="Pools only",
         zones=["The Hinterlands", "Felwood", "Un'Goro Crater", "Azshara"]),
    dict(key="spinefin-halibut", slug="i-raw-spinefin-halibut", name="Raw Spinefin Halibut",
         kind="fish", skill=330, water="Open water",
         zones=["Eastern Plaguelands", "Western Plaguelands"]),
    dict(key="firefin-snapper", slug="i-firefin-snapper", name="Firefin Snapper",
         kind="fish", skill=130, water="Pools & open water",
         zones=["Stranglethorn Vale", "Desolace", "Arathi Highlands", "Hillsbrad Foothills", "Tanaris"]),
    dict(key="oily-blackmouth", slug="i-oily-blackmouth", name="Oily Blackmouth",
         kind="fish", skill=55, water="Pools & open water",
         zones=["Westfall", "Darkshore", "Wetlands", "Stranglethorn Vale", "Desolace"]),
    dict(key="redgill", slug="i-raw-redgill", name="Raw Redgill",
         kind="fish", skill=230, water="Open water",
         zones=["Tanaris", "Feralas", "Azshara"]),
    dict(key="sagefish", slug="i-raw-sagefish", name="Raw Sagefish",
         kind="fish", skill=130, water="Pools only",
         zones=["Thousand Needles", "Dustwallow Marsh", "Wetlands", "Ashenvale", "Hillsbrad Foothills"]),
    dict(key="plated-armorfish", slug="i-raw-plated-armorfish", name="Raw Plated Armorfish",
         kind="fish", skill=230, water="Open water",
         zones=["Azshara", "Feralas", "Tanaris", "Blasted Lands"]),
    dict(key="summer-bass", slug="i-raw-summer-bass", name="Raw Summer Bass",
         kind="fish", skill=130, water="Open water", note="Seasonal (Classic: summer)",
         zones=["Hillsbrad Foothills", "Arathi Highlands", "The Hinterlands"]),

    # ---- clams + pearls ---------------------------------------------------
    dict(key="golden-pearl", slug="golden-pearl", name="Golden Pearl",
         kind="pearl", skill=230, water="From clams",
         zones=["Tanaris", "Azshara", "Feralas", "Winterspring"]),
    dict(key="black-pearl", slug="i-black-pearl", name="Black Pearl",
         kind="pearl", skill=230, water="From clams",
         zones=["Tanaris", "Azshara", "Feralas", "Winterspring"]),
    dict(key="iridescent-pearl", slug="i-iridescent-pearl", name="Iridescent Pearl",
         kind="pearl", skill=130, water="From clams",
         zones=["Stranglethorn Vale", "Hillsbrad Foothills", "Desolace", "Dustwallow Marsh"]),
    dict(key="small-lustrous-pearl", slug="i-small-lustrous-pearl", name="Small Lustrous Pearl",
         kind="pearl", skill=55, water="From clams",
         zones=["Westfall", "Loch Modan", "Darkshore", "Wetlands"]),
    dict(key="zesty-clam-meat", slug="i-zesty-clam-meat", name="Zesty Clam Meat",
         kind="meat", skill=230, water="From clams", zones=["Tanaris"]),
    dict(key="tangy-clam-meat", slug="i-tangy-clam-meat", name="Tangy Clam Meat",
         kind="meat", skill=130, water="From clams", zones=["Stranglethorn Vale"]),
    dict(key="clam-meat", slug="i-clam-meat", name="Clam Meat",
         kind="meat", skill=55, water="From clams", zones=["Westfall"]),
    dict(key="giant-clam-meat", slug="i-giant-clam-meat", name="Giant Clam Meat",
         kind="meat", skill=None, water="From clams", zones=[]),

    # ---- cooked -----------------------------------------------------------
    dict(key="lobster-stew", slug="i-lobster-stew", name="Lobster Stew", kind="cooked"),
    dict(key="baked-salmon", slug="i-baked-salmon", name="Baked Salmon", kind="cooked"),
    dict(key="cooked-yellowtail", slug="i-spotted-yellowtail", name="Spotted Yellowtail", kind="cooked"),
    dict(key="poached-sunscale", slug="i-poached-sunscale-salmon", name="Poached Sunscale Salmon", kind="cooked"),
    dict(key="cooked-mightfish", slug="i-cooked-glossy-mightfish", name="Cooked Glossy Mightfish", kind="cooked"),
    dict(key="cooked-halibut", slug="i-spinefin-halibut", name="Spinefin Halibut", kind="cooked"),
    dict(key="grilled-squid", slug="grilled-squid", name="Grilled Squid", kind="cooked"),
    dict(key="nightfin-soup", slug="nightfin-soup", name="Nightfin Soup", kind="cooked"),
    dict(key="sagefish-delight", slug="i-sagefish-delight", name="Sagefish Delight", kind="cooked"),

    # ---- reagents ---------------------------------------------------------
    dict(key="soothing-spices", slug="soothing-spices", name="Soothing Spices", kind="reagent"),
    dict(key="spring-water", slug="refreshing-spring-water", name="Refreshing Spring Water", kind="reagent"),
    dict(key="stonescale-oil", slug="stonescale-oil", name="Stonescale Oil", kind="reagent"),
]

# recipe: output key -> list of (input key, qty, is_fish)
RECIPES = {
    "lobster-stew":        dict(inputs=[("darkclaw-lobster", 1, True), ("spring-water", 1, False)]),
    "baked-salmon":        dict(inputs=[("whitescale-salmon", 1, True), ("soothing-spices", 1, False)]),
    "cooked-yellowtail":   dict(inputs=[("spotted-yellowtail", 1, True)]),
    "poached-sunscale":    dict(inputs=[("sunscale-salmon", 1, True)]),
    "cooked-mightfish":    dict(inputs=[("glossy-mightfish", 1, True), ("soothing-spices", 1, False)]),
    "cooked-halibut":      dict(inputs=[("spinefin-halibut", 1, True)]),
    "grilled-squid":       dict(inputs=[("winter-squid", 1, True), ("soothing-spices", 1, False)]),
    "nightfin-soup":       dict(inputs=[("nightfin-snapper", 1, True), ("spring-water", 1, False)]),
    "sagefish-delight":    dict(inputs=[("greater-sagefish", 1, True), ("soothing-spices", 1, False)]),
}

ZONES = [
    dict(name="Tanaris", skill=230, hub="Gadgetzan", access="Neutral hub", tier=1,
         catches=["darkclaw-lobster", "golden-pearl", "black-pearl", "zesty-clam-meat",
                  "stonescale-eel", "spotted-yellowtail", "glossy-mightfish", "mithril-head-trout"],
         note="The one zone where the whole loot table sells. Clams at skill 230, not 330."),
    dict(name="Feralas", skill=330, hub="Feathermoon Stronghold", access="Alliance town", tier=1,
         catches=["nightfin-snapper", "sunscale-salmon", "darkclaw-lobster", "golden-pearl",
                  "stonescale-eel", "glossy-mightfish", "redgill"],
         note="Nightfin at night, Sunscale by day. Best single-zone variety for cooking."),
    dict(name="Azshara", skill=330, hub="Talrendis Point", access="Alliance FP", tier=2,
         catches=["whitescale-salmon", "sunscale-salmon", "nightfin-snapper", "darkclaw-lobster",
                  "golden-pearl", "greater-sagefish", "stonescale-eel"],
         note="The Alliance route to Whitescale Salmon and Baked Salmon."),
    dict(name="Winterspring", skill=330, hub="Everlook", access="Neutral hub", tier=2,
         catches=["winter-squid", "whitescale-salmon", "sunscale-salmon", "golden-pearl"],
         note="Only source of Winter Squid. Stockpile before the Dec 9 raid unlock."),
    dict(name="Dustwallow Marsh", skill=205, hub="Theramore", access="Alliance town", tier=3,
         catches=["darkclaw-lobster", "mithril-head-trout", "greater-sagefish", "tangy-clam-meat"],
         note="Lowest-skill lobster on the Alliance side."),
    dict(name="Stranglethorn Vale", skill=205, hub="Booty Bay", access="Neutral hub", tier=3,
         catches=["mithril-head-trout", "spotted-yellowtail", "firefin-snapper",
                  "oily-blackmouth", "tangy-clam-meat"],
         note="Deep pool-fishing market, low unit value."),
    dict(name="Blasted Lands", skill=330, hub="Nethergarde Keep", access="Alliance town", tier=3,
         catches=["stonescale-eel", "plated-armorfish"],
         note="Stonescale Eel swarms; deepest market on the board."),
    dict(name="The Hinterlands", skill=230, hub="Aerie Peak", access="Alliance town", tier=4,
         catches=["greater-sagefish"],
         note="Sagefish pools, but cooking sagefish loses money. Sell raw."),
    dict(name="Felwood", skill=330, hub="Emerald Sanctuary", access="Alliance town", tier=4,
         catches=["greater-sagefish", "nightfin-snapper"],
         note="Sagefish pools plus night-only Nightfin."),
    dict(name="The Barrens", skill=55, hub="Ratchet", access="Neutral hub", tier=4,
         catches=["deviate-fish"],
         note="Horde territory, but Ratchet is neutral by boat from Booty Bay."),
    dict(name="Westfall", skill=55, hub="Sentinel Hill", access="Alliance town", tier=4,
         catches=["oily-blackmouth", "small-lustrous-pearl", "clam-meat"],
         note="Home-zone clam and pool farming; low value per catch."),
    dict(name="Wetlands", skill=130, hub="Menethil Harbor", access="Alliance town", tier=4,
         catches=["greater-sagefish", "oily-blackmouth", "small-lustrous-pearl"],
         note="Close to Ironforge if you want a short session."),
]


# --------------------------------------------------------------------------
# Fetch + parse
# --------------------------------------------------------------------------
class BlockedError(RuntimeError):
    """The source answered with a bot challenge / rate limit (403/429)."""


class Fetcher:
    """Sequential keep-alive client: one connection, paced request starts."""

    def __init__(self) -> None:
        self.conn: http.client.HTTPSConnection | None = None
        self.next_start = 0.0

    def close(self) -> None:
        if self.conn is not None:
            try:
                self.conn.close()
            except OSError:
                pass
            self.conn = None

    def get(self, url: str) -> str:
        path = url[len(BASE):] if url.startswith(BASE) else url
        last: Exception | None = None
        for attempt in range(3):
            wait = self.next_start - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self.next_start = time.monotonic() + MIN_INTERVAL
            try:
                if self.conn is None:
                    self.conn = http.client.HTTPSConnection(HOST, timeout=TIMEOUT)
                self.conn.request("GET", path, headers=REQUEST_HEADERS)
                resp = self.conn.getresponse()
                body = resp.read()
                if resp.will_close:
                    self.close()
                if resp.status != 200:
                    if resp.status in (403, 429):
                        raise BlockedError(
                            f"HTTP {resp.status} bot challenge from ForeverEcon "
                            f"(Retry-After={resp.getheader('Retry-After')}, "
                            f"X-Vercel-Mitigated={resp.getheader('X-Vercel-Mitigated')})"
                        )
                    raise RuntimeError(f"HTTP {resp.status} for {path}")
                enc = (resp.getheader("Content-Encoding") or "").lower()
                if "gzip" in enc:
                    body = gzip.decompress(body)
                elif "deflate" in enc:
                    body = zlib.decompress(body)
                return body.decode("utf-8", "replace")
            except BlockedError:
                self.close()
                raise
            except Exception as exc:                      # noqa: BLE001
                last = exc
                self.close()
                if attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
        assert last is not None
        raise last


_fetcher = Fetcher()


def fetch(url: str) -> str:
    return _fetcher.get(url)


def to_lines(page: str) -> list[str]:
    page = re.sub(r"<script[\s\S]*?</script>", " ", page, flags=re.I)
    page = re.sub(r"<style[\s\S]*?</style>", " ", page, flags=re.I)
    page = re.sub(r"<[^>]+>", "\n", page)
    page = html_mod.unescape(page).replace("\u2212", "-").replace("\xa0", " ")
    return [ln.strip() for ln in page.split("\n") if ln.strip()]


CURRENCY = re.compile(
    r"^(?:(\d+(?:\.\d+)?)\s*g)?\s*(?:(\d+(?:\.\d+)?)\s*s)?\s*(?:(\d+(?:\.\d+)?)\s*c)?$",
    re.I,
)


def parse_money(text: str):
    """'1g44s73c' / '1.4g' / '9.0s' / '76c' -> float copper. None if not money."""
    t = text.strip().lower().replace(",", "")
    if not t or t in {"-", "--", "n/a", "none"}:
        return None
    m = CURRENCY.match(t)
    if not m or not any(m.groups()):
        return None
    g, s, c = (float(x) if x else 0.0 for x in m.groups())
    return int(round(g * 10000 + s * 100 + c))


def parse_count(text: str):
    """'4,717' / '11.0K' / '1.2M' -> int. None if not a count."""
    m = re.match(r"^(\d+(?:\.\d+)?)\s*([KkMm]?)$", text.strip().replace(",", ""))
    if not m:
        return None
    mult = {"k": 1000, "m": 1_000_000}.get(m.group(2).lower(), 1)
    return int(round(float(m.group(1)) * mult))


def parse_name(page: str):
    """Item name from the page's <h1> (e.g. 'Darkclaw Lobster')."""
    m = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", page)
    if not m:
        return None
    name = html_mod.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))
    return re.sub(r"\s+", " ", name).strip() or None


def find_value(lines: list[str], label: str, kind: str = "text"):
    """Return the value rendered just after `label`.

    Labels can appear more than once — a summary card and a details table — and
    the first one may be followed by unrelated text ("Lowest buyout · updated
    Dec 10, 2026"). Keep scanning later occurrences instead of giving up.
    """
    for i, ln in enumerate(lines):
        if not ln.lower().startswith(label.lower()):
            continue
        for j in range(i + 1, min(i + 6, len(lines))):
            cand = lines[j]
            if kind == "money":
                # Value may be one element ("1.4g") or split ("1" "g" "44" "s").
                # Try windows of increasing length and keep the most complete parse.
                best = None
                for width in range(1, 7):
                    chunk = "".join(lines[j:j + width])
                    got = parse_money(chunk)
                    if got is not None and (best is None or len(chunk) > best[0]):
                        best = (len(chunk), got)
                if best is not None:
                    return best[1]
            elif kind == "int":
                got = parse_count(cand)
                if got is not None:
                    return got
            elif kind == "pct":
                m = re.match(r"^([+-]?\d+(?:\.\d+)?)\s*%$", cand)
                if m:
                    return float(m.group(1))
            else:
                if cand and not cand.startswith(("Median", "Depth", "Listed", "Every", "Prices")):
                    return cand
        # no value next to this occurrence — try the next one
    return None


def market_ok(lines: list[str]) -> bool:
    """True when the page says 'Prices for' followed by our market's label."""
    for i, ln in enumerate(lines):
        if ln == "Prices for" and i + 1 < len(lines) and lines[i + 1] == MARKET:
            return True
    return False


def scrape(slug: str) -> dict:
    page = fetch(f"{BASE}/item/{slug}")
    lines = to_lines(page)
    # The market is chosen with a cookie. If the page ignores it we would be
    # storing another market's prices under our label — fail loudly instead.
    if not market_ok(lines):
        raise ValueError(f"market mismatch: page did not render {MARKET!r}")
    return {
        "name": parse_name(page),
        "price": find_value(lines, "Current price", "money"),
        "buyout": find_value(lines, "Lowest buyout", "money"),
        "listed": find_value(lines, "Listed", "int"),
        "sold": find_value(lines, "Est. sold / day", "int"),
        "trend": find_value(lines, "vs 7D avg", "pct"),
        # Client item table: what a vendor pays for one. Static, and no auction cut.
        "vendor": find_value(lines, "Vendor sells for", "money"),
    }


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------
def load_cache() -> dict:
    if CACHE.exists():
        try:
            return json.loads(CACHE.read_text())
        except json.JSONDecodeError:
            pass
    return {"items": {}, "runs": []}


def alchemy_recipe_rows() -> list[dict]:
    """Recipe catalog as shipped in data.js (URLs + makes + mats)."""
    return [{
        "key": r["key"],
        "name": r["name"],
        "cat": r["cat"],
        "classic": bool(r["classic"]),
        "skill": r["skill"],
        "cooldown": r["cooldown"],
        "output": r["output"],
        "makes": int(r.get("makes", 1)),
        "mats": [[k, q] for k, q in r["mats"]],
        "recipeUrl": f"{BASE}/recipe/{r['recipe']}",
    } for r in ALCHEMY_RECIPES]


def cooking_recipe_rows() -> list[dict]:
    """Cooking catalog as shipped in data.js (URLs + makes + mats + effects)."""
    return [{
        "key": r["key"],
        "name": r["name"],
        "cat": r["cat"],
        "classic": bool(r["classic"]),
        "skill": r["skill"],
        "cooldown": r["cooldown"],
        "output": r["output"],
        "makes": int(r.get("makes", 1)),
        "mats": [[k, q] for k, q in r["mats"]],
        "recipeUrl": f"{BASE}/recipe/{r['recipe']}",
        "effect": r.get("effect", ""),
        "effectFull": r.get("effect_full", ""),
    } for r in COOKING_RECIPES]


def engineering_recipe_rows() -> list[dict]:
    """Engineering catalog as shipped in data.js (URLs + makes + mats + effects)."""
    return [{
        "key": r["key"],
        "name": r["name"],
        "cat": r["cat"],
        "classic": bool(r["classic"]),
        "skill": r["skill"],
        "cooldown": r["cooldown"],
        "output": r["output"],
        "makes": int(r.get("makes", 1)),
        "mats": [[k, q] for k, q in r["mats"]],
        "recipeUrl": f"{BASE}/recipe/{r['recipe']}",
        "effect": r.get("effect", ""),
        "effectFull": r.get("effect_full", ""),
    } for r in ENGINEERING_RECIPES]


def leatherworking_recipe_rows() -> list[dict]:
    """Leatherworking catalog as shipped in data.js (URLs + mats + effects)."""
    return [{
        "key": r["key"],
        "name": r["name"],
        "cat": r["cat"],
        "classic": bool(r["classic"]),
        "skill": r["skill"],
        "cooldown": r["cooldown"],
        "output": r["output"],
        "makes": int(r.get("makes", 1)),
        "mats": [[k, q] for k, q in r["mats"]],
        "recipeUrl": f"{BASE}/recipe/{r['recipe']}",
        "effect": r.get("effect", ""),
        "effectFull": r.get("effect_full", ""),
    } for r in LEATHERWORKING_RECIPES]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--min-age", type=int, default=0, metavar="MINUTES",
                    help="skip the scrape if the cached snapshot is younger than this")
    args = ap.parse_args()

    cache = load_cache()

    # When a local/backup timer has just refreshed, a scheduled run should not
    # hit the source again for the same data.
    if args.min_age > 0:
        gen = cache.get("generated")
        if gen:
            try:
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(gen)).total_seconds() / 60
            except ValueError:
                age = None
            if age is not None and age < args.min_age:
                print(f"snapshot is {age:.0f} min old (min {args.min_age}) — nothing to do")
                return 0

    prev = cache.get("items", {})
    prev_alch = (cache.get("alchemy") or {}).get("items", {})
    prev_cook = (cache.get("cooking") or {}).get("items", {})
    prev_eng = (cache.get("engineering") or {}).get("items", {})
    prev_lw = (cache.get("leatherworking") or {}).get("items", {})
    items: dict[str, dict] = {}
    alch_items: dict[str, dict] = {}
    cook_items: dict[str, dict] = {}
    eng_items: dict[str, dict] = {}
    lw_items: dict[str, dict] = {}
    failures = 0

    specs = [
        {"name": "fishing", "items": CATALOG, "out": items, "prev": prev, "fish": True},
        {"name": "alchemy", "items": ALCHEMY_ITEMS, "out": alch_items, "prev": prev_alch, "fish": False},
        {"name": "cooking", "items": COOKING_ITEMS, "out": cook_items, "prev": prev_cook, "fish": False},
        {"name": "engineering", "items": ENGINEERING_ITEMS, "out": eng_items, "prev": prev_eng, "fish": False},
        {"name": "leatherworking", "items": LEATHERWORKING_ITEMS, "out": lw_items, "prev": prev_lw, "fish": False},
    ]

    # Every item page is read once, even when several tabs use the same slug.
    unique: dict[str, str] = {}
    for spec in specs:
        for item in spec["items"]:
            slug = item["slug"]
            if slug not in unique:
                unique[slug] = item.get("name") or slug
    total = len(unique)
    fetched: dict[str, dict | None] = {}
    consecutive = 0

    for idx, (slug, name) in enumerate(unique.items(), 1):
        try:
            got = scrape(slug)
            fetched[slug] = got
            consecutive = 0
            price_ok = isinstance(got.get("price"), (int, float))
            flag = "" if price_ok else "  (no price listed)"
            print(f"[{idx:4}/{total}] {name:<32} "
                  f"price={got.get('price')} buyout={got.get('buyout')} sold={got.get('sold')} "
                  f"vendor={got.get('vendor')}{flag}")
        except Exception as exc:                       # noqa: BLE001
            failures += 1
            consecutive += 1
            fetched[slug] = None
            print(f"[{idx:4}/{total}] {name:<32} FAILED: {exc}", file=sys.stderr)
            if isinstance(exc, BlockedError) or consecutive >= 5:
                print(f"error: aborting refresh after {consecutive} consecutive failures "
                      f"(last: {exc}) — keeping the last good snapshot.",
                      file=sys.stderr)
                return 2

    for spec in specs:
        prev_map = spec["prev"]
        out_map = spec["out"]
        for item in spec["items"]:
            slug = item["slug"]
            if spec["fish"]:
                key = item["key"]
                row = {k: v for k, v in item.items() if k not in {"slug"}}
                row["slug"] = slug
                row["url"] = f"{BASE}/item/{slug}"
            else:
                key = slug
                row = {"slug": slug, "name": item["name"], "url": f"{BASE}/item/{slug}"}
            got = fetched[slug]
            if got is not None:
                price_ok = isinstance(got.get("price"), (int, float))
                row.update(got)
                if not row.get("name"):
                    row["name"] = item.get("name") or key
                if not price_ok and isinstance(prev_map.get(key, {}).get("price"), (int, float)):
                    row["price"] = prev_map[key]["price"]
                    row["price_carried"] = True
                row["fetched"] = True
                if not isinstance(row.get("vendor"), (int, float)) and \
                        isinstance(prev_map.get(key, {}).get("vendor"), (int, float)):
                    row["vendor"] = prev_map[key]["vendor"]
            else:
                row["fetched"] = False
                if key in prev_map:
                    row.update({k: prev_map[key].get(k) for k in
                                ("price", "buyout", "listed", "sold", "trend", "vendor")})
                    row["price_carried"] = True
            out_map[key] = row

    # If the source changes its markup, every buyout can vanish while individual
    # fetches still "succeed". That is how the board went blank once: fail loudly
    # and keep the last good snapshot instead of committing a price-less board.
    priced_buyouts = sum(1 for v in items.values() if isinstance(v.get("buyout"), (int, float)))
    alch_buyouts = sum(1 for v in alch_items.values() if isinstance(v.get("buyout"), (int, float)))
    cook_buyouts = sum(1 for v in cook_items.values() if isinstance(v.get("buyout"), (int, float)))
    eng_buyouts = sum(1 for v in eng_items.values() if isinstance(v.get("buyout"), (int, float)))
    lw_buyouts = sum(1 for v in lw_items.values() if isinstance(v.get("buyout"), (int, float)))
    if not args.dry_run:
        if (priced_buyouts < len(CATALOG) * 0.5
                or alch_buyouts < len(ALCHEMY_ITEMS) * 0.5
                or cook_buyouts < len(COOKING_ITEMS) * 0.5
                or eng_buyouts < len(ENGINEERING_ITEMS) * 0.5
                or lw_buyouts < len(LEATHERWORKING_ITEMS) * 0.5):
            print(f"error: only {priced_buyouts}/{len(CATALOG)} fishing, "
                  f"{alch_buyouts}/{len(ALCHEMY_ITEMS)} alchemy, "
                  f"{cook_buyouts}/{len(COOKING_ITEMS)} cooking, "
                  f"{eng_buyouts}/{len(ENGINEERING_ITEMS)} engineering and "
                  f"{lw_buyouts}/{len(LEATHERWORKING_ITEMS)} leatherworking items have a lowest buyout. "
                  f"The source layout probably changed — refusing to overwrite good data.",
                  file=sys.stderr)
            return 2
        if failures > total * 0.5:
            print(f"error: {failures}/{total} item pages failed to fetch — "
                  f"refusing to overwrite good data with a mostly-stale snapshot.",
                  file=sys.stderr)
            return 2

    now = datetime.now(timezone.utc)
    alchemy_recipes = alchemy_recipe_rows()
    engineering_recipes = engineering_recipe_rows()
    leatherworking_recipes = leatherworking_recipe_rows()
    payload = {
        "generated": now.isoformat(timespec="seconds"),
        "generated_display": now.strftime("%b %d, %Y %H:%M UTC"),
        "market": MARKET,
        "market_id": MARKET_ID,
        "source": BASE,
        "source_note": (
            "Prices from AHledger player scans via ForeverEcon, "
            "US PvP Alliance market. Unofficial."
        ),
        "failures": failures,
        "items": items,
        "recipes": RECIPES,
        "zones": ZONES,
        "alchemy": {
            "items": alch_items,
            "recipes": alchemy_recipes,
            "categories": ALCHEMY_CATS,
            "cooldown_source": COOLDOWN_SOURCE,
            "failures": sum(1 for v in alch_items.values() if not v.get("fetched")),
        },
        "cooking": {
            "items": cook_items,
            "recipes": cooking_recipe_rows(),
            "categories": COOKING_CATS,
            "cooldown_source": "Client item text via ForeverEcon (camping features share a 1-hour cooldown)",
            "failures": sum(1 for v in cook_items.values() if not v.get("fetched")),
        },
        "engineering": {
            "items": eng_items,
            "recipes": engineering_recipes,
            "categories": ENGINEERING_CATS,
            "cooldown_source": "Client item text via ForeverEcon (camping features share a 1-hour cooldown)",
            "failures": sum(1 for v in eng_items.values() if not v.get("fetched")),
        },
        "leatherworking": {
            "items": lw_items,
            "recipes": leatherworking_recipes,
            "categories": LEATHERWORKING_CATS,
            "cooldown_source": "Client item text via ForeverEcon (camping features share a 1-hour cooldown)",
            "failures": sum(1 for v in lw_items.values() if not v.get("fetched")),
        },
    }

    if args.dry_run:
        print(json.dumps({"items": payload["items"],
                          "alchemy": payload["alchemy"]["items"],
                          "cooking": payload["cooking"]["items"],
                          "engineering": payload["engineering"]["items"],
                          "leatherworking": payload["leatherworking"]["items"]}, indent=2)[:3000])
        return 0

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(payload, indent=2) + "\n")

    OUT_JS.parent.mkdir(parents=True, exist_ok=True)
    OUT_JS.write_text(
        "/* Generated by scripts/refresh.py -- do not edit by hand. */\n"
        "window.FOREVER_DATA = "
        + json.dumps(payload, separators=(",", ":"))
        + ";\n"
    )

    snap = {k: v.get("buyout") for k, v in items.items() if isinstance(v.get("buyout"), (int, float))}
    alch_snap = {k: v.get("buyout") for k, v in alch_items.items()
                 if isinstance(v.get("buyout"), (int, float))}
    cook_snap = {k: v.get("buyout") for k, v in cook_items.items()
                 if isinstance(v.get("buyout"), (int, float))}
    eng_snap = {k: v.get("buyout") for k, v in eng_items.items()
                if isinstance(v.get("buyout"), (int, float))}
    lw_snap = {k: v.get("buyout") for k, v in lw_items.items()
               if isinstance(v.get("buyout"), (int, float))}
    with HISTORY.open("a") as fh:
        fh.write(json.dumps({"ts": payload["generated"], "buyout": snap,
                             "alchemy": alch_snap, "cooking": cook_snap,
                             "engineering": eng_snap, "leatherworking": lw_snap}) + "\n")

    priced = sum(1 for v in items.values() if isinstance(v.get("price"), (int, float)))
    alch_priced = sum(1 for v in alch_items.values() if isinstance(v.get("price"), (int, float)))
    cook_priced = sum(1 for v in cook_items.values() if isinstance(v.get("price"), (int, float)))
    eng_priced = sum(1 for v in eng_items.values() if isinstance(v.get("price"), (int, float)))
    lw_priced = sum(1 for v in lw_items.values() if isinstance(v.get("price"), (int, float)))
    print(f"\nWrote {OUT_JS.relative_to(ROOT)}  "
          f"({priced}/{len(items)} fishing + {alch_priced}/{len(alch_items)} alchemy + "
          f"{cook_priced}/{len(cook_items)} cooking + "
          f"{eng_priced}/{len(eng_items)} engineering + "
          f"{lw_priced}/{len(lw_items)} leatherworking items priced; "
          f"{total} unique item pages fetched; {failures} fetch failures)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
