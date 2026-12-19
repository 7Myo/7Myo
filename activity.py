"""Generate profile cards from the public GitHub contribution graph."""
from datetime import date
from pathlib import Path
import re
from urllib.request import urlopen

with urlopen("https://github.com/users/7Myo/contributions", timeout=30) as response:
    page = response.read().decode()
days = sorted(re.findall(r'data-date="([0-9-]+)"[^>]*data-level="([0-4])"', page))
total = re.search(r'([0-9,]+)\s+contributions?\s+in the last year', page)
if not total or len(days) < 365:
    raise ValueError("Incomplete contribution graph")

active = record = streak = 0
palette = ['#112226', '#145059', '#218894', '#39c8d0', '#a4f8fc']
grid = ''
start = date.fromisoformat(days[0][0])
for day, level in days:
    current = date.fromisoformat(day)
    i = (current - start).days + (start.weekday()+1)%7
    if level != '0':
        active += 1
        streak += 1
        record = max(streak, record)
    else:
        streak = 0
    grid += f'<rect x="{38+i//7*19}" y="{79+i%7*19}" width="15" height="15" rx="3" fill="{palette[int(level)]}"/>\n'


def save(name, width, height, body):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<rect width="100%" height="100%" rx="24" fill="#050709"/>
<g font-family="Arial,sans-serif" fill="#f8fafc" font-weight="700">
{body}</g></svg>'''
    Path(f'assets/{name}.svg').write_text(svg, encoding='utf-8')


for name, label, value in [
    ('contributions', 'CONTRIBUTIONS / AN', total[1].replace(',', ' ')),
    ('days', 'JOURS ACTIFS', active),
    ('streak', 'SÉRIE RECORD', f'{record} j'),
]:
    save(name, 351, 160, f'''
<text x="26" y="42" font-size="19" fill="#52e8ed" font-family="Courier New,monospace">{label}</text>
<text x="24" y="126" font-size="74">{value}</text>''')

save('calendar', 1080, 245, f'''
<text x="38" y="46" font-size="19" fill="#52e8ed" font-family="Courier New,monospace">03   /   ACTIVITÉ GITHUB</text>
<text x="1041" y="46" font-size="20" text-anchor="end">{start:%d.%m.%Y} – {current:%d.%m.%Y}</text>
{grid}''')
