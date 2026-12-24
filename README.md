# Guild Profit Board

A five-tab profit board — **Fishing**, **Alchemy**, **Cooking**, **Engineering** and
**Leatherworking** — for **World of Warcraft Forever**, on the **US PvP Alliance** market,
built from the public numbers on [ForeverEcon](https://foreverecon.com/) (prices originally
from AHledger player scans). It was born as the guild's fishing board and grew four more
trades: the Monarch's ledger now covers the fishing rod, the alchemy lab, the kitchen, the
workshop and the tannery.

Pearls are priced **per pearl**, not per cast — a pearl is a roll of the dice inside a clam, so it
sits high on the board without being a reliable per-catch number.

It answers eight questions for a guildmate:

1. **What do I fish?** — ranked by gold per catch, then by how much the market actually absorbs.
2. **Where do I stand?** — the zone list carries the Alliance hub, the skill gate and the catches.
3. **Do I cook it or sell it raw?** — including the cases where cooking *loses* money.
4. **What do I brew?** — 54 flasks, potions, elixirs, transmutes and trade goods ranked by net
   profit per craft and profit margin, with the colour of every reagent laid bare.
5. **What do I cook?** — 127 Forever recipes ranked by net profit per craft and profit margin,
   with what each dish does, material costs, DATAMINED marks and the shared camp cooldown.
6. **What do I engineer?** — 246 tracked recipes, from copper ammo stacks to high-ticket sniper
   rifles, ranked by net profit per craft and profit margin, with what each device does and the
   1-hour camp cooldown on the workbench and bots.
7. **What do I stitch?** — 484 tracked Leatherworking recipes, filterable by armor slot or by
   kits, camp gear, leathers and trade goods; ranked by net profit per craft and profit margin,
   with the 1-hour camp cooldown on the tent, tanning rack and sewing machine.
8. **Craft or sell the mats?** — the Alchemy, Cooking, Engineering and Leatherworking verdicts
   and trap notes check whether crafting actually beats selling the materials, and warn when a
   recipe is rationed by a per-character cooldown.

No frameworks, no build step, no accounts, no paid services.

---

## Send it to a guildmate (the thing most people actually want)

```bash
python3 scripts/build_single.py
```

That produces **`dist/guild-profit-board.html`** — one ~820 KB file with the CSS, JS and the
current price snapshot baked in (all five tabs).

- It opens by **double-clicking**, in Chrome, Firefox, Edge, Safari, on phone or desktop.
- No server, no internet, no `assets/` folder, no `localhost` link needed.
- Attach it in Discord/DM, or send `dist/guild-profit-board-site.zip` if a mail filter
  objects to `.html` attachments.

A `localhost:8000` link will never work for anyone but you — that address means "this
machine". For a clickable link you both can use, host it (Option A or B below); the single
file is also published at `/guild-profit-board.html` on the hosted site.

---

## Run it right now

```bash
cd guild-profit-board
python3 -m http.server 8000
# open http://localhost:8000  (Alchemy at #alchemy, Cooking at #cooking, Engineering at #engineering, Leatherworking at #leatherworking)
```

Or just double-click `index.html` — it works from `file://` too, because the data is a
plain script (`assets/data.js`), not a `fetch()` call.

Refresh the numbers by hand at any time:

```bash
python3 scripts/refresh.py
```

---

## Host it for free (pick one)

### Option A — GitHub Pages (recommended: auto-refresh + free hosting)

1. Create a **public** repo and push this folder:
   ```bash
   cd guild-profit-board
   git init && git add . && git commit -m "guild profit board"
   git branch -M main
   git remote add origin git@github.com:YOU/guild-profit-board.git
   git push -u origin main
   ```
2. Repo **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Repo **Settings → Actions → General → Workflow permissions: Read and write**.
4. Open the **Actions** tab → *Refresh prices* → **Run workflow** once.
5. Your board is at `https://YOU.github.io/guild-profit-board/`.

From then on, `.github/workflows/refresh.yml` refreshes every 30 minutes and redeploys.
Cost: **$0** — scheduled Actions and Pages hosting are free for public repos.

### Option B — Cloudflare Pages / Netlify Drop (no git)

Drag the folder onto [pages.cloudflare.com](https://pages.cloudflare.com) or
[app.netlify.com/drop](https://app.netlify.com/drop). Free. There is no cron, so refresh
by running `python3 scripts/refresh.py` and re-uploading (or connect the repo and let the
host's own scheduled build run it).

### Option C — one file in the guild Discord

`python3 scripts/refresh.py`, then paste the output of:

```bash
python3 - <<'PY'
import json;d=json.load(open("data/latest.json"))
print(d["generated_display"], d["market"])
PY
```

…or just use the **Copy shopping list** button on the board itself (each tab copies its own
visible list).

---

## Customising

| File | What to change |
|---|---|
| `assets/config.js` | Guild name, title, tagline, market label, default auction cut, raid countdown |
| `scripts/refresh.py` → `CATALOG` | Which fishing items are tracked (add a `key`, `slug`, `name`, `kind`) |
| `scripts/refresh.py` → `RECIPES` | Fishing recipe inputs, and which ones are fish you catch yourself |
| `scripts/refresh.py` → `ZONES` | Fishing zone cards, Alliance hubs, catches |
| `scripts/alchemy_catalog.py` | Alchemy recipes, reagent quantities, yields (`makes`), categories, cooldowns |
| `scripts/cooking_catalog.py` | Cooking recipes, ingredient quantities, yields (`makes`), categories, effects |
| `scripts/engineering_catalog.py` | Engineering recipes, material quantities, yields (`makes`), categories, effects, camp cooldowns |
| `scripts/leatherworking_catalog.py` | Leatherworking recipes, material quantities, yields (`makes`), slot/type categories, effects, camp cooldowns |
| `assets/style.css` | Colours |

`scripts/refresh.py` scrapes every item in `CATALOG`, `ALCHEMY_ITEMS`, `COOKING_ITEMS`,
`ENGINEERING_ITEMS` and `LEATHERWORKING_ITEMS`; shared slugs are fetched once and reused. The
tabs, filters and copy buttons in `assets/app.js` read whatever those catalogs produce. Click
any column header to sort by that column; click it again to flip the direction. Blank or
unpriced cells always stay at the bottom. `assets/data.js` and `data/latest.json` are generated
— don't hand-edit them.

---

## Link previews (Discord / Slack)

`assets/og.png` is the 1200×630 card Discord shows when someone pastes the link. It is generated from `design/og-card.html` (kept out of the published site) and referenced by absolute URL in `index.html`.

To change the card: edit `design/og-card.html`, open it in a browser, and capture the `#card` element at 1200×630 (the `.cap` overlay link exists so the element can be picked in a browser's element screenshot / accessibility tree). Save it over `assets/og.png`, then bump `?v=7` to `?v=8` in both `og:image` and `twitter:image`. Crawlers cache images by URL, so the bump is what makes them refetch.

Discord also caches the whole embed per page URL. If the plain link is already sitting in a channel, paste it again with a query on the end (`…/guild-profit-board/?v=7`) to force a fresh preview.

---

## How "live" this actually is (honest version)

| | |
|---|---|
| **Market** | **PvP Alliance US** (`fe_market=us-pvp-alliance`). ForeverEcon picks the market with a cookie; the scraper sends it on every item page and refuses to save a snapshot if the page does not render `Prices for PvP Alliance US`. |
| **Refresh cadence** | Every 30 minutes, on two independent paths that check their own work — no button to press (see "It looks after itself") |
| **True real-time?** | No. ForeverEcon sends no `Access-Control-Allow-Origin`, so a browser cannot call it directly from your page. Every "live" dashboard built on it has to refresh server-side like this. |
| **If they add CORS or an API later** | Swap `assets/data.js` for a `fetch()` in `app.js` and you get on-page freshness |
| **GitHub gotcha** | Scheduled workflows pause after ~60 days with no commits. The timer commits a fresh snapshot every 30 minutes, which keeps it awake |
| **Politeness** | ~1,239 unique item pages per run (all items referenced by the five tabs; shared materials fetched once), one persistent HTTPS connection, at least 0.55 s between request starts, descriptive User-Agent, gzip, retries, at most once per 30-minute window. `robots.txt` allows `/` and disallows `/api/` — this only reads public `/item/*` pages |
| **Failure behaviour** | A failed page keeps its last known price and is flagged; it never blanks the board. If several pages fail in a row, the source challenges us (403/429), half the pages fail, or buyouts stop parsing, the run exits non-zero and keeps the last good snapshot |
| **History** | Each run appends to `data/history.jsonl` (fishing + alchemy + cooking + engineering + leatherworking buyouts), so you own a price time-series the source doesn't publish |

### It looks after itself

Nobody has to press a button. Two independent refresh paths run every 30 minutes, and each one
checks its own work:

| Layer | What it does | If it fails |
|---|---|---|
| **GitHub Actions** (`:07` and `:37` UTC, every hour) | Scrapes only if the snapshot is over ~14 min old, otherwise just re-deploys. Deploy has an automatic retry. | The other scheduled attempt and the local timer cover a dropped run; the retry covers a failed Pages deploy |
| **This machine** (`:22` and `:52` local, every hour) | `scripts/local_refresh.sh`: scrape (unless a snapshot was made in the last ~14 min) → build → commit → push → watch the Actions run → confirm the live page serves the new snapshot | Retries the scrape twice, then re-triggers the deploy with one empty commit (rate-limited to once per 45 min) |

The two are deliberately offset so the source is only scraped once per half-hour window, by
whichever side gets there first (each side skips the scrape if the snapshot is under ~14 min old).
The guard is lower than 22 minutes because the full ~1,239-page scan takes about 11–12
minutes; 14 minutes keeps the next scheduled slot eligible so snapshots still land every 30
minutes while the other path's mid-window check still skips. The machine's timer pushes over the existing SSH key
and reads the public Actions API, so **no GitHub token is involved or stored anywhere**. It also
refuses to run if the working tree is dirty or has unpushed commits — it will never overwrite
your edits.

It survives reboots, Game Mode ↔ Desktop switches, and logging out (`Persistent=true`, and
systemd's default `KillUserProcesses=no` keeps the user manager alive). It runs a missed cycle
after the machine wakes up.

Every run appends to `~/.local/state/hench4life/refresh.log`, so "is it working?" is one command:

    tail -20 ~/.local/state/hench4life/refresh.log

A healthy cycle ends with `live site is serving the new snapshot`. If the board ever does go
stale (over 2 hours without a refresh), the page shows its own yellow banner, and the log names the step that gave up.

To stop or inspect the local half (in a normal terminal):

    systemctl --user list-timers fishing-board-refresh.timer
    systemctl --user status fishing-board-refresh.service
    systemctl --user disable --now fishing-board-refresh.timer

Turning it off does not break the board — GitHub's schedule keeps refreshing on its own.

## What the numbers mean (and don't)

**Fishing**

- **Fate** picks the best exit for each catch — raw to AH, raw to a vendor, cooked to AH, cooked
  to vendor — and the chip says where the money comes from. (The column keeps its old name; the
  Monarch is fond of it.)
- **Net / unit** = that best exit − auction cut − spices/water you must buy. Your fishing time
  is not charged, because nobody can price it without drop rates.
- **Vendor** = what an NPC vendor pays for one. No cut and no waiting, so it is the floor under
  every price here — and for junk fish it can beat the auction house after the cut.
- **Zone loot and skill gates are original-game data**, carried over and not re-verified in
  Forever. Treat them as strong defaults, not gospel.

**Alchemy**

- **Mats cost** = each reagent's lowest buyout × the quantity one craft uses. Every reagent is
  assumed bought on the AH; there is no "I farmed it myself" mode because that would hide the
  opportunity cost.
- **Net profit / craft** = best crafted exit (output lowest buyout × yield × (1 − cut), or output
  vendor × yield) − mats cost. When a craft makes several units (Ghost Dye, Frost Oil, Shadow Oil
  ×2; Transmute: Elemental Fire ×3) the whole batch is counted.
- **Profit margin** = net profit / craft as a share of mats cost.
- **Craft vs mats** — behind the scenes the board compares crafting against simply selling the mat
  bundle (AH after cut, or vendor). If selling the mats pays more, net profit is negative and the
  verdict reads `SELL MATS`.
- **DATAMINED** — recipes tagged `DATAMINED` are Forever additions found in client data by
  ForeverEcon (not an official patch note). Untagged recipes are original-game recipes that
  ForeverEcon lists for Forever; their skill numbers are original-game data, not re-verified in
  Forever.
- **Cooldowns are per character** — read from ForeverEcon's `/cooldowns` page (client build
  1.60.1.70938): 2 days on Arcanite and Legionite, 23 hours on the eight elemental transmutes,
  1 hour on Iron → Gold and Mithril → Truesilver, 10 minutes on Elemental Fire. Profit is shown
  **per craft**, never converted into a gold-per-day wage.
- **Unpriced / retired recipes are left out.** `Major Healing Potion` is no longer craftable in
  Forever (it moved to First Aid), so it is not in the catalog.

**Cooking**

- **Mats cost** = each ingredient's lowest buyout × the quantity one craft uses. As with Alchemy,
  every ingredient is assumed bought on the AH — the board still charges what farmed mats would
  fetch, so "free" fish are not free.
- **Net profit / craft** = best crafted exit (output lowest buyout × yield × (1 − cut), or output
  vendor × yield) − mats cost. Multi-unit yields count the whole batch (for example Blood Sausage
  ×2, Goldthorn Tea ×4, Dirge's Kickin' Chimaerok Chops ×5).
- **Profit margin** = net profit / craft as a share of mats cost.
- **Craft vs mats** — if selling the ingredient bundle pays more than cooking, net profit is
  negative and the verdict reads `SELL MATS`. Cook only when the dish beats its ingredients (or
  when you value the effect more than the spread).
- **Effect** is the item's “What it does” text from ForeverEcon, shortened for the table; hover for
  the full text. ForeverEcon lists no effect for the three original-game dishes and a few Forever
  items, so those show a dash rather than a guess.
- **DATAMINED** — 124 of the 127 recipes are Forever additions found in client data by ForeverEcon
  (not an official patch note). The three untagged recipes — Grilled Squid, Nightfin Soup and
  Monster Omelet — are original-game recipes that ForeverEcon lists for Forever; their skill
  numbers are original-game data.
- **Cooldowns are per character, profit is per craft.** Cooking has no per-craft cooldown. Feasts
  and the Iron Oven are camping features that share a **1-hour cooldown per character** (client
  data, via ForeverEcon). Nothing here is converted into a gold-per-day wage.
- **Unpriced stays visible.** Recipes whose output or an ingredient has no lowest buyout on
  ForeverEcon are marked `UNPRICED` instead of being guessed or hidden.

**Engineering**

- **Mats cost** = each material's lowest buyout × the quantity one craft uses. Every material is
  assumed bought on the AH — including crafted parts such as Thorium Widgets or blasting powder,
  even when you could make them yourself. There is no "I farmed it myself" mode because that
  would hide the opportunity cost.
- **Net profit / craft** = best crafted exit (output lowest buyout × yield × (1 − cut), or output
  vendor × yield) − mats cost. Multi-unit yields count the whole batch (for example Thorium
  Grenade ×3, Rough Dynamite ×2, Crafted Light Shot ×200, Thorium Shells ×200).
- **Profit margin** = net profit / craft as a share of mats cost.
- **Craft vs mats** — if selling the materials themselves pays more than crafting, net profit is
  negative and the verdict reads `SELL MATS`; otherwise it is `AVOID`.
- **Verdict thresholds** — `CORE` is 1g+ profit per craft and 25+ sold/day; `STRONG` is 25s+ and
  25+ sold/day; `VOLUME` is a 500g+/day market with a positive craft; `ILLIQUID` is under 25
  sold/day; missing prices stay visible as `UNPRICED`. Engineering spans cheap ammo and powders
  through high-ticket guns, so `25+ sold/day` is the durable-demand bar here rather than cooking's
  100+/day. The KPI row and trap notes use the same thresholds.
- **Effect** is the item's “What it does” text from ForeverEcon, clamped to two lines in the
  table; hover for the full text. ForeverEcon lists no effect for 88 of the 246 items (many parts
  and passive gear pieces), so those show a dash rather than a guess.
- **DATAMINED** — 242 of the 246 recipes are Forever additions found in client data by
  ForeverEcon (not an official patch note). The four untagged recipes — Thorium Grenade, Dense
  Blasting Powder, Thorium Widget and Solid Blasting Powder — are original-game recipes that
  ForeverEcon lists for Forever; their skill numbers are original-game data.
- **Cooldowns are per character, profit is per craft.** Engineering has no per-craft cooldown.
  The Anarchist's Workbench, Reagent Bot and Repair Bot are camping features that share a
  **1-hour cooldown per character** (client item text via ForeverEcon). Nothing here is converted
  into a gold-per-day wage.
- **Unpriced stays visible.** Recipes whose output or a material has no lowest buyout on
  ForeverEcon are marked `UNPRICED` instead of being guessed or hidden — this is common for new
  Forever rockets and a few gated gadgets, whose outputs have no scans yet.

**Leatherworking**

- **Mats cost** = each material's lowest buyout × the quantity one craft uses. Every material is
  assumed bought on the AH — leathers, hides, thread, dyes, scales and even crafted pieces such
  as Cured Rugged Hide or Heavy Leather are charged at what they would fetch, not treated as
  free. There is no "I farmed it myself" mode because that would hide the opportunity cost.
- **Net profit / craft** = best crafted exit (output lowest buyout × yield × (1 − cut), or output
  vendor × yield) − mats cost. **Profit margin** = net profit / craft as a share of mats cost.
- **Craft vs mats** — if selling the materials themselves pays more than crafting, net profit is
  negative and the verdict reads `SELL MATS`; otherwise it is `AVOID`.
- **Verdict thresholds** — `CORE` is 1g+ profit per craft and 25+ sold/day; `STRONG` is 25s+ and
  25+ sold/day; `VOLUME` is a 500g+/day market with a positive craft; `ILLIQUID` is under 25
  sold/day (the default filter hides those); missing prices stay visible as `UNPRICED`. The KPI
  row and trap notes use the same thresholds. Many high-ticket Forever armor pieces are thin
  (under 25 sold/day), so unhide illiquid to see them.
- **Categories** — armor and gear are split by the item slot ForeverEcon labels (Head, Shoulder,
  Back, Chest, Wrist, Hands, Waist, Legs, Feet); the rest are Armor kits & camp and Leathers &
  trade goods. The slot/type lives on the item page; there is no separate Leatherworking-only
  subcategory published by the source.
- **Effect** is the item's “What it does” text from ForeverEcon, clamped to two lines in the
  table; hover for the full text. Only 27 of the 484 recipes list one (mostly armor kits, quivers,
  a few special gear pieces, and the three camp objects); the rest show a dash rather than a guess.
- **DATAMINED** — 481 of the 484 recipes are Forever additions found in client data by
  ForeverEcon (not an official patch note). The three untagged recipes — Rugged Armor Kit, Cured
  Rugged Hide and Thick Armor Kit — are original-game recipes that ForeverEcon lists for Forever;
  their skill numbers (250/250/200) are original-game data.
- **Cooldowns are per character, profit is per craft.** Leatherworking has no per-craft cooldown.
  The Camp Tent, Tanning Rack and Sewing Machine are camping features that share a **1-hour
  cooldown per character** (client item text via ForeverEcon). Nothing here is converted into a
  gold-per-day wage.
- **Unpriced stays visible.** Many Forever leatherworking pieces (especially armor and scales)
  have no output listing yet, and a few recipes need a material with no buyout; those stay visible
  as `UNPRICED` rather than being guessed or hidden.

**All tabs**

- **Market / day** = buyout × sold/day × (1 − cut). It is pooled across **every realm** in the
  market, so it is a regional ceiling shared by all sellers — not your income.
- **Prices and volumes are pooled across every realm in the US PvP Alliance market**, not specific
  to your realm — AHledger's market data carries no realm. Your live auction house can differ from
  the pooled lowest buyout, especially on thin items where a single player scan moves the quote.
  Volumes are ForeverEcon's estimates, not your sales.
- **No gold-per-hour anywhere.** ForeverEcon explicitly refuses to publish expected value per
  cast because drop rates don't exist publicly, and this board follows that rule. Cooldown crafts
  are deliberately not multiplied by daily cooldown counts.
- **Medians are padded.** The board prices to the *lowest buyout*, which is what actually sells.
- **Prices are a snapshot** taken from ForeverEcon's rounded display values, refreshed server-side
  every 30 minutes — not a live auction-house feed. The source's own coverage is partial and can
  lag between player scans.

## Attribution

Prices belong to [ForeverEcon](https://foreverecon.com) and AHledger. This is an unofficial
guild tool, not affiliated with or endorsed by Blizzard Entertainment. If the author of
ForeverEcon asks you to stop reading the pages, stop — and ask them for a feed instead.
