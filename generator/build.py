#!/usr/bin/env python3
"""QA Report — gera os SVGs do perfil a partir de:
  design/tokens.json  (cores, fontes, raios, movimento)
  profile.json        (conteúdo)
  API do GitHub       (números e projetos; usa GITHUB_TOKEN se houver, senão data/github.json)

Uso:  python generator/build.py            (offline se não houver token)
      GITHUB_TOKEN=... python generator/build.py
Só usa a biblioteca padrão do Python.
"""
import datetime
import html
import json
import os
import math
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
T = json.loads((ROOT / "design/tokens.json").read_text(encoding="utf-8"))
P = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
THEME = os.environ.get("THEME") or P.get("theme", "forest")
OUT = Path(os.environ["OUT"]) if os.environ.get("OUT") else ROOT / "assets"
CACHE = ROOT / "data/github.json"
C, F, M = T["themes"][THEME], T["font"], T["motion"]
R = T["radius"]
G = T["space"]["gutter"]
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


# ---------------------------------------------------------------- cor
# Cada tecnologia usa a cor da própria marca, "afinada" em OKLCH para a mesma luminosidade:
# assim Playwright continua verde e TypeScript azul, mas todas convivem no mesmo tema.
def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gam(c):
    c = 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
    return max(0, min(255, round(c * 255)))


def to_oklch(h):
    r, g, b = (_lin(int(h[i:i + 2], 16)) for i in (1, 3, 5))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    bb = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return L, math.hypot(a, bb), math.atan2(bb, a)


def _rgb(L, Cc, H):
    a, b = Cc * math.cos(H), Cc * math.sin(H)
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def tune(h, L, cmax):
    _, c0, H = to_oklch(h)
    c = min(c0, cmax)
    while c > 0 and any(v < 0 or v > 1 for v in _rgb(L, c, H)):
        c -= 0.004
    return "#" + "".join(f"{_gam(v):02X}" for v in _rgb(L, max(c, 0), H))


_TECH = {k.lower(): v for k, v in T["tech"].items()}


def tech(name, fallback=None):
    raw = _TECH.get(str(name).lower())
    if not raw:
        return fallback or C["muted"]
    return tune(raw, C["tech_l"], C["tech_c"])


DATA = [tech(n) for n in T["data-series"]]


# ---------------------------------------------------------------- helpers
def esc(s):
    return html.escape(str(s), quote=True)


def text_w(s, size, mono=False, bold=False):
    """Largura aproximada do texto (não há medição real dentro de um SVG estático)."""
    if mono:
        return len(s) * size * 0.61
    w = 0.0
    for ch in s:
        if ch in "iljtfrI.,:;|!' ·":
            w += 0.32
        elif ch in "mwMW":
            w += 0.88
        elif ch.isupper() or ch.isdigit():
            w += 0.64
        else:
            w += 0.54
    return w * size * (1.06 if bold else 1.0)


def wrap(s, size, max_w, **kw):
    lines, cur = [], ""
    for word in s.split():
        test = f"{cur} {word}".strip()
        if text_w(test, size, **kw) <= max_w:
            cur = test
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def d(sec):
    return f"animation-delay:{sec:.2f}s"


BASE_CSS = f"""
text{{font-family:{F['sans']}}}
.mono{{font-family:{F['mono']}}}
.serif{{font-family:{F['serif']};font-style:italic}}
.in{{animation:rise {M['enter']} {M['ease-out']} both}}
.fade{{animation:fade 1s ease both}}
.grow{{transform-box:fill-box;transform-origin:0 50%;animation:grow 1.2s {M['ease-in-out']} both}}
.pulse{{animation:pulse 2.4s ease-in-out infinite}}
.blink{{animation:blink 1.1s steps(1) infinite}}
@keyframes rise{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:none}}}}
@keyframes fade{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes grow{{from{{transform:scaleX(0)}}to{{transform:scaleX(1)}}}}
@keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.25}}}}
@keyframes blink{{50%{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
"""


def svg(w, h, body, title, desc, css=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-labelledby="t d"><title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>'
        f"<style>{BASE_CSS}{DRIFT_CSS if 'drift' in body else ''}{css}</style>{body}</svg>\n"
    )


def glows(w, h, spots, rx=None, uid="g"):
    """Manchas de luz coloridas (radial) atrás do conteúdo, derivando devagar."""
    if not C["glow"] or not spots:
        return ""
    rx = R["card"] if rx is None else rx
    defs, body = [], []
    for k, (x, y, rad, col) in enumerate(spots):
        defs.append(f'<radialGradient id="{uid}{k}"><stop offset="0" stop-color="{col}" stop-opacity="{C["glow"]}"/>'
                    f'<stop offset="1" stop-color="{col}" stop-opacity="0"/></radialGradient>')
        body.append(f'<circle class="drift{k % 3}" cx="{x}" cy="{y}" r="{rad}" fill="url(#{uid}{k})"/>')
    return (f'<defs>{"".join(defs)}<clipPath id="{uid}c"><rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{rx}"/></clipPath></defs>'
            f'<g clip-path="url(#{uid}c)">{"".join(body)}</g>')


DRIFT_CSS = ("".join(
    f".drift{k}{{animation:drift{k} {11 + k*3}s ease-in-out infinite alternate}}"
    f"@keyframes drift{k}{{from{{transform:translate(0,0)}}to{{transform:translate({dx}px,{dy}px)}}}}"
    for k, (dx, dy) in enumerate([(40, 18), (-36, -14), (24, -22)])))


def frame(w, h, fill=None, dots=False, rx=None, spots=None):
    rx = R["card"] if rx is None else rx
    out = f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{rx}" fill="{fill or C["surface"]}" stroke="{C["line"]}"/>'
    if dots:
        out = (
            '<defs><pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse">'
            f'<circle cx="2" cy="2" r="1.1" fill="{C["muted"]}"/></pattern>'
            '<linearGradient id="fadeR" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            '<stop offset="1" stop-color="#fff" stop-opacity=".22"/></linearGradient>'
            f'<mask id="dm"><rect width="{w}" height="{h}" fill="url(#fadeR)"/></mask></defs>'
            + out
            + f'<rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="{rx}" fill="url(#dots)" mask="url(#dm)"/>'
        )
    if spots:
        base_end = out.index("/>", out.index('<rect x=".5"')) + 2
        out = out[:base_end] + glows(w, h, spots, rx) + out[base_end:]
    return out


def sec_color(num):
    return C["accent"] if int(num) == 0 else DATA[(int(num) - 1) % len(DATA)]


def label(x, y, num, name, anchor="start"):
    """Rótulo de seção: '02 — TELEMETRY' (cada seção tem a sua cor)."""
    return (
        f'<text x="{x}" y="{y}" class="mono" font-size="{T["type-scale"]["label"]}" letter-spacing="2.2" '
        f'fill="{sec_color(num)}" text-anchor="{anchor}"><tspan font-weight="700">{num}</tspan>'
        f'<tspan fill="{C["muted"]}"> — </tspan>{esc(name)}</text>'
    )


def meta(x, y, s, anchor="end", color=None):
    return (
        f'<text x="{x}" y="{y}" class="mono" font-size="11" letter-spacing="1" '
        f'fill="{color or C["muted"]}" text-anchor="{anchor}">{esc(s)}</text>'
    )


def check_icon(cx, cy, r=8, fill=None, stroke=None):
    s = r / 8
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill or C["muted"]}"/>'
        f'<path d="M{cx-3.6*s:.1f} {cy+0.2*s:.1f}l{2.4*s:.1f} {2.4*s:.1f} {4.8*s:.1f}-{5*s:.1f}" '
        f'fill="none" stroke="{stroke or C["ink"]}" stroke-width="{1.9*s:.1f}" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def month(iso):
    dt = datetime.date.fromisoformat(iso[:10])
    return f"{MONTHS[dt.month-1]} {dt.year}"


# ---------------------------------------------------------------- data
QUERY = """query($login:String!){user(login:$login){
  repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}){
    totalCount nodes{name stargazerCount pushedAt url primaryLanguage{name}}}
  contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{contributionCount date}}}}
  pullRequests{totalCount}
  followers{totalCount}}}"""


def fetch():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        if CACHE.exists():
            print("sem GITHUB_TOKEN: usando data/github.json")
            return json.loads(CACHE.read_text(encoding="utf-8"))
        raise SystemExit("Sem GITHUB_TOKEN e sem data/github.json")
    body = json.dumps({"query": QUERY, "variables": {"login": P["username"]}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "User-Agent": "qa-report-profile"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        u = json.load(r)["data"]["user"]
    repos = u["repositories"]["nodes"]
    data = {
        "synced": datetime.date.today().isoformat(),
        "repos": u["repositories"]["totalCount"],
        "stars": sum(x["stargazerCount"] for x in repos),
        "contributions": u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "weeks": [
            [w["contributionDays"][0]["date"], sum(x["contributionCount"] for x in w["contributionDays"])]
            for w in u["contributionsCollection"]["contributionCalendar"]["weeks"]
        ],
        "prs": u["pullRequests"]["totalCount"],
        "followers": u["followers"]["totalCount"],
        "repo_info": {
            x["name"]: {
                "stars": x["stargazerCount"],
                "pushed": x["pushedAt"][:10],
                "language": (x["primaryLanguage"] or {}).get("name"),
                "url": x["url"],
            }
            for x in repos
        },
    }
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return data


# ---------------------------------------------------------------- components
# Animações: CSS (keyframes) + SMIL leve. GitHub mostra o SVG como <img>: sem JS e sem hover,
# então a "interatividade" vem de ciclos em loop. Todo elemento tem estado base legível
# (o que aparece com prefers-reduced-motion).


def kf(name, stops):
    return "@keyframes " + name + "{" + "".join(f"{p}{{{decl}}}" for p, decl in stops) + "}"


def pct(t, cyc):
    return f"{max(0.0, min(100.0, 100 * t / cyc)):.2f}%"


def spinner(cx, cy, cls, r=6.5, color=None):
    return (
        f'<g class="{cls}"><circle class="spin" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color or C["accent"]}" '
        f'stroke-width="2" stroke-linecap="round" stroke-dasharray="{r*1.6:.1f} {r*6.3:.1f}"/></g>'
    )


SPIN_CSS = ".spin{transform-box:fill-box;transform-origin:50% 50%;animation:spin .75s linear infinite}" \
           "@keyframes spin{to{transform:rotate(360deg)}}"


def show_until_end(name, t, cyc, end=None, dx=-5):
    """Aparece em t e fica até 'end' (ou até o fim do ciclo)."""
    stops = [(f"0%,{pct(t, cyc)}", f"opacity:0;transform:translateX({dx}px)"),
             (f"{pct(t + .18, cyc)}" + ("" if end else ",100%"), "opacity:1;transform:none")]
    if end:
        stops[-1] = (f"{pct(t + .18, cyc)},{pct(end, cyc)}", "opacity:1;transform:none")
        stops.append((f"{pct(end + .35, cyc)},100%", "opacity:0;transform:none"))
    return kf(name, stops) + f".{name}{{animation:{name} {cyc}s linear infinite}}"


def visible_between(name, a, b, cyc):
    return kf(name, [(f"0%,{pct(a, cyc)}", "opacity:0"), (f"{pct(a + .05, cyc)},{pct(b, cyc)}", "opacity:1"),
                     (f"{pct(b + .05, cyc)},100%", "opacity:0")]) + \
        f".{name}{{opacity:0;animation:{name} {cyc}s linear infinite}}"


def odometer(x, y, value, size, delay, uid):
    """Número que gira como um odômetro até o valor final."""
    txt = f"{value:,}"
    dw, lh = size * 0.58, size * 1.05
    css, out, cx, col = [], [], x, 0
    digits = [ch for ch in txt if ch.isdigit()]
    out.append(f'<defs><clipPath id="od{uid}"><rect x="{x-4}" y="{y-size*0.8:.1f}" width="{len(txt)*dw+12:.0f}" height="{size*0.95:.1f}"/></clipPath></defs>')
    out.append(f'<g clip-path="url(#od{uid})" font-size="{size}" font-weight="800" fill="{C["text"]}" style="font-variant-numeric:tabular-nums">')
    for ch in txt:
        if not ch.isdigit():
            out.append(f'<text x="{cx:.1f}" y="{y}">{ch}</text>')
            cx += size * 0.28
            continue
        d_ = int(ch)
        k = 10 + d_ + (len(digits) - col) * 3
        name = f"r{uid}_{col}"
        col_txt = "".join(
            f'<text x="{cx:.1f}" y="{y - j*lh:.1f}">{(d_ - j) % 10}</text>' for j in range(k + 1))
        out.append(f'<g class="{name}">{col_txt}</g>')
        css.append(kf(name, [("from", f"transform:translateY({k*lh:.1f}px)"), ("to", "transform:none")]))
        css.append(f".{name}{{animation:{name} {1.6 + col*.25:.2f}s cubic-bezier(.15,.75,.1,1) {delay:.2f}s both}}")
        cx += dw
        col += 1
    out.append("</g>")
    return "".join(out), "".join(css)


def hero(data):
    W, H = 850, 330
    h = P["hero"]
    CYC = 11.0
    css = [SPIN_CSS]
    b = [frame(W, H, dots=True, spots=[(120, 40, 260, tech("Playwright")), (430, 330, 240, tech("TypeScript")),
                                       (820, 20, 220, tech("k6")), (700, 340, 200, C["accent"])])]
    # fundo de pontos se movendo devagar
    b[0] = b[0].replace(
        '<circle cx="2" cy="2" r="1.1"',
        '<animateTransform attributeName="patternTransform" type="translate" from="0 0" to="18 18" dur="7s" repeatCount="indefinite"/>'
        '<circle cx="2" cy="2" r="1.1"')
    b.append(
        f'<g class="in"><circle class="pulse" cx="{G+5}" cy="56" r="4.5" fill="{C["accent"]}"/>'
        f'<circle cx="{G+5}" cy="56" r="4.5" fill="none" stroke="{C["accent"]}" class="ring"/>'
        f'<text x="{G+18}" y="60.5" class="mono" font-size="12.5" letter-spacing="2.6" fill="{C["accent"]}">{esc(h["eyebrow"])}</text></g>'
    )
    css.append(".ring{transform-box:fill-box;transform-origin:50% 50%;animation:ring 2.4s ease-out infinite}"
               + kf("ring", [("0%", "transform:scale(1);opacity:.9"), ("100%", "transform:scale(3.2);opacity:0")]))
    b.append(
        f'<g class="in" style="{d(.12)}"><text x="{G-3}" y="140" font-size="{T["type-scale"]["display"]}" font-weight="800" '
        f'letter-spacing="-2.5" fill="{C["text"]}">{esc(h["first_name"])}</text></g>'
    )
    last_w = text_w(h["last_name"], T["type-scale"]["display"], bold=True) - 2.5 * len(h["last_name"])
    b.append(
        f'<g class="in" style="{d(.22)}"><text x="{G-3}" y="210" font-size="{T["type-scale"]["display"]}" font-weight="800" '
        f'letter-spacing="-2.5" fill="{C["text"]}">{esc(h["last_name"])}<tspan class="dot" fill="{C["accent"]}">.</tspan></text></g>'
    )
    css.append(".dot{animation:pulse 1.6s steps(1) infinite}")
    # sublinhado que se desenha embaixo do sobrenome
    stops = "".join(f'<stop offset="{k/(len(DATA)-1):.2f}" stop-color="{c}"/>' for k, c in enumerate(DATA))
    b.append(f'<defs><linearGradient id="ug" x1="0" x2="1">{stops}</linearGradient></defs>'
             f'<rect class="uline" x="{G}" y="222.5" width="{last_w:.0f}" height="3.5" rx="1.75" fill="url(#ug)"/>')
    css.append(".uline{transform-box:fill-box;transform-origin:0 50%;animation:grow 1s cubic-bezier(.6,0,.2,1) .7s both}")
    for i, line in enumerate(wrap(h["tagline"], 15.5, 360)):
        b.append(
            f'<g class="in" style="{d(.4 + i*.08)}"><text x="{G}" y="{256 + i*23}" font-size="15.5" '
            f'fill="{C["text-2"]}">{esc(line)}</text></g>'
        )
    x = G
    parts = []
    for item in h["meta"]:
        parts.append(f'<rect x="{x}" y="297" width="6" height="6" fill="{DATA[len(parts)//2 % len(DATA)]}"/>')
        parts.append(f'<text x="{x+13}" y="304" class="mono" font-size="11.5" letter-spacing=".6" fill="{C["muted-2"]}">{esc(item)}</text>')
        x += 13 + text_w(item, 11.5, mono=True) + 22
    b.append(f'<g class="in" style="{d(.6)}">{"".join(parts)}</g>')

    # terminal em loop: digita, roda cada teste (spinner -> check), barra, resumo, recomeça
    tx, ty, tw, th = 452, 36, 360, 258
    t = [f'<rect x="{tx}" y="{ty}" width="{tw}" height="{th}" rx="{R["panel"]}" fill="{C["ink"]}" stroke="{C["line"]}"/>']
    for i in range(3):
        t.append(f'<circle cx="{tx+22+i*14}" cy="{ty+21}" r="4.3" fill="none" stroke="{C["line-strong"]}" stroke-width="1.3"/>')
    t.append(meta(tx + tw - 20, ty + 25, h["spec_file"]))
    t.append(f'<line x1="{tx}" x2="{tx+tw}" y1="{ty+42}" y2="{ty+42}" stroke="{C["line"]}"/>')
    n = len(h["checks"])
    t_type0, t_type1, t_run, step = .5, 1.6, 1.9, .55
    t_done = t_run + (n - 1) * step + .45
    t_end = 10.1
    # status no título: RUNNING / PASSED
    st_x = tx + 74
    t.append(f'<text class="st1" x="{st_x}" y="{ty+25}" font-size="10" letter-spacing="1.5" fill="{C["accent"]}" '
             f'style="font-family:{F["mono"]}">● RUNNING</text>')
    t.append(f'<text class="st2" x="{st_x}" y="{ty+25}" font-size="10" letter-spacing="1.5" fill="{C["muted"]}" '
             f'style="font-family:{F["mono"]}">✓ PASSED</text>')
    css.append(visible_between("st1", t_type0, t_done, CYC))
    css.append(kf("st2", [(f"0%,{pct(t_done, CYC)}", "opacity:0"), (f"{pct(t_done+.1, CYC)},100%", "opacity:1")])
               + f".st2{{animation:st2 {CYC}s linear infinite}}")
    dyn = []
    cmd_y = ty + 72
    cmd_w = text_w(h["command"], 12.5, mono=True)
    dyn.append(
        f'<defs><clipPath id="type"><rect class="type" x="{tx+36}" y="{cmd_y-14}" height="20" width="{cmd_w+6:.0f}"/></clipPath></defs>'
        f'<text x="{tx+20}" y="{cmd_y}" class="mono" font-size="12.5" fill="{C["accent"]}">$</text>'
        f'<text x="{tx+36}" y="{cmd_y}" class="mono" font-size="12.5" fill="{C["text"]}" clip-path="url(#type)">{esc(h["command"])}</text>'
    )
    css.append(kf("type", [(f"0%,{pct(t_type0, CYC)}", f"transform:scaleX(0);animation-timing-function:steps({len(h['command'])},end)"),
                           (f"{pct(t_type1, CYC)},100%", "transform:scaleX(1)")])
               + f".type{{transform-box:fill-box;transform-origin:0 50%;animation:type {CYC}s linear infinite}}")
    total = 0.0
    for i, (name, secs, tname) in enumerate(h["checks"]):
        col = tech(tname)
        head, _, tail = name.partition(" · ")
        y = cmd_y + 32 + i * 24
        total += float(secs.rstrip("s"))
        ts = t_run + i * step
        ta = ts + .45
        dyn.append(
            f'<g class="rn{i}"><text x="{tx+44}" y="{y}" class="mono" font-size="12" fill="{C["text"]}">'
            f'<tspan fill="{col}" font-weight="700">{esc(head)}</tspan>{" · " + esc(tail) if tail else ""}</text></g>'
            + spinner(tx + 27, y - 4.5, f"sp{i}", color=col)
            + f'<g class="ok{i}">{check_icon(tx+27, y-4.5, 7.5, fill=col)}'
            f'<text x="{tx+tw-20}" y="{y}" class="mono" font-size="11" fill="{C["muted"]}" text-anchor="end">{secs}</text></g>'
        )
        css.append(show_until_end(f"rn{i}", ts, CYC))
        css.append(visible_between(f"sp{i}", ts, ta, CYC))
        css.append(show_until_end(f"ok{i}", ta, CYC, dx=0))
    bar_y = ty + th - 42
    t.append(f'<rect x="{tx+20}" y="{bar_y}" width="{tw-40}" height="3" rx="1.5" fill="{C["line"]}"/>')
    cstops = "".join(f'<stop offset="{k/(n-1):.2f}" stop-color="{tech(c[2])}"/>' for k, c in enumerate(h["checks"]))
    dyn.append(f'<defs><linearGradient id="pg" x1="0" x2="1">{cstops}</linearGradient></defs>'
               f'<rect class="bar" x="{tx+20}" y="{bar_y}" width="{tw-40}" height="3" rx="1.5" fill="url(#pg)"/>')
    css.append(kf("bar", [(f"0%,{pct(t_run, CYC)}", "transform:scaleX(0)"), (f"{pct(t_done, CYC)},100%", "transform:scaleX(1)")])
               + f".bar{{transform-box:fill-box;transform-origin:0 50%;animation:bar {CYC}s linear infinite}}")
    dyn.append(
        f'<g class="sum"><text x="{tx+20}" y="{ty+th-18}" class="mono" font-size="12.5" font-weight="700" fill="{C["accent"]}">{n} passed'
        f'<tspan font-weight="400" fill="{C["muted"]}">  0 failed · 0 flaky · {total:.1f}s</tspan></text></g>'
    )
    css.append(show_until_end("sum", t_done + .2, CYC))
    t.append(f'<g class="tend">{"".join(dyn)}</g>')
    css.append(kf("tend", [(f"0%,{pct(t_end, CYC)}", "opacity:1"), (f"{pct(t_end+.5, CYC)},100%", "opacity:0")])
               + f".tend{{animation:tend {CYC}s linear infinite}}")
    t.append(f'<rect class="blink" x="{tx+tw-30}" y="{ty+th-29}" width="8" height="14" fill="{C["text"]}"/>')
    b.append("".join(t))
    desc = f'{h["first_name"]} {h["last_name"]} — {h["eyebrow"]}. {h["tagline"]}'
    return svg(W, H, "".join(b), f'{h["first_name"]} {h["last_name"]}', desc, "".join(css))


def about(data):
    W = 850
    a = P["about"]
    col = 430
    lines = wrap(a["bio"], 15, col)
    y0 = 98
    H = max(y0 + len(lines) * 25, y0 + len(a["focus"]) * 30) + 76
    b = [frame(W, H), label(G, 54, "01", "ABOUT"), meta(W - G, 54, "README.md")]
    css = [".chk{stroke-dasharray:1;animation:draw .5s ease-out both}" + kf("draw", [("from", "stroke-dashoffset:1"), ("to", "stroke-dashoffset:0")]),
           ".box{transform-box:fill-box;transform-origin:50% 50%;animation:pop .45s cubic-bezier(.3,1.6,.5,1) both}"
           + kf("pop", [("from", "transform:scale(.4);opacity:0"), ("to", "transform:none;opacity:1")])]
    # barra vertical que "lê" a bio
    vstops = "".join(f'<stop offset="{k/(len(DATA)-1):.2f}" stop-color="{c}"/>' for k, c in enumerate(DATA))
    b.append(f'<defs><linearGradient id="vg" x1="0" x2="0" y1="0" y2="1">{vstops}</linearGradient></defs>'
             f'<rect class="grow2" x="{G-16}" y="{y0-16}" width="3" height="{len(lines)*25+2}" rx="1.5" fill="url(#vg)"/>')
    css.append(".grow2{transform-box:fill-box;transform-origin:50% 0;animation:growy 1.6s cubic-bezier(.6,0,.2,1) .2s both}"
               + kf("growy", [("from", "transform:scaleY(0)"), ("to", "transform:none")]))
    for i, line in enumerate(lines):
        b.append(
            f'<g class="in" style="{d(.15 + i*.12)}"><text x="{G}" y="{y0 + i*25}" font-size="15" fill="{C["text"]}">{esc(line)}</text></g>'
        )
    fx = 520
    b.append(f'<line x1="{fx-28}" x2="{fx-28}" y1="{y0-16}" y2="{y0 + len(a["focus"])*30 - 18}" stroke="{C["line"]}"/>')
    b.append(meta(fx, y0 - 2, "FOCUS AREAS", anchor="start"))
    for i, f in enumerate(a["focus"]):
        y = y0 + 26 + i * 30
        dl = .5 + i * .22
        b.append(
            f'<rect class="box" style="{d(dl)}" x="{fx}" y="{y-12}" width="15" height="15" rx="4" fill="none" stroke="{DATA[i % len(DATA)]}" stroke-width="1.3"/>'
            f'<path class="chk" style="{d(dl+.2)}" pathLength="1" d="M{fx+3.5} {y-4.5}l3 3 5-5.5" fill="none" stroke="{DATA[i % len(DATA)]}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<g class="in" style="{d(dl+.1)}"><text x="{fx+26}" y="{y}" font-size="14" fill="{C["text-2"]}">{esc(f)}</text></g>'
        )
    qy = H - 34
    b.append(f'<line class="grow" style="{d(1.6)}" x1="{G}" x2="{W-G}" y1="{qy-30}" y2="{qy-30}" stroke="{C["line"]}" stroke-dasharray="2 5"/>')
    qw = text_w(a["quote"], 15.5) + 24
    b.append(f'<defs><clipPath id="q"><rect class="qtype" x="{G}" y="{qy-20}" width="{qw + 220:.0f}" height="30"/></clipPath></defs>')
    css.append(f".qtype{{transform-box:fill-box;transform-origin:0 50%;animation:grow 2.2s steps({len(a['quote'])}) 1.9s both}}")
    b.append(
        f'<g clip-path="url(#q)"><text x="{G}" y="{qy}" class="serif" font-size="15.5" fill="{C["muted-2"]}">“{esc(a["quote"])}”'
        f'<tspan class="mono" font-style="normal" font-size="11" fill="{C["muted"]}" dx="12">— {esc(a["quote_author"]).upper()}</tspan></text></g>'
    )
    return svg(W, H, "".join(b), "About", a["bio"] + " Focus: " + "; ".join(a["focus"]), "".join(css))


def smooth_path(pts):
    out = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0 = pts[max(i - 1, 0)]; p1 = pts[i]; p2 = pts[i + 1]; p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        lo, hi = min(p1[1], p2[1]), max(p1[1], p2[1])
        c1 = (c1[0], min(max(c1[1], lo), hi)); c2 = (c2[0], min(max(c2[1], lo), hi))
        out += f"C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return out


def stats(data):
    W, H = 850, 432
    css = []
    b = [frame(W, H, spots=[(40, 120, 230, DATA[0]), (850, 430, 260, DATA[2])]), label(G, 54, "02", "TELEMETRY")]
    b.append(f'<circle class="pulse" cx="{W-G-len("LIVE · SYNCED " + data["synced"])*(11*0.61+1)-12:.0f}" cy="50" r="3.5" fill="{C["accent"]}"/>')
    b.append(meta(W - G, 54, f"LIVE · SYNCED {data['synced']}"))
    metrics = [
        (data["repos"], "PUBLIC REPOS"),
        (data["contributions"], "CONTRIBUTIONS · 12 MO"),
        (data["prs"], "PULL REQUESTS"),
        (data["followers"], "FOLLOWERS"),
    ]
    cw = (W - 2 * G) / len(metrics)
    for i, (v, lab) in enumerate(metrics):
        x = G + i * cw
        if i:
            b.append(f'<line x1="{x-24:.0f}" x2="{x-24:.0f}" y1="92" y2="160" stroke="{C["line"]}"/>')
        b.append(f'<rect class="grow" style="{d(.2 + i*.15)}" x="{x:.0f}" y="84" width="26" height="4" rx="2" fill="{DATA[i]}"/>')
        num, ncss = odometer(x, 136, v, T["type-scale"]["metric"], .2 + i * .15, i)
        b.append(num)
        css.append(ncss)
        b.append(f'<g class="in" style="{d(.3 + i*.15)}"><text x="{x:.0f}" y="160" class="mono" font-size="10.5" letter-spacing="1.4" fill="{DATA[i]}">{lab}</text></g>')
    b.append(f'<line x1="{G}" x2="{W-G}" y1="192" y2="192" stroke="{C["line"]}" stroke-dasharray="2 5"/>')

    # --- gráfico de contribuições (52 semanas): linha que se desenha + ponto que percorre
    weeks = data.get("weeks") or []
    cx0, cx1, cy0, cy1 = G, 492, 252, 376
    b.append(meta(G, 228, "CONTRIBUTIONS · WEEKLY", anchor="start"))
    if len(weeks) > 1:
        vmax = max(v for _, v in weeks) or 1
        pts = [(cx0 + i * (cx1 - cx0) / (len(weeks) - 1), cy1 - v / vmax * (cy1 - cy0)) for i, (_, v) in enumerate(weeks)]
        line = smooth_path(pts)
        for k in range(3):
            gy = cy1 - k * (cy1 - cy0) / 2
            b.append(f'<line x1="{cx0}" x2="{cx1}" y1="{gy:.0f}" y2="{gy:.0f}" stroke="{C["line"]}" stroke-dasharray="{"0" if k == 0 else "2 5"}"/>')
        b.append(
            '<defs><linearGradient id="hg" x1="0" x2="1">'
            + "".join(f'<stop offset="{k/(len(DATA)-1):.2f}" stop-color="{c}"/>' for k, c in enumerate(DATA)) + '</linearGradient>'
            '<linearGradient id="vfade" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".38"/>'
            '<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<mask id="am"><rect x="{cx0}" y="{cy0-10}" width="{cx1-cx0}" height="{cy1-cy0+10}" fill="url(#vfade)"/></mask>'
            f'<clipPath id="reveal"><rect class="reveal" x="{cx0}" y="{cy0-30}" width="{cx1-cx0+8}" height="{cy1-cy0+32}"/></clipPath></defs>'
        )
        css.append(".reveal{transform-box:fill-box;transform-origin:0 50%;animation:grow 2.2s cubic-bezier(.5,0,.3,1) .6s both}")
        b.append(f'<g clip-path="url(#reveal)"><path d="{line}L{cx1} {cy1}L{cx0} {cy1}Z" fill="url(#hg)" mask="url(#am)"/>'
                 f'<path id="cline" d="{line}" fill="none" stroke="url(#hg)" stroke-width="2.4" stroke-linejoin="round"/></g>')
        # ponto que corre pela linha (SMIL), com rastro
        b.append(
            f'<g opacity="0"><set attributeName="opacity" to="1" begin="2.9s" fill="freeze"/>'
            f'<circle r="9" fill="{C["accent"]}" opacity=".22"><animateMotion dur="7s" begin="2.9s" repeatCount="indefinite" path="{line}"/></circle>'
            f'<circle r="4" fill="{C["text"]}" stroke="{C["accent"]}" stroke-width="2"><animateMotion dur="7s" begin="2.9s" repeatCount="indefinite" path="{line}"/></circle></g>'
        )
        im = max(range(len(weeks)), key=lambda i: weeks[i][1])
        px, py = pts[im]
        near = px > cx1 - 60
        lx, ly_, anchor = (px - 10, py + 4, "end") if near else (px, py - 12, "middle")
        b.append(
            f'<g class="pk"><circle cx="{px:.1f}" cy="{py:.1f}" r="4.5" fill="{C["accent"]}"/>'
            f'<text x="{lx:.1f}" y="{ly_:.1f}" class="mono" font-size="10.5" fill="{C["text"]}" text-anchor="{anchor}">PEAK {weeks[im][1]}</text></g>'
        )
        css.append(".pk{transform-box:fill-box;transform-origin:50% 100%;animation:pop .5s cubic-bezier(.3,1.6,.5,1) 2.7s both}"
                   + kf("pop", [("from", "transform:scale(.3);opacity:0"), ("to", "transform:none;opacity:1")]))
        last_m = None
        for i, (dt, _) in enumerate(weeks):
            m = int(dt[5:7])
            if m != last_m and i < len(weeks) - 2:
                if last_m is not None and m % 2 == 1:
                    b.append(f'<text x="{pts[i][0]:.0f}" y="398" class="mono" font-size="10" fill="{C["muted"]}" text-anchor="middle">{MONTHS[m-1].upper()}</text>')
                last_m = m
        b.append(meta(cx1, 228, f"{sum(v for _, v in weeks)} IN 12 MONTHS"))

    # --- donut de linguagens, destacando uma linguagem por vez em loop
    counts = {}
    for info in data["repo_info"].values():
        lang = info.get("language")
        if lang and lang not in P["languages_exclude"]:
            counts[lang] = counts.get(lang, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: -kv[1])
    top = ranked[:5]
    rest = sum(v for _, v in ranked[5:])
    if rest:
        top.append(("Other", rest))
    total = sum(v for _, v in top) or 1
    pal = [tech(l, DATA[k % len(DATA)]) if l != "Other" else C["muted"] for k, (l, _) in enumerate(top)]
    vx = 524
    b.append(f'<line x1="{vx}" x2="{vx}" y1="212" y2="404" stroke="{C["line"]}"/>')
    b.append(meta(vx + 30, 228, "LANGUAGES · BY REPO", anchor="start"))
    dcx, dcy, r = 596, 318, 50
    SLOT = 2.0
    LCYC = SLOT * len(top)
    start = 0.0
    b.append(f'<circle cx="{dcx}" cy="{dcy}" r="{r}" fill="none" stroke="{C["line"]}" stroke-width="14"/>')
    for i, (lang, v) in enumerate(top):
        frac = 100 * v / total
        seg = max(frac - 0.8, 0.4)
        a0, a1 = i * SLOT, (i + 1) * SLOT
        on = (f"{pct(a0 + .05, LCYC)},{pct(a1 - .05, LCYC)}" if i else f"0%,{pct(a1 - .05, LCYC)}")
        off = [(f"{pct(a1, LCYC)},100%" if i else f"{pct(a1, LCYC)},100%", None)]
        if i:
            off.insert(0, (f"0%,{pct(a0, LCYC)}", None))
        # segmento: desenha em sequência (uma vez) e "engrossa" quando é a vez dele (loop)
        dname, hname = f"dd{i}", f"hl{i}"
        css.append(kf(dname, [("from", f"stroke-dasharray:0 100"), ("to", f"stroke-dasharray:{seg:.2f} {100-seg:.2f}")]))
        hstops = [(p, "stroke-width:14") for p, _ in off] + [(on, "stroke-width:22")]
        css.append(kf(hname, hstops))
        delay_draw = .6 + start / 100 * 1.4
        css.append(f".{dname}{{animation:{dname} .7s ease-out {delay_draw:.2f}s both,{hname} {LCYC}s linear 2.4s infinite}}")
        b.append(
            f'<circle class="{dname}" cx="{dcx}" cy="{dcy}" r="{r}" fill="none" stroke="{pal[i % len(pal)]}" stroke-width="14" '
            f'pathLength="100" stroke-dasharray="{seg:.2f} {100-seg:.2f}" stroke-dashoffset="{-start:.2f}" transform="rotate(-90 {dcx} {dcy})"/>'
        )
        # rótulo central e legenda sincronizados
        cname, lname = f"cc{i}", f"lg{i}"
        cstops = [(p, "opacity:0") for p, _ in off] + [(on, "opacity:1")]
        css.append(kf(cname, cstops) + f".{cname}{{{'' if i == 0 else 'opacity:0;'}animation:{cname} {LCYC}s linear 2.4s infinite}}")
        lstops = [(p, "opacity:.45") for p, _ in off] + [(on, "opacity:1")]
        css.append(kf(lname, lstops) + f".{lname}{{animation:{lname} {LCYC}s linear 2.4s infinite}}")
        short = lang if len(lang) <= 12 else lang[:11] + "…"
        b.append(
            f'<g class="{cname}"><text x="{dcx}" y="{dcy+4}" font-size="22" font-weight="800" fill="{C["text"]}" text-anchor="middle">{frac:.0f}%</text>'
            f'<text x="{dcx}" y="{dcy+20}" font-size="10.5" fill="{C["muted-2"]}" text-anchor="middle">{esc(short)}</text></g>'
        )
        ly = 262 + i * 23
        b.append(
            f'<g class="{lname}"><g class="in" style="{d(1.0 + i*.08)}"><circle cx="674" cy="{ly-4}" r="4" fill="{pal[i % len(pal)]}"/>'
            f'<text x="686" y="{ly}" font-size="12.5" fill="{C["text"]}">{esc(lang)}</text>'
            f'<text x="{W-G}" y="{ly}" class="mono" font-size="11" fill="{C["muted"]}" text-anchor="end">{frac:.0f}%</text></g></g>'
        )
        start += frac
    desc = ", ".join(f"{lab.lower()}: {v}" for v, lab in metrics) + ". Languages: " + ", ".join(
        f"{l} {100*v/total:.0f}%" for l, v in top)
    return svg(W, H, "".join(b), "GitHub telemetry", desc, "".join(css))


def stack(data):
    W = 850
    px0, px1, ph, gap, lgap = 218, W - G, 30, 8, 10
    rows, y = [], 92
    for grp in P["stack"]:
        pills, x, line = [], px0, 0
        for item in grp["items"]:
            core = item in grp["core"]
            w = text_w(item, 13, bold=core) + (30 if core else 40)
            if x + w > px1:
                x, line = px0, line + 1
            pills.append((item, core, x, y + line * (ph + lgap), w))
            x += w + gap
        rh = (line + 1) * (ph + lgap) - lgap
        rows.append((grp["group"], y, rh, pills))
        y += rh + 22
    H = y + 30
    CYC = 9.0
    css = [SPIN_CSS, ".pop{transform-box:fill-box;transform-origin:50% 50%;animation:pop .5s cubic-bezier(.3,1.5,.5,1) both}"
           + kf("pop", [("from", "transform:scale(.7);opacity:0"), ("to", "transform:none;opacity:1")])]
    n_tools = sum(len(g["items"]) for g in P["stack"])
    b = [frame(W, H), label(G, 54, "03", "TOOLKIT")]
    b.append(
        f'<g><rect x="{W-G-262}" y="44" width="11" height="11" rx="3" fill="{C["accent"]}"/>'
        f'{meta(W-G-245, 54, "DAILY DRIVER", anchor="start")}'
        f'<rect x="{W-G-132}" y="44" width="11" height="11" rx="3" fill="none" stroke="{C["line-strong"]}"/>'
        f'{meta(W-G-115, 54, "IN THE KIT", anchor="start")}</g>'
    )
    # linha de varredura (scanner) que passa pelas linhas e "aprova" cada grupo
    y_top = rows[0][1] - 10
    y_bot = rows[-1][1] + rows[-1][2] + 10
    span = y_bot - y_top
    t0, t1 = .3, 6.3
    b.append(
        '<defs><linearGradient id="scan" x1="0" x2="0" y1="0" y2="1">'
        f'<stop offset="0" stop-color="{C["accent"]}" stop-opacity="0"/><stop offset=".5" stop-color="{C["accent"]}" stop-opacity=".12"/>'
        f'<stop offset="1" stop-color="{C["accent"]}" stop-opacity="0"/></linearGradient></defs>'
        f'<g class="scan"><rect x="{G-16}" y="{y_top-24}" width="{W-2*G+32}" height="48" fill="url(#scan)"/>'
        f'<line x1="{G-16}" x2="{W-G+16}" y1="{y_top}" y2="{y_top}" stroke="{C["accent"]}" stroke-opacity=".55"/></g>'
    )
    css.append(kf("scan", [("0%", "transform:translateY(0);opacity:0"), (pct(t0, CYC), "transform:translateY(0);opacity:1"),
                           (pct(t1, CYC), f"transform:translateY({span}px);opacity:1"),
                           (f"{pct(t1 + .4, CYC)},100%", f"transform:translateY({span}px);opacity:0")])
               + f".scan{{opacity:0;animation:scan {CYC}s linear infinite}}")
    k = 0
    for ri, (name, ry, rh, pills) in enumerate(rows):
        if ri:
            b.append(f'<line x1="{G}" x2="{W-G}" y1="{ry-11}" y2="{ry-11}" stroke="{C["line"]}" stroke-dasharray="2 5"/>')
        tc_ = t0 + ((ry + rh / 2) - y_top) / span * (t1 - t0)
        iy = ry + 15
        gcol = tech(pills[0][0], DATA[ri % len(DATA)])
        b.append(spinner(G + 7, iy, f"ssp{ri}", r=6, color=gcol))
        b.append(f'<g class="sok{ri}">{check_icon(G + 7, iy, 7, fill=gcol)}</g>')
        css.append(visible_between(f"ssp{ri}", tc_ - .45, tc_, CYC))
        css.append(kf(f"sok{ri}", [(f"0%,{pct(tc_, CYC)}", "opacity:0"), (f"{pct(tc_ + .1, CYC)},{pct(8.3, CYC)}", "opacity:1"),
                                   (f"{pct(8.7, CYC)},100%", "opacity:0")]) + f".sok{ri}{{animation:sok{ri} {CYC}s linear infinite}}")
        b.append(
            f'<g class="in" style="{d(.05 + ri*.05)}"><text x="{G+24}" y="{ry+19}" class="mono" font-size="11" letter-spacing="1.6" fill="{gcol}">'
            f'{esc(name.upper())}</text></g>'
        )
        # pílulas "daily driver" acendem quando o scanner passa
        for item, core, x, py, w in pills:
            tcol = tech(item, gcol)
            fill = tcol if core else C["surface-2"]
            stroke = tcol
            tc = C["ink"] if core else C["text"]
            fw = "650" if core else "400"
            glow = ""
            if core:
                gname = f"gl{k}"
                css.append(kf(gname, [(f"0%,{pct(tc_, CYC)}", "opacity:0;transform:scale(1)"), (pct(tc_ + .08, CYC), "opacity:.6;transform:scale(1)"),
                                      (f"{pct(tc_ + .9, CYC)},100%", "opacity:0;transform:scale(1.25,1.6)")])
                           + f".{gname}{{opacity:0;transform-box:fill-box;transform-origin:50% 50%;animation:{gname} {CYC}s ease-out infinite}}")
                glow = f'<rect class="{gname}" x="{x:.1f}" y="{py}" width="{w:.1f}" height="{ph}" rx="{R["pill"]+1}" fill="none" stroke="{tcol}" stroke-width="1.5"/>'
            dot = "" if core else f'<circle cx="{x+13:.1f}" cy="{py+ph/2}" r="3.2" fill="{tcol}"/>'
            b.append(
                f'<g class="pop" style="{d(.15 + k*.035)}">{glow}<rect x="{x:.1f}" y="{py}" width="{w:.1f}" height="{ph}" rx="{R["pill"]+1}" '
                f'fill="{fill}" stroke="{stroke}" stroke-width="1.2" stroke-opacity="{1 if core else .5}"/>{dot}'
                f'<text x="{x + w/2 + (0 if core else 5):.1f}" y="{py+19.5}" font-size="13" font-weight="{fw}" fill="{tc}" text-anchor="middle">{esc(item)}</text></g>'
            )
            k += 1
    desc = "; ".join(f'{g["group"]}: {", ".join(g["items"])}' for g in P["stack"])
    return svg(W, H, "".join(b), f"Toolkit — {n_tools} tools", desc, "".join(css))


def section(num, name, right):
    W, H = 850, 76
    lw = text_w(f"{num} — {name}", T["type-scale"]["label"], mono=True) + len(f"{num} — {name}") * 2.2
    x1, x2 = G + lw + 18, W - G - text_w(right, 11, mono=True) - len(right) - 18
    b = [frame(W, H, spots=[(W, 38, 200, sec_color(num))]), label(G, 44, num, name), meta(W - G, 44, right)]
    b.append(f'<line class="grow" style="{d(.2)}" x1="{x1:.0f}" x2="{x2:.0f}" y1="40" y2="40" stroke="{C["line-strong"]}" stroke-dasharray="2 5"/>')
    b.append(f'<circle class="run" cx="{x1:.0f}" cy="40" r="3.5" fill="{sec_color(num)}"/>')
    css = (kf("run", [("0%", "transform:translateX(0);opacity:0"), ("10%", "opacity:1"), ("85%", "opacity:1"),
                      ("100%", f"transform:translateX({x2-x1:.0f}px);opacity:0")])
           + ".run{opacity:0;animation:run 3.6s cubic-bezier(.5,0,.5,1) 1s infinite}")
    return svg(W, H, "".join(b), name.title(), right, css)


def project_card(i, p, data):
    W, H = 420, 196
    if len(wrap(p["description"], 13.5, W - 52)) > 2:
        print(f"aviso: descrição de {p['repo']} passa de 2 linhas e foi cortada")
    info = data["repo_info"].get(p["repo"], {})
    lang = info.get("language") or p.get("language") or "—"
    acc = tech(p.get("accent") or (p.get("tags") or ["?"])[0], C["accent"])
    b = [frame(W, H, rx=18, spots=[(W - 10, 10, 190, acc)])]
    # luz que percorre a borda do card (fora de fase entre os cards)
    b.append(f'<rect class="trace" x=".5" y=".5" width="{W-1}" height="{H-1}" rx="18" fill="none" stroke="{acc}" '
             f'stroke-width="1.8" stroke-linecap="round" pathLength="100" stroke-dasharray="10 90"/>')
    css = (kf("trace", [("from", "stroke-dashoffset:100"), ("to", "stroke-dashoffset:0")])
           + f".trace{{animation:trace 9s linear {-i*1.5:.1f}s infinite}}"
           + ".tl{transform-box:fill-box;transform-origin:0 50%;animation:grow .9s cubic-bezier(.6,0,.2,1) .35s both}"
           + ".nud{animation:nud 2.4s ease-in-out infinite}"
           + kf("nud", [("0%,60%,100%", "transform:none"), ("75%", "transform:translate(3px,-3px)")]))
    b.append(f'<text x="26" y="42" class="mono" font-size="12" font-weight="700" letter-spacing="1.5" fill="{acc}">{i:02d}</text>')
    b.append(f'<circle class="pulse" cx="{W-26-len(lang)*11*0.66-10:.0f}" cy="38" r="4" fill="{tech(lang)}"/>')
    b.append(meta(W - 26, 42, lang, color=tech(lang)))
    tw_ = text_w(p["title"], T["type-scale"]["title"], bold=True) - .4 * len(p["title"])
    b.append(
        f'<g class="in" style="{d(.05)}"><text x="26" y="80" font-size="{T["type-scale"]["title"]}" font-weight="750" '
        f'letter-spacing="-.4" fill="{C["text"]}">{esc(p["title"])}</text></g>'
        f'<rect class="tl" x="26" y="88" width="{min(tw_, 40):.0f}" height="2.5" rx="1" fill="{acc}"/>'
    )
    for j, line in enumerate(wrap(p["description"], 13.5, W - 52)[:2]):
        b.append(
            f'<g class="in" style="{d(.2 + j*.08)}"><text x="26" y="{116 + j*20}" font-size="13.5" fill="{C["text-2"]}">{esc(line)}</text></g>'
        )
    b.append(f'<line x1="26" x2="{W-26}" y1="{H-46}" y2="{H-46}" stroke="{C["line"]}"/>')
    x = 26
    for ti, tag in enumerate(p.get("tags", [])):
        w = text_w(tag, 10.5, mono=True) + 16
        b.append(
            f'<g class="in" style="{d(.4 + ti*.1)}"><rect x="{x:.0f}" y="{H-34}" width="{w:.0f}" height="20" rx="6" fill="{C["surface-2"]}" stroke="{tech(tag)}" stroke-opacity=".55"/>'
            f'<text x="{x + w/2:.0f}" y="{H-20}" class="mono" font-size="10.5" fill="{tech(tag, C["muted-2"])}" text-anchor="middle">{esc(tag)}</text></g>'
        )
        x += w + 6
    right = []
    if info.get("stars"):
        right.append(f"★ {info['stars']}")
    if info.get("pushed"):
        right.append(month(info["pushed"]))
    elif p.get("link"):
        right.append("LIVE APP")
    b.append(
        f'<text x="{W-44}" y="{H-20}" class="mono" font-size="11" fill="{C["muted"]}" text-anchor="end">{esc("  ·  ".join(right))}</text>'
        f'<text class="nud" x="{W-26}" y="{H-19}" font-size="14" fill="{acc}" text-anchor="end">↗</text>'
    )
    return svg(W, H, "".join(b), p["title"], p["description"], css)


ICONS = {
    "email": '<rect x="-9" y="-6.5" width="18" height="13" rx="2.5"/><path d="M-8.5-5.5 0 1l8.5-6.5"/>',
    "linkedin": '<rect x="-8.5" y="-8.5" width="17" height="17" rx="3.5"/><path d="M-4.5-1v5.5M-4.5-4.4v.1M-1 4.5V-1m0 2.6c0-1.6 1-2.6 2.5-2.6S4 0 4 1.6v2.9"/>',
    "whatsapp": '<path d="M-7.4 7.6l1.2-3.6A8.2 8.2 0 1 1-3.3 6.9z"/><path d="M-3.2-3.4c.2 3 3 5.9 6 6.2l1.3-1.6-2-1-1 .9c-1-.5-2.2-1.6-2.6-2.6l.9-1-1-2z" stroke-width="1.2"/>',
    "web": '<circle r="8.5"/><path d="M-8.5 0h17M0-8.5c-3 3-3 14 0 17m0-17c3 3 3 14 0 17"/>',
}


def button(c, i=0):
    W, H = 200, 56
    bc = tech(c["kind"], C["accent"])
    b = [frame(W, H, rx=14)]
    b.append(f'<rect class="shine" x="-60" y="1" width="50" height="{H-2}" fill="url(#sh)"/>')
    b.append(
        f'<g transform="translate(30 28)"><g class="bob" fill="none" stroke="{bc}" stroke-width="1.6" '
        f'stroke-linecap="round" stroke-linejoin="round">{ICONS[c["kind"]]}</g></g>'
    )
    b.append(f'<text x="52" y="33" font-size="15" font-weight="600" fill="{C["text"]}">{esc(c["label"])}</text>')
    b.append(f'<text class="nud" x="{W-24}" y="34" font-size="15" fill="{bc}" text-anchor="end">↗</text>')
    b.append(f'<rect x="14" y="{H-3}" width="{W-28}" height="2" rx="1" fill="{bc}" opacity=".7"/>')
    defs = ('<defs><linearGradient id="sh" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            '<stop offset=".5" stop-color="#fff" stop-opacity=".09"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<clipPath id="bc"><rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="14"/></clipPath></defs>')
    body = defs + b[0] + f'<g clip-path="url(#bc)">{b[1]}</g>' + "".join(b[2:])
    css = (kf("shine", [("0%", "transform:translateX(0)"), ("35%,100%", f"transform:translateX({W+80}px)")])
           + f".shine{{animation:shine 4.5s ease-in-out {i*.4:.1f}s infinite}}"
           + kf("bob", [("0%,70%,100%", "transform:none"), ("80%", "transform:translateY(-3px) rotate(-8deg)"), ("90%", "transform:translateY(1px) rotate(4deg)")])
           + f".bob{{transform-box:fill-box;transform-origin:50% 50%;animation:bob 3s ease-in-out {i*.4:.1f}s infinite}}"
           + ".nud{animation:nud 2.4s ease-in-out infinite}"
           + kf("nud", [("0%,60%,100%", "transform:none"), ("75%", "transform:translate(3px,-3px)")]))
    return svg(W, H, body, c["label"], c["label"], css)


# ---------------------------------------------------------------- build
def main():
    data = fetch()
    OUT.mkdir(exist_ok=True)
    files = {
        "hero.svg": hero(data),
        "about.svg": about(data),
        "stats.svg": stats(data),
        "stack.svg": stack(data),
        "section-projects.svg": section("04", "SELECTED WORK", f"{len(P['projects'])} REPOS · CLICK TO OPEN"),
        "section-connect.svg": section("05", "CONNECT", "LET'S TALK QUALITY"),
    }
    for i, p in enumerate(P["projects"], 1):
        files[f"project-{i}.svg"] = project_card(i, p, data)
    for i, c in enumerate(P["contact"]):
        files[f"btn-{c['kind']}.svg"] = button(c, i)
    for name, content in files.items():
        (OUT / name).write_text(content, encoding="utf-8")
    write_readme(data)
    print(json.dumps({"svgs": len(files), "synced": data["synced"]}))


def write_readme(data):
    u = P["username"]
    base = "./assets"
    proj = []
    for i, p in enumerate(P["projects"], 1):
        url = p.get("link") or data["repo_info"].get(p["repo"], {}).get("url") or f"https://github.com/{u}/{p['repo']}"
        proj.append(f'<a href="{url}"><img src="{base}/project-{i}.svg" width="49%" alt="{esc(p["title"])}: {esc(p["description"])}"/></a>')
    rows = "\n".join(" ".join(proj[k:k + 2]) for k in range(0, len(proj), 2))
    btns = " ".join(
        f'<a href="{esc(c["href"])}"><img src="{base}/btn-{c["kind"]}.svg" width="24%" alt="{esc(c["label"])}"/></a>'
        for c in P["contact"]
    )
    a = P["about"]
    readme = f"""<!-- Gerado por generator/build.py — edite profile.json e design/tokens.json, não este arquivo. -->
<p align="center"><img src="{base}/hero.svg" width="100%" alt="{esc(P['hero']['first_name'])} {esc(P['hero']['last_name'])} — {esc(P['hero']['eyebrow'])}"/></p>

<p align="center"><img src="{base}/about.svg" width="100%" alt="About: {esc(a['bio'])}"/></p>

<p align="center"><img src="{base}/stats.svg" width="100%" alt="GitHub stats and languages"/></p>

<p align="center"><img src="{base}/stack.svg" width="100%" alt="Toolkit: {esc('; '.join(g['group'] + ': ' + ', '.join(g['items']) for g in P['stack']))}"/></p>

<p align="center"><img src="{base}/section-projects.svg" width="100%" alt="Selected work"/></p>

<p align="center">
{rows}
</p>

<p align="center"><img src="{base}/section-connect.svg" width="100%" alt="Connect"/></p>

<p align="center">
{btns}
</p>
"""
    (ROOT / "README.md").write_text(readme, encoding="utf-8")


if __name__ == "__main__":
    main()
