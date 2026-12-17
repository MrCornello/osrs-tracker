# Condenses the OSRS Wiki money making guide table into data/mmg.json.
import json, re, sys, html
h = json.load(open(sys.argv[1]))['parse']['text']
t = h[h.find('<table'):]; t = t[:t.find('</table>')]
out = []
for row in t.split('<tr>')[2:]:
    td = re.split(r'<td[^>]*?>', row)
    cells = re.findall(r'<td([^>]*)>(.*?)</td>', row, re.S)
    if len(cells) < 6: continue
    m = re.search(r'href="(/w/[^"]+)"[^>]*>([^<]+)</a>', cells[0][1])
    p = re.search(r'data-sort-value="(-?[\d.]+)"', cells[1][0])
    if not m or not p: continue
    req = []
    for li in re.findall(r'<li>(.*?)</li>', cells[2][1], re.S) or [cells[2][1]]:
        rec = 'recommended' in li
        for s, l in re.findall(r'data-skill="([^"]+)" data-level="([^"]*)"', li):
            n = re.match(r'\d+', l)
            if n: req.append([s.lower(), int(n.group()), 1 if rec else 0])
    strip = lambda x: html.unescape(re.sub(r'<[^>]+>', '', x)).strip()
    out.append({'n': html.unescape(m.group(2)).replace('Money making guide/', ''), 'u': m.group(1), 'p': round(float(p.group(1))),
                's': req, 'c': strip(cells[3][1]), 'i': strip(cells[4][1]), 'm': 'Member' in cells[5][1]})
json.dump(out, open(sys.argv[2], 'w'), separators=(',', ':'))
print(len(out), 'methods')
