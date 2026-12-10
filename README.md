# Guild Fishing Board

A one-page fishing + cooking profit board for **World of Warcraft Forever**, built from the
public numbers on [ForeverEcon](https://foreverecon.com/fishing) (prices originally from
AHledger player scans).

Pearls are priced **per pearl**, not per cast — a pearl is a roll of the dice inside a clam, so it sits high on the board without being a reliable per-catch number.

It answers three questions for a guildmate:

1. **What do I fish?** — ranked by gold per catch, then by how much the market actually absorbs.
2. **Where do I stand?** — the zone list carries the Alliance hub, the skill gate and the catches.
3. **Do I cook it or sell it raw?** — including the cases where cooking *loses* money.

No frameworks, no build step, no accounts, no paid services.

---

## Send it to a guildmate (the thing most people actually want)

```bash
python3 scripts/build_single.py
```

That produces **`dist/guild-fishing-board.html`** — one 48 KB file with the CSS, JS and the
current price snapshot baked in.

- It opens by **double-clicking**, in Chrome, Firefox, Edge, Safari, on phone or desktop.
- No server, no internet, no `assets/` folder, no `localhost` link needed.
- Attach it in Discord/DM, or send `dist/guild-fishing-board-site.zip` if a mail filter
  objects to `.html` attachments.

A `localhost:8000` link will never work for anyone but you — that address means "this
machine". For a clickable link you both can use, host it (Option A or B below); the single
file is also published at `/guild-fishing-board.html` on the hosted site.

---

## Run it right now

```bash
cd fishing-board
python3 -m http.server 8000
# open http://localhost:8000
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
   cd fishing-board
   git init && git add . && git commit -m "fishing board"
   git branch -M main
   git remote add origin git@github.com:YOU/fishing-board.git
   git push -u origin main
   ```
2. Repo **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Repo **Settings → Actions → General → Workflow permissions: Read and write**.
4. Open the **Actions** tab → *Refresh prices* → **Run workflow** once.
5. Your board is at `https://YOU.github.io/fishing-board/`.

From then on, `.github/workflows/refresh.yml` refreshes every 2 hours and redeploys.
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

…or just use the **Copy shopping list** button on the board itself.

---

## Customising

| File | What to change |
|---|---|
| `assets/config.js` | Guild name, market label, default auction cut, raid countdown |
| `scripts/refresh.py` → `CATALOG` | Which items are tracked (add a `key`, `slug`, `name`, `kind`) |
| `scripts/refresh.py` → `RECIPES` | Recipe inputs, and which ones are fish you catch yourself |
| `scripts/refresh.py` → `ZONES` | Zone cards, Alliance hubs, catches |
| `assets/style.css` | Colours |

`assets/data.js` and `data/latest.json` are generated — don't hand-edit them.

---

## Link previews (Discord / Slack)

`assets/og.png` is the 1200×630 card Discord shows when someone pastes the link. It is generated from `design/og-card.html` (kept out of the published site) and referenced by absolute URL in `index.html`.

To change the card: edit `design/og-card.html`, open it in a browser at least 1200 px wide, take a full-page screenshot at 1200×630, save it over `assets/og.png`, then bump `?v=1` to `?v=2` in both `og:image` and `twitter:image`. Crawlers cache images by URL, so the bump is what makes them refetch.

Discord also caches the whole embed per page URL. If the plain link is already sitting in a channel, paste it again with a query on the end (`…/fishing-board/?v=2`) to force a fresh preview.

---

## How "live" this actually is (honest version)

| | |
|---|---|
| **Refresh cadence** | Every 2 hours, on two independent paths that check their own work — no button to press (see "It looks after itself") |
| **True real-time?** | No. ForeverEcon sends no `Access-Control-Allow-Origin`, so a browser cannot call it directly from your page. Every "live" dashboard built on it has to refresh server-side like this. |
| **If they add CORS or an API later** | Swap `assets/data.js` for a `fetch()` in `app.js` and you get on-page freshness |
| **GitHub gotcha** | Scheduled workflows pause after ~60 days with no commits. The timer commits a fresh snapshot every two hours, which keeps it awake |
| **Politeness** | ~38 requests per run, 0.35 s apart, descriptive User-Agent, retries. `robots.txt` allows `/` and disallows `/api/` — this only reads `/item/*` pages |
| **Failure behaviour** | A failed page keeps its last known price and is flagged; it never blanks the board |
| **History** | Each run appends to `data/history.jsonl`, so you own a price time-series the source doesn't publish |

### It looks after itself

Nobody has to press a button. Two independent refresh paths run every two hours, and each one
checks its own work:

| Layer | What it does | If it fails |
|---|---|---|
| **GitHub Actions** (`:07` and `:37` UTC, even hours) | Scrapes only if the snapshot is over ~2 h old, otherwise just re-deploys. Deploy has an automatic retry. | Second scheduled attempt covers a dropped run; the retry covers a failed Pages deploy |
| **This machine** (`:22` local, even hours) | `scripts/local_refresh.sh`: scrape → build → commit → push → watch the Actions run → confirm the live page serves the new snapshot | Retries the scrape twice, then re-triggers the deploy with one empty commit (rate-limited to once per 45 min) |

The two are deliberately offset so the source is only scraped once per window, by whichever side
gets there first. The machine's timer pushes over the existing SSH key and reads the public
Actions API, so **no GitHub token is involved or stored anywhere**. It also refuses to run if the
working tree is dirty or has unpushed commits — it will never overwrite your edits.

It survives reboots, Game Mode ↔ Desktop switches, and logging out (`Persistent=true`, and
systemd's default `KillUserProcesses=no` keeps the user manager alive). It runs a missed cycle
after the machine wakes up.

Every run appends to `~/.local/state/hench4life/refresh.log`, so "is it working?" is one command:

    tail -20 ~/.local/state/hench4life/refresh.log

A healthy cycle ends with `live site is serving the new snapshot`. If the board ever does go
stale, the page shows its own yellow banner, and the log names the step that gave up.

To stop or inspect the local half (in a normal terminal):

    systemctl --user list-timers fishing-board-refresh.timer
    systemctl --user status fishing-board-refresh.service
    systemctl --user disable --now fishing-board-refresh.timer

Turning it off does not break the board — GitHub's schedule keeps refreshing on its own.

## What the numbers mean (and don't)

- **Net / unit** = cooked buyout − auction cut − spices/water you must buy. Your fishing time
  is not charged, because nobody can price it without drop rates.
- **Vendor** = what an NPC vendor pays for one. No cut and no waiting, so it is the floor under
  every price here — and for junk fish it can beat the auction house after the cut.
- **Market / day** = buyout × sold/day × (1 − cut). It is pooled across **every realm** in the
  market, so it is a regional ceiling shared by all sellers — not your income.
- **No gold-per-hour anywhere.** ForeverEcon explicitly refuses to publish expected value per
  cast because drop rates don't exist publicly, and this board follows that rule.
- **Zone loot and skill gates are original-game data**, carried over and not re-verified in
  Forever. Treat them as strong defaults, not gospel.
- **Medians are padded.** The board prices to the *lowest buyout*, which is what actually sells.

## Attribution

Prices belong to [ForeverEcon](https://foreverecon.com) and AHledger. This is an unofficial
guild tool, not affiliated with or endorsed by Blizzard Entertainment. If the author of
ForeverEcon asks you to stop reading the pages, stop — and ask them for a feed instead.
