# Builds data/slots.json: {item id: equipment slot} for tradeable items, from the OSRS Wiki bucket API.
import json, sys, time, urllib.parse, urllib.request
UA = {'User-Agent': 'osrs-tracker (GitHub Actions)'}
WIKI = 'https://oldschool.runescape.wiki/api.php?'

def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as f:
                return json.loads(f.read())
        except Exception:
            if i == 3: raise
            time.sleep(5 * (i + 1))

def bucket(name, fields):
    out, off = [], 0
    while True:
        q = f"bucket('{name}').select({','.join(repr(x) for x in fields)}).limit(5000).offset({off}).run()"
        d = get(WIKI + urllib.parse.urlencode({'action': 'bucket', 'query': q, 'format': 'json'}))
        if 'error' in d: raise SystemExit(d['error'])
        rows = d['bucket']; out += rows; off += len(rows)
        if len(rows) < 5000: return out
        time.sleep(1)

tradeable = {m['id'] for m in get('https://prices.runescape.wiki/api/v1/osrs/mapping')}
slot = {}
for r in bucket('infobox_bonuses', ['page_name', 'equipment_slot']):
    if r.get('equipment_slot'): slot.setdefault(r['page_name'], r['equipment_slot'])
out = {}
for r in bucket('infobox_item', ['page_name', 'item_id']):
    s = slot.get(r.get('page_name'))
    if not s: continue
    for i in r.get('item_id') or []:
        if str(i).isdigit() and int(i) in tradeable: out[int(i)] = s
if len(out) < 1000: raise SystemExit(f'Only {len(out)} items - not saving')
json.dump({str(k): out[k] for k in sorted(out)}, open(sys.argv[1], 'w'), separators=(',', ':'))
print(len(out), 'items with a slot')
