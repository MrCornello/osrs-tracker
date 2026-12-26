# Keeps data/clog-seen.json: {item id: unix time} for collection log items WikiSync has but TempleOSRS does not have yet.
# WikiSync has no drop dates, so the first time an item shows up is used. Only ids TempleOSRS knows are real log slots
# (WikiSync also lists recolours, e.g. the Volcanic Mine prospector outfit).
import json, os, sys, time

def norm(s): return str(s or '').replace('_', ' ').strip().lower()

def seen(clog, ws, old, now):
    if norm(clog.get('player')) != norm(ws.get('username')): return {}
    items = [x for v in (clog.get('items') or {}).values() if isinstance(v, list) for x in v]
    known = {int(x['id']) for x in items}
    owned = {int(x['id']) for x in items if float(x.get('count') or 0) > 0}
    return {str(i): old.get(str(i), now) for i in sorted(set(map(int, ws.get('collection_log') or [])) & known - owned)}

if __name__ == '__main__':
    clog, ws, path = sys.argv[1:4]
    old = json.load(open(path)) if os.path.exists(path) else {}
    out = seen(json.load(open(clog))['data'], json.load(open(ws)), old, int(time.time()))
    json.dump(out, open(path, 'w'), separators=(',', ':'))
    print(len(out), 'items only in WikiSync')
