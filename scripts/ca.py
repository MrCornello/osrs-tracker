# Builds data/ca.json: every combat achievement task from the OSRS Wiki bucket API.
# Rows are [id, name, tier, monster, type, task]. WikiSync (data/wikisync.json) lists the ids the player has done.
import json, sys, urllib.parse, urllib.request
UA = {'User-Agent': 'osrs-tracker (GitHub Actions)'}
q = "bucket('combat_achievement').select('id','name','tier','monster','type','task').limit(5000).run()"
url = 'https://oldschool.runescape.wiki/api.php?' + urllib.parse.urlencode({'action': 'bucket', 'query': q, 'format': 'json'})
with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as f:
    d = json.loads(f.read())
if 'error' in d:
    raise SystemExit(d['error'])
TIERS = {'Easy', 'Medium', 'Hard', 'Elite', 'Master', 'Grandmaster'}
rows = sorted([[int(r['id']), str(r.get('name') or ''), r['tier'], str(r.get('monster') or ''), str(r.get('type') or ''), str(r.get('task') or '')]
               for r in d['bucket'] if isinstance(r.get('id'), (int, float)) and r.get('tier') in TIERS])
if len(rows) < 400:
    raise SystemExit(f'Only {len(rows)} tasks - not saving')
json.dump(rows, open(sys.argv[1], 'w'), separators=(',', ':'))
print(len(rows), 'tasks')
