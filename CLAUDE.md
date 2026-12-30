# OSRS tracker – notes for Claude

Personal Old School RuneScape tracker for the account **mr max lvl**: prices, bank, account stats, collection log, pets, flips and money making.
It is a PWA on GitHub Pages: https://mrcornello.github.io/osrs-tracker/ (served from `main`, repo root). The owner uses it on iPhone and Mac.

## Ground rules
- **Free only.** The owner pays for nothing but Claude Pro. No paid services, servers or APIs.
- **No build step, no dependencies.** Plain HTML/CSS/JS. Keep it that way.
- **Never commit secrets.** The GitHub sync token lives only in each device's localStorage and in the repo secret `GIST_TOKEN`.
- The UI is in English; the owner usually writes in Danish.
- Always `git pull` before pushing: the workflows commit to `main` every few hours.
- **New API host?** Add it to the Content-Security-Policy meta tag at the top of `index.html` (`connect-src`, or `img-src` for images), or the browser blocks it.
- Don't edit `data/` by hand: the workflow overwrites it.
- Saved data must stay backward compatible: old `S` shapes in localStorage and the Gist must still load.

## Files
- `index.html`: the whole app (CSS + one `<script>`). All code is inside a `{ … }` block, so functions are not on `window`.
- `sw.js`: service worker, network-first. **Bump `C` (`osrs-pt-vN`) on every change to `index.html`**, or phones keep the old version.
- `manifest.json`, `icon-*.png`: PWA metadata.
- `data/`: written by GitHub Actions, read by the app from the same origin:
  - `clog.json`, `pet-hours.json` come from TempleOSRS (it has no CORS, so the browser can't fetch it directly).
  - `mmg.json` comes from the OSRS Wiki money making guide, built by `scripts/mmg.py`.
  - `rsn.txt` holds the username the workflow fetches.
  - `wikisync.json` is the player's WikiSync data (quests, diaries, combat achievements) from sync.runescape.wiki. It only changes when the player logs in with the RuneLite WikiSync plugin. Used by Account → Combat tasks and Diaries.
  - `diaries.json` has every achievement diary task with its requirements, from the OSRS Wiki diary pages (`scripts/diary.py`). Rows are in the same order as WikiSync's true/false lists.
  - `clog-seen.json` holds the first-seen time of drops WikiSync has but TempleOSRS hasn't (`scripts/seen.py`). `mergeLog()` adds them to the log, but only ids TempleOSRS lists: WikiSync also returns recolours that aren't separate slots.
  - The session planner (Account → What now?, `nowRows()`) combines these files. `NOW_ACTS` lists its activities with access requirements checked against the OSRS Wiki; effort levels and ranking weights without a wiki guide are our own estimates.
  - `TASKS` maps Slayer tasks to planner activities, from the `cat` field on the wiki's monster pages.
  - `ca.json` lists every combat achievement as `[id, name, tier, monster, type, task]`, from the OSRS Wiki bucket API (`scripts/ca.py`). WikiSync gives the ids that are done.
  - The next-tier card on Combat tasks (`caNextHtml()`) works out reward tiers from `ca.json`: a tier needs every point up to and including it (OSRS Wiki). `caSuggest()` ranks the remaining tasks; its weights are our own estimates.
  - `slots.json` maps item ids to equipment slots, from the OSRS Wiki bucket API (`scripts/cats.py`). The bank uses it for its sections; other sections are matched by item name in `catOf()`.
  - `methods.json` maps skills to training methods `[name, level, xp, items used, items made]`, from the wiki's recipe bucket (`scripts/methods.py`). Used by the skill calculator; `ACTS` is only a fallback. Bones are listed at burying XP: the calculator's multiplier covers altars.
  - `combine.json` (same script) lists `[name, levels, items used, items made, how]` for every tradeable item made from tradeable items, plus Grand Exchange item sets both ways. Bank → Hidden money (`hiddenRows()`) picks the best use of each bank item greedily, so nothing is counted twice; potion decanting is worked out in `decantRows()`.
- Collection → Farming → Best herb (`herbRows()`) follows the wiki's Module:Herb Farming calculator. Patches come from WikiSync quests and diaries; growth data is in `HERB_T`.
- `clean()` runs while the script is still loading, so it must not use constants defined further down.
- `scripts/mmg.py`: parses the wiki guide table into `data/mmg.json`.
- `scripts/server.py`: reads the sync Gist, sends price alerts to ntfy and saves a daily bank value into the Gist file `osrs-tracker-server.json`.
- `.github/workflows/temple.yml`: runs every 3 h. Fetches the TempleOSRS and wiki data and commits it if it changed.
- `.github/workflows/alerts.yml`: scheduled every 15 min, but GitHub often runs it hours apart. Runs `scripts/server.py` with the `GIST_TOKEN` secret, and does nothing if the secret is missing.
- Farming timers up to 3 days are scheduled directly on ntfy by the app (`schedTimer()`, marked `ntfy:1`); `server.py` only sends the rest.

## App structure (index.html)
- State `S` is saved in localStorage (`osrs-pt-v1`) by `save()`. `save(true)` is an automatic save and doesn't mark the data for sync.
- Device sync uses a private GitHub Gist (`osrs-tracker-data.json`). The newest version wins, using `S.updated`. Sync settings are in localStorage `osrs-sync`.
- Tabs come from `TABS` (Home, Bank, Prices, Account, Collection; settings is the `more` view behind the sync button at the top right (`#gear`)), sub-tabs from `SUBS`. `route()` maps old `data-go` links (e.g. `market:flips`) to the new places. The OSRS-style look is `body.osrs` CSS; `S.theme='dark'` switches it off. Each view is a `vXxx()` function that returns HTML. `render()` redraws.
- Events are delegated: `click` checks `id === …` or `data-*` attributes; `change` handles selects and checkboxes.
- External APIs (all allow CORS):
  - prices.runescape.wiki `/api/v2/osrs`: `mapping`, `latest`, `1h`, `timeseries` (takes `lookback`; map from old step names in `LOOKBACK`). v1 may be removed. Since 2026-09-30 data comes from Jagex (all clients), so volumes are higher than before.
  - api.weirdgloop.org: long-term price history.
  - api.wiseoldman.net `/v2`: player stats and gains.
  - The OSRS Wiki blocks generic user agents; scripts send `osrs-tracker (…)`.
- GE tax: 2%, rounded down, capped at 5M per item, and no tax under 50 gp. Exempt items are listed in `TAX_EXEMPT`, taken from the OSRS Wiki "Grand Exchange" page.

## Testing
No test suite. To check a change:
1. Run `node --check` on the extracted script.
2. Serve the folder (`python3 -m http.server`) and load it with Playwright at a 390×844 phone viewport.
3. Check for page errors, then click through the tabs with real data.
   Plant test data in localStorage from a page that doesn't run the app (e.g. `manifest.json`), or the app saves its empty state over it.

Known data limits:
- Wise Old Man has only tracked this account since 2026-09-25.
- TempleOSRS gives items owned before the first sync that sync's date (2026-12-17).
