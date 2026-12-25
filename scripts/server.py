# Runs in GitHub Actions: sends price alerts through ntfy and saves a daily bank value.
# Reads the app's sync Gist with the GIST_TOKEN secret and writes osrs-tracker-server.json next to it.
import json, os, re, sys, time, datetime, urllib.request, urllib.error, urllib.parse

FN, SFN = 'osrs-tracker-data.json', 'osrs-tracker-server.json'
GH = os.environ.get('GH_API', 'https://api.github.com')
PRICES = os.environ.get('PRICES_API', 'https://prices.runescape.wiki/api/v2/osrs')
NTFY = os.environ.get('NTFY_URL', 'https://ntfy.sh')
TOKEN = os.environ.get('GIST_TOKEN', '').strip()
UA = 'osrs-tracker (GitHub Actions)'

def req(url, data=None, method=None, headers=None, auth=False):
    h = {'User-Agent': UA, **(headers or {})}
    if auth:
        h.update({'Authorization': 'Bearer ' + TOKEN, 'Accept': 'application/vnd.github+json'})
    r = urllib.request.Request(url, data=data, method=method, headers=h)
    with urllib.request.urlopen(r, timeout=60) as f:
        return f.read()

def gist_file(g, name):
    f = (g.get('files') or {}).get(name)
    if not f:
        return None
    return req(f['raw_url']).decode() if f.get('truncated') else f.get('content')

def main():
    if not TOKEN:
        print('No GIST_TOKEN secret - nothing to do.'); return
    gist = None
    for page in range(1, 11):
        lst = json.loads(req(f'{GH}/gists?per_page=100&page={page}', auth=True))
        gist = next((g for g in lst if FN in (g.get('files') or {})), None)
        if gist or len(lst) < 100:
            break
    if not gist:
        print('No sync Gist found.'); return
    g = json.loads(req(f"{GH}/gists/{gist['id']}", auth=True))
    S = json.loads(gist_file(g, FN) or '{}')
    try:
        srv = json.loads(gist_file(g, SFN) or '{}')
    except ValueError:
        srv = {}
    latest = json.loads(req(PRICES + '/latest'))['data']
    mid = lambda l: ((l['high'] + l['low']) / 2 if l.get('high') and l.get('low') else l.get('high') or l.get('low')) if l else None
    changed = False

    # Price alerts, same rules as the app: "above" uses the buy (high) price, "below" the sell (low) price.
    topic, fired, names = (S.get('ntfy') or '').strip(), set(srv.get('fired') or []), None
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', topic):
        topic = ''  # same rule as the app; anything else could point the request somewhere else on ntfy
    num = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    keys = set()
    for a in S.get('alerts') or []:
        if not isinstance(a, dict):
            continue
        l = latest.get(str(a.get('id')))
        if not l or not num(a.get('price')):
            continue
        k = f"{a['id']}:{a.get('dir')}:{a['price']}"; keys.add(k)
        p = l.get('high') if a.get('dir') == 'above' else l.get('low')
        if p is None:
            continue
        hit = p >= a['price'] if a.get('dir') == 'above' else p <= a['price']
        if hit and k not in fired and topic:
            if names is None:
                names = {str(m['id']): m['name'] for m in json.loads(req(PRICES + '/mapping'))}
            name = names.get(str(a['id']), f"Item {a['id']}")
            msg = f"{name}: {p:,} gp ({a.get('dir')} {a['price']:,})"
            req(f"{NTFY}/{topic}", data=msg.encode(), method='POST', headers={'Title': 'OSRS price alert', 'Tags': 'moneybag'})
            print('Sent alert'); fired.add(k)
        elif not hit:
            fired.discard(k)
    fired &= keys
    if sorted(fired) != sorted(srv.get('fired') or []):
        srv['fired'] = sorted(fired); changed = True

    # Farming timers: one notification per timer when it is ready.
    sent = set(srv.get('timersSent') or [])
    now_ms = time.time() * 1000
    live = set()
    for t in S.get('timers') or []:
        if not isinstance(t, dict):
            continue
        if t.get('ntfy'):
            continue  # the app already scheduled this one on ntfy
        k = f"{t.get('id')}:{t.get('end')}"; live.add(k)
        if topic and k not in sent and isinstance(t.get('end'), (int, float)) and t['end'] <= now_ms:
            name = str(t.get('name') or 'Timer')[:40]
            req(f"{NTFY}/{topic}", data=f"{name} is ready".encode(), method='POST', headers={'Title': 'OSRS farming', 'Tags': 'seedling'})
            print('Sent timer'); sent.add(k)
    sent &= live
    if sorted(sent) != sorted(srv.get('timersSent') or []):
        srv['timersSent'] = sorted(sent); changed = True

    # One bank value per day (updated at most every 3 hours to keep Gist history small).
    bank, cash = S.get('bank') or [], num(S.get('cash')) or 0
    if bank or cash:
        today = datetime.datetime.now().strftime('%Y-%m-%d')
        h = srv.get('bankHist') or []
        if not h or h[-1].get('d') != today or time.time() - (srv.get('bankT') or 0) > 3 * 3600:
            v = round(sum((mid(latest.get(str(b.get('id')))) or 0) * (num(b.get('qty')) or 0) for b in bank if isinstance(b, dict)) + cash)
            if h and h[-1].get('d') == today:
                h[-1]['v'] = v
            else:
                h.append({'d': today, 'v': v})
            srv['bankHist'] = h[-3000:]; srv['bankT'] = int(time.time()); changed = True

    # Let the app show that the check runs; refresh the timestamp at least every 30 minutes.
    if changed or time.time() - (srv.get('t') or 0) > 1800:
        srv['t'] = int(time.time())
        req(f"{GH}/gists/{gist['id']}", data=json.dumps({'files': {SFN: {'content': json.dumps(srv, separators=(',', ':'))}}}).encode(),
            method='PATCH', headers={'Content-Type': 'application/json'}, auth=True)
        print('Updated server file')

if __name__ == '__main__':
    try:
        main()
    except urllib.error.HTTPError as e:
        # Only the host: the full URL holds the Gist id or ntfy topic, and Actions logs are public.
        sys.exit(f'HTTP {e.code} from {urllib.parse.urlsplit(e.url).hostname}')
    except urllib.error.URLError as e:
        sys.exit(f'Network error: {type(e.reason).__name__}')
