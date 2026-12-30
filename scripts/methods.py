# Builds data/methods.json for the skill calculator, from the OSRS Wiki bucket API ("recipe" bucket).
# {skill: [[name, level, xp, [[item, qty]], [[item, qty]]]]}: items used, then items made. Lists only hold tradeable items and coins.
import json, re, sys, time, urllib.parse, urllib.request
UA = {'User-Agent': 'osrs-tracker (GitHub Actions)'}
WIKI = 'https://oldschool.runescape.wiki/api.php?'
MAKE = {'Construction', 'Cooking', 'Crafting', 'Firemaking', 'Fletching', 'Herblore', 'Magic', 'Prayer', 'Runecraft', 'Smithing'}
GATHER = {'Fishing', 'Hunter', 'Mining', 'Thieving', 'Woodcutting'}   # nothing to buy: only XP per action
BURN = {'Prayer', 'Firemaking'}                                        # the wiki leaves out the bone or log itself

# Built or repaired once, so not a way to train.
ONCE = re.compile(r'Half-built|Broken |Museum Camp|Hallowed Sepulchre|STASH|^Fire of |Fossil Island|Upgrade')

def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as f:
                return json.loads(f.read())
        except Exception:
            if i == 3: raise
            time.sleep(5 * (i + 1))

def num(v):
    try: n = float(str(v).replace(',', ''))
    except ValueError: return None
    return None if n != n or n <= 0 else int(n) if n == int(n) else n

def main(path):
    trade = {m['name'].lower(): m['name'] for m in get('https://prices.runescape.wiki/api/v2/osrs/mapping')}
    rows, off = [], 0
    while True:
        q = f"bucket('recipe').select('page_name','source_template','production_json').limit(5000).offset({off}).run()"
        d = get(WIKI + urllib.parse.urlencode({'action': 'bucket', 'query': q, 'format': 'json'}))
        if 'error' in d: raise SystemExit(d['error'])
        rows += d['bucket']; off += len(d['bucket'])
        if len(d['bucket']) < 5000: break
        time.sleep(1)
    out, seen = {}, {}
    for r in rows:
        try: p = json.loads(r.get('production_json') or '')
        except ValueError: continue
        o = p.get('output') if isinstance(p.get('output'), dict) else {}
        mats = p.get('materials') or []
        ins = [[('Coins' if m.get('name') == 'Coins' else trade.get(str(m.get('name')).lower())), num(m.get('quantity'))] for m in mats]
        if not all(n and c for n, c in ins): continue           # something you can't buy
        plain = r.get('source_template') != 'recipe'
        name = str(o.get('name') or p.get('name') or r.get('page_name') or '').strip()
        if not name: continue
        if ONCE.search(f"{r.get('page_name')} {o.get('subtxt')}"): continue
        made = trade.get(name.lower()) if not plain else None
        name = re.sub(r'#.*', '', name).strip()
        sub = re.sub(r'<[^>]*>|[\[\]]', '', str(o.get('subtxt') or '')).split('|')[-1].strip()
        qty = num(o.get('quantity'))
        if made and not qty: continue
        for s in p.get('skills') or []:
            sk, xp, lv = str(s.get('name')).capitalize(), num(s.get('experience')), num(s.get('level'))
            if not xp or not lv: continue  # no level given: don't guess
            use = ins
            if plain:
                if sk in GATHER:
                    key = (re.sub(r'^big | tree$', '', name.lower().replace('raw ', '')), xp)   # the wiki lists some twice
                    if key in seen.setdefault(sk, set()): continue
                    seen[sk].add(key)
                elif sk in BURN and not mats and trade.get(name.lower()):
                    # Altars, spells and the like give the same bones more XP: the app has a multiplier for that.
                    if not re.match(r'(N/A|\[\[Fire\]\].*|)$', str(p.get('facilities') or '')): continue
                    use = [[trade[name.lower()], 1]]
                else: continue
            elif sk not in MAKE or not ins: continue
            if not plain and not made and sk in ('Herblore', 'Cooking'): continue  # a half-finished step
            if any(n == made for n, _ in use): continue
            out.setdefault(sk.lower(), {}).setdefault((name + (f' ({sub})' if sub and sub.lower() not in name.lower() else ''), json.dumps([use, made])),
                [name + (f' ({sub})' if sub and sub.lower() not in name.lower() else ''), int(lv), xp, use, [[made, qty]] if made else []])
    res = {k: sorted(v.values(), key=lambda a: (a[1], a[0])) for k, v in sorted(out.items())}
    n = sum(map(len, res.values()))
    if n < 1000 or len(res) < 12: raise SystemExit(f'Only {n} methods - not saving')
    json.dump(res, open(path, 'w'), separators=(',', ':'), ensure_ascii=False)
    print(n, {k: len(v) for k, v in res.items()})

if __name__ == '__main__':
    main(sys.argv[1])
