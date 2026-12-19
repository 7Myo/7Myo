"""Rebuild all cards from the public portfolio and GitHub."""

from urllib.request import urlopen, Request
from urllib.parse import urljoin, urlparse
from html import unescape, escape
from pathlib import Path
from base64 import b64encode
from datetime import date
import os
import math, json, re, textwrap, time
from urllib.error import HTTPError


def get(url):
    headers = {"User-Agent": "Myo-profile"}
    if url.startswith("https://api.github.com/") and os.getenv("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=30) as f:
                return f.read()
        except OSError as err:
            if attempt == 2 or isinstance(err, HTTPError) and err.code == 404:
                raise
            time.sleep(2**attempt)


def match(pattern, source):
    found = re.search(pattern, source, re.S)
    if not found:
        raise ValueError(f"Page format changed: {pattern}")
    return unescape(found[1]).strip()


api = "https://api.github.com/users/7Myo"
user = json.loads(get(api))
git = user["html_url"]
login = user["login"]
site = user["blog"].rstrip("/") + "/"
assert urlparse(site).scheme == "https" and urlparse(site).hostname in (
    "myodevelopement.fr",
    "www.myodevelopement.fr",
)
domain = urlparse(site).hostname.removeprefix("www.").upper()
page = get(site).decode()
css = "".join(
    get(urljoin(site, path)).decode()
    for path in re.findall(r'<link rel="stylesheet" href="(/[^"]+)"', page)
)


def color(key):
    return match("--" + key + ":(#[a-fA-F0-9]{6})", css)


K, C, W = color("background"), color("primary"), color("foreground")
headline = match(r"<h1[^>]*>([^<]+)", page)
name = (
    match(r"Je suis ([^,]+)", headline)
    if headline.startswith("Je suis ")
    else user["name"]
)
bio = match(r'class="hero__description">([^<]+)', page).split(". ")[0].rstrip(".") + "."
repos = {
    r["name"]: r
    for r in json.loads(get(api + "/repos?per_page=100&sort=pushed"))
    if not r["private"] and not r["fork"] and not r["archived"]
}
order = re.findall(
    r'class="showcase__stars" href="https://github.com/[^/]+/([^"]+)"', page
)
langs = [
    re.findall(r"<li>([^<]+)", ul)
    for ul in re.findall(r'aria-label="Langages">(.*?)</ul>', page)
]
tools = [
    re.findall(r"<li>([^<]+)", ul)
    for ul in re.findall(r'aria-label="Technologies">(.*?)</ul>', page)
]
if not order or len(order) != len(langs) or len(order) != len(tools):
    raise ValueError("Incomplete portfolio")
projects = [
    repos[n] for n in dict.fromkeys(order + list(repos)) if n in repos and n != login
]
hero = repos["My-Mirror"]
projects.remove(hero)
projects.insert(0, hero)
featured = hero["name"]
shot = match(
    r'<img [^>]*src="(https://raw.githubusercontent.com/'
    + re.escape(login + "/" + featured)
    + r'/[^"]+\.png)"',
    page,
)
png = get(shot)
if not png.startswith(b"\x89PNG") or len(png) > 3000000:
    raise ValueError("Invalid screenshot")
data = b64encode(png).decode()
techs = list(
    dict.fromkeys(
        [r["language"] for r in projects if r["language"]]
        + [
            x
            for n, ls, ts in zip(order, langs, tools)
            if n != login
            for x in ls[1:2] + ts[::-1][:1] + ts[:1]
        ]
    )
)[:7]


def metrics(r):
    return f"{r['stargazers_count']} ★   /   {r['forks_count']} FORKS"


def short(v, n):
    return textwrap.shorten(v, width=n, placeholder="…")


def t(x, y, v, size=20, color=W, b=400, mono=False, anchor="start"):
    face = "Courier New,monospace" if mono else "Arial,sans-serif"
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{face}" font-size="{size}" font-weight="{b}" fill="{color}">{escape(v)}</text>'


def box(x, y, w, h, c, r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>'


def save(n, w, h, c, s):
    Path("assets/" + n + ".svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {w} {h}" width="{w}" height="{h}"><defs><clipPath id="frame">{box(0, 0, w, h, c, 24)}</clipPath></defs><g clip-path="url(#frame)">{box(0, 0, w, h, c)}{s}</g></svg>'
    )


def m(x, y, v, c=W, z=14, a="start"):
    return t(x, y, v, z, c, 700, True, a)


def title(x, y, v, z, c):
    return t(x, y, v, z, c, 700).replace("<text", '<text letter-spacing="-2"')


def arrow(x, y, b, f):
    return (
        box(x - 20, y - 20, 40, 40, b, 20)
        + f'<path d="M{x - 7} {y + 7}l14 -14m-14 0h14v14" fill="none" stroke="{f}" stroke-width="2.4"/>'
    )


s = (
    m(36, 38, f"(00) {name.upper()} / @{login.upper()}", W, 16)
    + f'<circle class="status" cx="875" cy="31" r="5" fill="{C}"/>'
    + m(1044, 38, "PORTFOLIO WEB", W, 15, "end")
)
# Two ripples per six-second loop. Animate whole columns, not individual dots.
s += """<style>
@media (prefers-reduced-motion:no-preference) {
  @keyframes ripple {
    0%,100% {transform:translateY(0);opacity:.11}
    30% {transform:translateY(6px);opacity:.18}
    55% {transform:translateY(-7px);opacity:.43}
    72% {transform:translateY(-3px);opacity:.21}
  }
  .column {animation:ripple 3s ease-in-out var(--lag) infinite}
}
</style>"""
s += f'<g fill="{C}">'
for i in range(78):
    lag = abs(i - 38.5) * 0.052 - 2.58
    dots = []
    for j in range(19):
        r = (
            1.8
            + 1.35 * math.cos(i * 0.32 + j * 0.29)
            + 0.85 * math.sin(j * 0.51 - i * 0.18)
        )
        if r > 0.35:
            x, y = 20 + i * 13.5 - r, 62 + j * 14 - r
            dots.append(f"M{x:.1f} {y:.1f}h{2 * r:.1f}v{2 * r:.1f}h{-2 * r:.1f}Z")
    s += f'<path class="column" opacity=".17" style="--lag:{lag:.3f}s" d="{"".join(dots)}"/>'
s += "</g>"
font = [
    [15, 16, 16, 23, 17, 17, 15],
    [31, 4, 4, 4, 4, 4, 31],
    [31, 4, 4, 4, 4, 4, 4],
    [17, 17, 17, 31, 17, 17, 17],
    [17, 17, 17, 17, 17, 17, 14],
    [30, 17, 17, 30, 17, 17, 30],
]
s += (
    '<defs><pattern id="led" width="1" height="4" patternUnits="userSpaceOnUse">'
    + box(0, 0, 1, 4, C)
    + box(0, 0, 1, 1, "#29afb8")
    + "</pattern></defs>"
)


# Keep the LEDs on screen throughout the transition. Each one travels
# from a letter through a travelling wave to a letter or circuit trace.
def glyph_pixels(glyphs):
    start = 540 - 72 * len(glyphs) + 24
    return [
        (start + 24 * (6 * k + i), 112 + 24 * j)
        for k, rows in enumerate(glyphs)
        for j, row in enumerate(rows)
        for i in range(5)
        if row & (16 >> i)
    ]


origin = glyph_pixels(font)
target = [(x, y, 1) for x, y in glyph_pixels([font[1], [14, 17, 17, 31, 17, 17, 17]])]
traces = ""
for side in [-1, 1]:
    for level in [-1, 0, 1]:
        count = 9 if level else 13
        points = []
        for i in range(count):
            x = 540 + side * (174 + 24 * i)
            y = 184 + level * (36 + 24 * min(2, max(0, i - 2)))
            points.append(f"{x},{y}")
            target.append((x, y, 0.78 if i == count - 1 else 0.36))
        traces += f'<polyline points="{" ".join(points)}"/>'
        traces += f'<circle cx="{x}" cy="{y}" r="15"/>'
target.append((540, 184, 0))
assert len(origin) == len(target)
s += """<style>
.traces {opacity:0}
@media (prefers-reduced-motion:no-preference) {
  @keyframes route {
    0%,32%,100% {transform:translate(0,0) scale(1)}
    41% {transform:translate(var(--u),var(--v)) scale(.48)}
    50%,82% {transform:translate(var(--x),var(--y)) scale(var(--size))}
    91% {transform:translate(var(--u),var(--w)) scale(.48)}
  }
  @keyframes connect {
    0%,49%,90%,100% {opacity:0}
    57%,82% {opacity:.78}
  }
  @keyframes breathe {0%,100% {opacity:.36} 50% {opacity:.7}}
  .pixel {transform-box:fill-box;transform-origin:center;
          animation:route 6s cubic-bezier(.45,0,.4,1) var(--delay) infinite}
  .traces {animation:connect 6s ease -0.5s infinite}
  .status {animation:breathe 1.5s ease-in-out infinite}
}
</style>"""
s += f'<g class="traces" fill="none" stroke="{C}" stroke-width="2">{traces}</g>'
s += '<defs><filter id="halo" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="6" result="blur"/><feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>'
s += '<g filter="url(#halo)" fill="url(#led)">'
# Preserve horizontal order, so the two sides fold into matching traces.
for index, ((x, y), (tx, ty, size)) in enumerate(zip(sorted(origin), sorted(target))):
    phase = index / (len(origin) - 1)
    wave = 48 * math.sin(phase * math.tau * 2)
    u = 104 + 872 * phase - x
    v = 184 + wave - y
    w = 184 - wave - y
    style = (
        f"--x:{tx - x}px;--y:{ty - y}px;--size:{size};"
        f"--u:{u:.1f}px;--v:{v:.1f}px;--w:{w:.1f}px;"
        f"--delay:{abs(phase - 0.5) * 0.62 - 0.5:.3f}s"
    )
    s += f'<rect class="pixel" style="{style}" x="{x - 10}" y="{y - 10}" width="20" height="20" rx="1"/>'
s += "</g>"
s += (
    t(540, 390, short(headline, 50), 37, W, 700, False, "middle").replace(
        "<text", '<text letter-spacing="-1.7"'
    )
    + box(0, 435, 1080, 55, C)
    + m(
        540,
        469,
        "</>  "
        + "  +  ".join(
            [name.upper()] + [r["name"].upper()[:16] for r in projects[:3]] + [domain]
        )
        + "  </>",
        K,
        16,
        "middle",
    )
)
save("myo", 1080, 490, K, s)
s = (
    m(30, 46, "(01) À PROPOS", K)
    + m(495, 50, "</>", K, 24, "end")
    + title(30, 125, "Moi, c’est", 53, K)
    + box(29, 140, min(460, 48 + 33 * len(name)), 61, C, 8)
    + title(36, 188, name + ".", min(56, 650 // len(name)), K)
)
for i, l in enumerate(textwrap.wrap(bio, 37, max_lines=4, placeholder="…")):
    s += t(30, 236 + 30 * i, l, 22, K)
save("about", 530, 357, W, s)
s = f'<defs><clipPath id="shot">{box(24, 24, 482, 187, K, 14)}</clipPath><linearGradient id="fade" x2="0" y2="1"><stop offset=".6" stop-color="{K}" stop-opacity="0"/><stop offset="1" stop-color="{K}"/></linearGradient></defs><g clip-path="url(#shot)"><image x="24" y="24" width="482" height="187" preserveAspectRatio="xMidYMin slice" xlink:href="data:image/png;base64,{data}"/>{box(24, 24, 482, 187, "url(#fade)")}</g>'
s += (
    box(40, 38, 151, 32, C, 16)
    + m(115, 59, "PROJET PHARE", K, 13, "middle")
    + m(29, 240, "01 / " + (hero["language"] or "").upper() + " · " + metrics(hero))
    + title(28, 286, featured, min(48, 660 // len(featured)), W)
    + arrow(478, 260, C, K)
)
desc = (hero["description"] or featured).split(", ")[0].rstrip(".") + "."
for i, l in enumerate(textwrap.wrap(desc, 47, max_lines=2, placeholder="…")):
    s += t(29, 315 + 24 * i, l, 20, W)
save("featured", 530, 357, K, s)
icons = [None] * 3
icons[0] = [
    "  #####          ",
    " #     #         ",
    " #      ######## ",
    " #              #",
    " ################",
    " #              #",
    " #     #####    #",
    " #      ###     #",
    " #       #      #",
    " #              #",
    "  ############## ",
]
icons[1] = [
    " ############### ",
    "# # # #         #",
    "#################",
    "#               #",
    "#  ###########  #",
    "#  #####        #",
    "#               #",
    "#  ### ### ###  #",
    "#  ### ### ###  #",
    " ############### ",
]
icons[2] = [
    "  #############  ",
    " #             # ",
    " #             # ",
    " #   #  #  #   # ",
    " #  #   #   #  # ",
    " # #   #     # # ",
    " #  #  #    #  # ",
    " #   # #   #   # ",
    " #             # ",
    "  #############  ",
]
cards = [
    (r["name"], metrics(r), r["language"] or r["pushed_at"][:10], r["html_url"])
    for r in projects[1:4]
]
cards.extend(
    [
        ("Portfolio", f"{len([n for n in order if n != login])} PROJETS", domain, site),
        ("GitHub", f"{user['public_repos']} DÉPÔTS", login, git),
    ]
)
cards = cards[:3]
for i, (titletext, desc, tech, url) in enumerate(cards):
    b, f, accent = [(K, W, C), (W, K, K), (C, K, K)][i]
    n = "card" + str(i)
    s = (
        """<style>
    @media (prefers-reduced-motion:no-preference) {
      @keyframes floatIcon {0%,100% {transform:translateY(0)} 50% {transform:translateY(-6px)}}
      .icon {animation:floatIcon 4s ease-in-out infinite}
    }</style>"""
        + m(25, 44, "0" + str(i + 2), f)
        + arrow(306, 39, accent, b)
    )
    s += f'<g class="icon" style="animation-delay:-{i}s">'
    for j in range(12):
        for x in range(17):
            X, Y = 53 + x * 15, 69 + j * 15
            s += (
                box(X, Y, 12, 12, accent, 2)
                if j < len(icons[i]) and icons[i][j][x] == "#"
                else box(X + 5, Y + 5, 3, 3, ["#24343b", "#c3d5da", "#35c3ce"][i], 1.5)
            )
    s += (
        "</g>"
        + title(24, 274, titletext, min(39, 480 // len(titletext)), f)
        + m(25, 309, desc, f, 15)
        + m(25, 332, tech, f, 13)
    )
    save(n, 347, 351, b, s)
s = ""
unit = 1020 / (sum(map(len, techs)) + 4 * (len(techs) - 1))
x = 30
for i, v in enumerate(techs):
    s += m(x + len(v) * unit / 2, 57, v, W, min(25, unit * 1.6), "middle")
    x += len(v) * unit
    if i < len(techs) - 1:
        s += m(x + 2 * unit, 57, "+", C, 24, "middle")
    x += 4 * unit
save("stack", 1080, 94, color("secondary"), s)
for n, label, v, link, b, f in [
    ("portfolio", "(03) PORTFOLIO", "Voir mes projets", domain, C, K),
    ("repos", "(04) GITHUB", "Explorer le code", git[8:].upper(), K, W),
]:
    save(
        n,
        530,
        195,
        b,
        m(30, 45, label, f)
        + arrow(484, 42, f, b)
        + title(28, 123, v, 45, f)
        + m(30, 172, link, C if b == K else f, 16),
    )
page = get("https://github.com/users/" + login + "/contributions").decode()
days = sorted(re.findall(r'data-date="([0-9-]+)"[^>]*data-level="([0-4])"', page))
total = re.search(r"([0-9,]+)\s+contributions?\s+in the last year", page)
if not total or len(days) < 365:
    raise ValueError("Incomplete contribution graph")

active = record = streak = 0


def tint(amount):
    return "#" + "".join(
        f"{round(int(K[i : i + 2], 16) * (1 - amount) + int(C[i : i + 2], 16) * amount):02x}"
        for i in [1, 3, 5]
    )


palette = [tint(a) for a in [0.11, 0.32, 0.55, 0.8, 1]]
grid = ""
start = date.fromisoformat(days[0][0])
for day, level in days:
    current = date.fromisoformat(day)
    i = (current - start).days + (start.weekday() + 1) % 7
    if level != "0":
        active += 1
        streak += 1
        record = max(streak, record)
    else:
        streak = 0
    grid += f'<rect x="{40 + i // 7 * 19}" y="{74 + i % 7 * 19}" width="15" height="15" rx="3" fill="{palette[int(level)]}"/>\n'

stats = [
    ("contributions", "CONTRIBUTIONS / AN", total[1].replace(",", " "), C, K),
    ("days", "JOURS ACTIFS", active, K, W),
    ("streak", "SÉRIE RECORD", f"{record} j", W, K),
]
for n, label, value, b, f in stats:
    save(
        n,
        347,
        210,
        b,
        m(26, 42, label, f, 15)
        + title(24, 138, str(value), min(84, 440 // len(str(value))), f)
        + m(26, 185, f"AU {current:%d.%m.%Y}", f, 13),
    )
legend = m(40, 232, "MOINS", W, 13) + m(205, 232, "PLUS", W, 13)
for i, c in enumerate(palette):
    legend += box(100 + i * 19, 219, 15, 15, c, 3)
save(
    "calendar",
    1080,
    253,
    K,
    m(40, 42, "(02) ACTIVITÉ GITHUB")
    + m(1040, 42, f"{start:%d.%m.%Y} — {current:%d.%m.%Y}", W, 14, "end")
    + grid
    + legend,
)


def img(n, w, alt, url=""):
    tag = f'<img src="./assets/{n}.svg" width="{w}%" alt="{escape(alt)}">'
    return f'<a href="{escape(url)}">{tag}</a>' if url else tag


rows = [
    [img("myo", 100, "GitHub / IA · " + headline, site)],
    [
        img("about", 49, bio, site + "a-propos"),
        img("featured", 49, featured, hero["html_url"]),
    ],
    [img(n, 32, label + " " + str(value)) for n, label, value, b, f in stats],
    [
        img("card" + str(i), 32, name + " · " + tech, url)
        for i, (name, desc, tech, url) in enumerate(cards)
    ],
    [img("stack", 100, ", ".join(techs))],
    [img("calendar", 100, "Activité GitHub", git + "#year-list-container")],
    [
        img("portfolio", 49, "Voir mes projets", site + "projets"),
        img("repos", 49, "Explorer le code", git + "?tab=repositories"),
    ],
]
Path("README.md").write_text(
    "\n\n".join('<p align="center">' + " ".join(r) + "</p>" for r in rows) + "\n"
)
