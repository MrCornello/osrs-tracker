# Builds data/diaries.json from the OSRS Wiki diary pages: {region: {tier: [{t, n, s, a, r}]}}
#   t = task, n = note, s = [[skill, level]] that are always needed, a = [[skill, level]] that are alternatives, r = requirement lines.
# The rows are in the same order as the true/false lists in WikiSync (the wiki's own diary checklist relies on that).
import json, re, sys, time, urllib.parse, urllib.request
from html.parser import HTMLParser

UA = {'User-Agent': 'osrs-tracker (GitHub Actions)'}
TIERS = ['Easy', 'Medium', 'Hard', 'Elite']
REGIONS = ['Ardougne', 'Desert', 'Falador', 'Fremennik', 'Kandarin', 'Karamja', 'Kourend & Kebos', 'Lumbridge & Draynor',
           'Morytania', 'Varrock', 'Western Provinces', 'Wilderness']

class Tables(HTMLParser):
    """Collects the cells of the diary tables. Tables nested in a cell only add text to that cell."""
    def __init__(self):
        super().__init__(); self.out = {}; self.depth = 0; self.rows = self.cell = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'table':
            if self.rows is None:
                if a.get('data-diary-tier') in TIERS:
                    self.rows = self.out.setdefault(a['data-diary-tier'], []); self.depth = 1
                return
            self.depth += 1
        if self.rows is None: return
        if self.depth == 1 and tag == 'tr': self.rows.append([])
        if self.depth == 1 and tag == 'td': self.cell = [['', []]]; self.rows[-1].append(self.cell)
        if self.cell is None: return
        if tag in ('li', 'p', 'br'): self.cell.append(['', []])
        if tag == 'span' and 'scp' in (a.get('class') or '').split() and a.get('data-skill') != 'Quest points' and str(a.get('data-level')).isdigit():
            self.cell[-1][1].append([a['data-skill'], int(a['data-level'])])
    def handle_endtag(self, tag):
        if self.rows is None: return
        if tag == 'table':
            self.depth -= 1
            if not self.depth: self.rows = self.cell = None
        elif tag == 'td' and self.depth == 1: self.cell = None
    def handle_data(self, d):
        if self.cell is not None: self.cell[-1][0] += d

def tidy(s):
    s = re.sub(r'\[(?:not boostable|nb)\]', ' (not boostable) ', s)
    s = re.sub(r'\[UK\]', ' (UK) / ', s); s = re.sub(r'\[US\]', ' (US)', s)
    s = re.sub(r'\[(?:sic|[a-z]|\d+|note \d+)\]', '', s)
    s = re.sub(r'\([\s\d,]*\)', '', s)                      # rune icons leave only their numbers
    return re.sub(r'\s+([,.;:])', r'\1', re.sub(r'\s+', ' ', s)).strip()

def task(row):
    head, *notes = [tidy(x[0]) for x in row[0] if tidy(x[0])]
    out = {'t': re.sub(r'^\d+\.\s*', '', head), 's': [], 'a': [], 'r': []}
    if notes: out['n'] = ' '.join(re.sub(r'^Note:\s*', '', n) for n in notes)
    for text, skills in (row[1] if len(row) > 1 else []):
        text = tidy(text)
        if text: out['r'].append(text)
        # A line that is only "81 Fishing and 91 Cooking" is a plain requirement; anything else ("or", "with ...") is conditional.
        rest = text.replace('(not boostable)', '')
        for sk, lv in skills: rest = rest.replace(f'{lv} {sk}', '', 1)
        out['a' if re.sub(r'\band\b|[,.\s]', '', rest) else 's'] += skills
    return out

def main(path):
    res = {}
    for r in REGIONS:
        q = urllib.parse.urlencode({'action': 'parse', 'page': r + ' Diary', 'prop': 'text', 'format': 'json', 'formatversion': 2, 'redirects': 1})
        with urllib.request.urlopen(urllib.request.Request('https://oldschool.runescape.wiki/api.php?' + q, headers=UA), timeout=60) as f:
            p = Tables(); p.feed(json.loads(f.read())['parse']['text'])
        res[r] = {t: [task(x) for x in p.out.get(t, []) if x] for t in TIERS}
        if not all(len(v) >= 4 for v in res[r].values()):
            raise SystemExit(f'{r}: unexpected page layout - not saving')
        time.sleep(0.5)
    json.dump(res, open(path, 'w'), separators=(',', ':'), ensure_ascii=False)
    print(sum(len(v) for r in res.values() for v in r.values()), 'tasks')

if __name__ == '__main__':
    main(sys.argv[1])
