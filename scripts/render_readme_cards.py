#!/usr/bin/env python3
"""
Render the profile README's cards as animated SVGs into cards/.

Card design adapted from Avi Vashishta's profile README (github.com/AVIVASHISHTA29):
paper, ink and one colour per tile (blue, red, yellow); Instrument Serif, Geist,
Geist Mono.

Every card is a standalone SVG shown through <img>, so it can only use what GitHub
allows there: inline CSS animations, SMIL and fonts embedded as data URIs (no JS,
no external requests). Fonts are subset WOFFs in fonts/ (SIL OFL).

Live numbers (activity, heatmap) come from data/contributions.json
(fetch_contributions.py). The tile numbers are set by hand below from Emil's CV.

Run by .github/workflows/update-profile-art.yml after fetch_contributions.py.

    python scripts/render_readme_cards.py            # everything (needs network for repo stars)
    python scripts/render_readme_cards.py --static   # hero, tiles, repo cards, titles only; no network
"""
import base64
import datetime
import json
import os
import re
import sys
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DATA = os.path.join(ROOT, "data", "contributions.json")
OUT = os.path.join(ROOT, "cards")
FONTS = os.path.join(ROOT, "fonts")
# Emil's ASCII portrait, made by scripts/prep_photo.py + scripts/make_ascii_svg.py.
# Until it exists the hero draws a short terminal panel in its place.
PORTRAIT = os.path.join(ROOT, "emil-ascii.svg")

PROFILE_USER = "emperaspera"
LINK_TEXT = "linkedin.com/in/emil-khamedov"

# ---- hand-set numbers (from Emil's CV) ---------------------------------------
SIGNUPS = "~170"      # daily organic sign-ups, AI generation platform
MCP_GAIN = "~20%"     # analysis team efficiency, Atlas Capital
CITIZENS = "2M+"      # users of the national digital-services platform

# ---- brand tokens -----------------------------------------------------------
PAPER = "#f3f3f1"
PAPER_DEEP = "#e2e2de"
INK = "#111111"
INK_SOFT = "#3a3a3c"
MUTED = "#6e6e73"
RULE = "#dcdcd7"
TECH = "#2f55ff"
STUDIO = "#ef3b2d"
LEARN = "#ffc81a"
W = 880  # full card width, GitHub's README column at 100%

SERIF = "'Instrument Serif', Georgia, serif"
SANS = "Geist, system-ui, -apple-system, sans-serif"
MONO = "'Geist Mono', ui-monospace, SFMono-Regular, Menlo, monospace"

FONT_FILES = {
    "serif": ("Instrument Serif", "normal", 400, "serif-400.woff"),
    "serif-i": ("Instrument Serif", "italic", 400, "serif-italic.woff"),
    "sans": ("Geist", "normal", 400, "geist-400.woff"),
    "sans-b": ("Geist", "normal", 600, "geist-600.woff"),
    "mono": ("Geist Mono", "normal", 400, "geistmono-400.woff"),
}

BASE_CSS = """
@keyframes rise{from{opacity:0;transform:translateY(16px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}
@keyframes pop{0%{opacity:0;transform:scale(.3)}70%{opacity:1;transform:scale(1.15)}100%{opacity:1;transform:none}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.25}}
@keyframes nudge{0%,100%{transform:none}50%{transform:translateX(4px)}}
@keyframes nudgeup{0%,100%{transform:none}50%{transform:translate(3px,-3px)}}
.r{opacity:0;animation:rise .8s cubic-bezier(.2,.7,.2,1) both;transform-box:fill-box}
.f{opacity:0;animation:fade .9s ease-out both}
.g{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow .8s cubic-bezier(.2,.7,.2,1) both}
.p{opacity:0;transform-box:fill-box;transform-origin:center;animation:pop .4s ease-out both}
.live{animation:pulse 1.6s ease-in-out infinite}
.n{transform-box:fill-box;animation:nudge 1.8s ease-in-out infinite}
.nu{transform-box:fill-box;animation:nudgeup 1.8s ease-in-out infinite}
@keyframes tilein{0%{opacity:0;transform:translateY(90px) scale(.6) rotate(-9deg)}55%{opacity:1;transform:translateY(-10px) scale(1.05) rotate(2deg)}75%{transform:translateY(3px) scale(.98) rotate(-.8deg)}90%{transform:translateY(-1px) scale(1.01) rotate(.2deg)}100%{opacity:1;transform:none}}
@keyframes slidein{from{opacity:0;transform:translateX(-26px)}to{opacity:1;transform:none}}
@keyframes arrowin{0%{opacity:0;transform:translateX(-30px)}60%{opacity:1;transform:translateX(6px)}100%{opacity:1;transform:none}}
@keyframes roll{from{transform:translateY(60px)}to{transform:none}}
@keyframes sheen{0%{transform:translateX(-260px) skewX(-20deg)}22%,100%{transform:translateX(420px) skewX(-20deg)}}
@keyframes ring{0%{opacity:.7;transform:scale(.2)}100%{opacity:0;transform:scale(2.4)}}
.ti{opacity:0;transform-box:fill-box;transform-origin:50% 60%;animation:tilein 1.1s cubic-bezier(.2,.8,.2,1) both}
.sl{opacity:0;transform-box:fill-box;animation:slidein .6s cubic-bezier(.2,.7,.2,1) both}
.ai{opacity:0;transform-box:fill-box;animation:arrowin .7s cubic-bezier(.2,.7,.2,1) both}
.ro{transform-box:fill-box;animation:roll .8s cubic-bezier(.15,.8,.2,1) both}
.sh{animation:sheen 5s ease-in-out infinite}
.rg{opacity:0;transform-box:fill-box;transform-origin:center;animation:ring 1s ease-out both}
@media (prefers-reduced-motion: reduce){.r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro,.rg{animation:none!important;opacity:1!important;transform:none!important}.sh,.rg{display:none}}
"""


def font_face(keys):
    out = []
    for k in keys:
        fam, style, weight, fn = FONT_FILES[k]
        b64 = base64.b64encode(open(os.path.join(FONTS, fn), "rb").read()).decode()
        out.append(
            f"@font-face{{font-family:'{fam}';font-style:{style};font-weight:{weight};"
            f"src:url(data:font/woff;base64,{b64}) format('woff')}}"
        )
    return "".join(out)


GAP = 12          # gap between cards, baked into the SVGs (GitHub's own spacing is uneven)
BOTTOM = 12       # bottom padding per row, matching GAP
COL = W / 3       # each card in a row of three is exactly a third of the column


def svg(w, h, body, fonts, label, extra_css="", left=0, right=0, bottom=BOTTOM):
    """Card of w x h drawn at x=left inside a transparent canvas, padded so rows tile exactly."""
    if left:
        body = f'<g transform="translate({left:.3f} 0)">{body}</g>'
    w, h = w + left + right, h + bottom
    css = font_face(fonts) + BASE_CSS + extra_css
    if os.environ.get("STATIC"):  # preview: show every animation at its end state
        css += ".r,.f,.g,.p,.live,.n,.nu,.ti,.sl,.ai,.ro{animation:none!important;opacity:1!important;transform:none!important}.sh,.rg{display:none}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}" height="{h}" viewBox="0 0 {w:.3f} {h}" '
        f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f"<style>{css}</style>{body}</svg>"
    )


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    with open(path, "w") as f:
        f.write(content)
    print(f"wrote cards/{name} ({len(content) // 1024} KB)")
    return content


def d(s):  # animation delay attribute
    return f'style="animation-delay:{s:.2f}s"'


def wrap(text, n):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > n:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line] if line else lines


def text_lines(x, y, lines, lh, attrs):
    return "".join(
        f'<text x="{x}" y="{y + i * lh}" {attrs}>{escape(l)}</text>' for i, l in enumerate(lines)
    )


# ---- 1 · hero -----------------------------------------------------------------
TERMINAL_LINES = [  # shown in the hero until emil-ascii.svg exists; facts from the CV
    ("$", "whoami"), ("", "emil khamedov, london"),
    ("$", "cat focus.txt"), ("", "ai agents and automation"),
    ("", "market data pipelines"), ("", "payments and billing systems"),
    ("$", "ls experience/"), ("", "atlas-capital  nitec  dgsc"),
    ("", "big-steps  iac"),
    ("$", "cat languages.txt"), ("", "azerbaijani  english  russian"),
    ("", "kazakh  turkish"),
]


def hero_side():
    """ASCII portrait if Emil has generated one, otherwise a small terminal panel."""
    s = 0.41
    if os.path.exists(PORTRAIT):
        src = open(PORTRAIT).read()
        rows = re.findall(r'<text xml:space="preserve"[^>]*\by="([\d.]+)"[^>]*>(.*?)</text>', src, re.S)
        portrait = []
        for i, (y, txt) in enumerate(rows):
            # rows "print" top to bottom like a slow terminal
            portrait.append(
                f'<text class="f" style="animation-delay:{0.25 + i * 0.018:.3f}s;animation-duration:.35s" '
                f'xml:space="preserve" x="20" y="{y}" fill="{INK}" font-size="7.2" '
                f'textLength="800" lengthAdjust="spacing">{txt}</text>'
            )
        return (f'<g transform="translate(520 46) scale({s}) translate(-20 -37)" '
                f'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">{"".join(portrait)}</g>')
    out = [f'<rect class="f" {d(0.2)} x="520" y="46" width="316" height="328" rx="10" fill="none" stroke="{RULE}"/>']
    for i, (prompt, txt) in enumerate(TERMINAL_LINES):
        y = 76 + i * 24
        fill = TECH if prompt else INK_SOFT
        shown = f"{prompt} {txt}" if prompt else f"  {txt}"
        out.append(
            f'<text class="f" style="animation-delay:{0.3 + i * 0.12:.2f}s" xml:space="preserve" x="540" y="{y}" '
            f'font-family="{MONO}" font-size="13" fill="{fill}">{escape(shown)}</text>'
        )
    return "".join(out)


def hero():
    h = 420
    link_w = 48 + len(LINK_TEXT) * 7.8 + 12
    body = f"""
<defs>
  <linearGradient id="shine" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="600" y2="0">
    <stop offset="0" stop-color="{INK}"/><stop offset=".42" stop-color="{INK}"/>
    <stop offset=".5" stop-color="{TECH}"/><stop offset=".58" stop-color="{INK}"/>
    <stop offset="1" stop-color="{INK}"/>
    <animateTransform attributeName="gradientTransform" type="translate" values="-600 0;600 0;600 0"
      keyTimes="0;.45;1" dur="7s" begin="1.6s" repeatCount="indefinite"/>
  </linearGradient>
</defs>
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<g class="f" {d(0)}>
  <rect class="live" x="48" y="49" width="8" height="8" rx="2" fill="{TECH}"/>
  <text x="66" y="57" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">AI &amp; SOFTWARE ENGINEER, LONDON</text>
</g>
<text class="r" {d(0.15)} x="44" y="190" font-family="{SERIF}" font-size="116" letter-spacing="-2.5" fill="{INK}">Emil</text>
<text class="r" {d(0.3)} x="44" y="290" font-family="{SERIF}" font-style="italic" font-size="116" letter-spacing="-2.5" fill="url(#shine)">Khamedov</text>
<g class="r" {d(0.55)}>
  {text_lines(48, 338, ["I build AI agents, automation and quantitative", "systems. Now: MSc Finance at UCL, London."], 27, f'font-family="{SANS}" font-size="18" fill="{INK_SOFT}"')}
</g>
<g class="f" {d(0.8)}>
  <text x="48" y="396" font-family="{MONO}" font-size="13" fill="{INK}">{LINK_TEXT}</text>
  <text class="nu" x="{link_w:.0f}" y="396" font-family="{MONO}" font-size="13" fill="{TECH}">&#8599;</text>
</g>
{hero_side()}
"""
    write("hero.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                          "Emil Khamedov. AI and software engineer in London. I build AI agents, automation and quantitative systems. Now: MSc Finance at UCL."))


# ---- 2 · world tiles ----------------------------------------------------------
TILE_W, TILE_H = 880 / 3 - 8, 210  # 285.33: two 12px gaps across the row


def count_up(num, word, x, y, attrs, begin, dur=1.1, frames=18):
    """Number counts up from 0 with SMIL <set> frames (works inside <img>), easing out."""
    m = re.match(r"([^\d]*)([\d.]+)(.*)", num)  # optional prefix such as "~"
    pre, val, suf = m.group(1), float(m.group(2)), m.group(3)
    dec = len(m.group(2).split(".")[1]) if "." in m.group(2) else 0
    tail = f' <tspan font-style="italic">{escape(word)}</tspan>'
    if os.environ.get("STATIC"):
        return f'<text x="{x}" y="{y}" {attrs}>{escape(num)}{tail}</text>'
    out = []
    for i in range(frames + 1):
        e = 1 - (1 - i / frames) ** 3
        txt = num if i == frames else f"{pre}{val * e:.{dec}f}{suf}"
        on = begin + dur * i / frames
        off = "" if i == frames else f'<set attributeName="opacity" to="0" begin="{begin + dur * (i + 1) / frames:.3f}s"/>'
        out.append(f'<text x="{x}" y="{y}" {attrs} opacity="0">{escape(txt)}{tail}'
                   f'<set attributeName="opacity" to="1" begin="{on:.3f}s"/>{off}</text>')
    return "".join(out)


def tile(name, label, color, on, num, word, blurb, delay, pos):
    lines = wrap(blurb, 34)
    blurb_svg = "".join(
        f'<text class="r" {d(delay + 0.75 + i * 0.1)} x="24" y="{150 + i * 20}" font-family="{SANS}" '
        f'font-size="14" fill="{on}" opacity=".92">{escape(l)}</text>'
        for i, l in enumerate(lines)
    )
    body = f"""
<defs>
  <clipPath id="card"><rect width="{TILE_W}" height="{TILE_H}" rx="14"/></clipPath>
  <clipPath id="slot"><rect x="0" y="62" width="{TILE_W}" height="62"/></clipPath>
  <linearGradient id="gl" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>
    <stop offset=".5" stop-color="#fff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
</defs>
<g class="ti" {d(delay)}>
  <g clip-path="url(#card)">
    <rect width="{TILE_W}" height="{TILE_H}" fill="{color}"/>
    <circle class="rg" {d(delay + 0.5)} cx="{TILE_W - 40}" cy="{TILE_H - 40}" r="60" fill="none" stroke="{on}" stroke-opacity=".5" stroke-width="2"/>
    <rect class="sh" style="animation-delay:{delay + 1.4:.2f}s" x="0" y="-20" width="90" height="{TILE_H + 40}" fill="url(#gl)" transform="translate(-260 0)"/>
  </g>
  <text class="sl" {d(delay + 0.35)} x="24" y="38" font-family="{MONO}" font-size="12" letter-spacing="1.2" fill="{on}">{label}</text>
  <g class="ai" {d(delay + 0.5)}><text class="n" style="animation-delay:{delay + 1.3:.2f}s" x="250" y="38" font-family="{MONO}" font-size="14" fill="{on}">&#8594;</text></g>
  <g clip-path="url(#slot)"><g class="ro" {d(delay + 0.45)}>
    {count_up(num, word, 22, 112, f'font-family="{SERIF}" font-size="44" fill="{on}"', delay + 0.45)}
  </g></g>
  {blurb_svg}
</g>
"""
    return write(f"{name}.svg", svg(TILE_W, TILE_H, body, ["serif", "serif-i", "sans", "mono"],
                                    f"{label}: {num} {word}. {blurb}", left=4 * pos, right=8 - 4 * pos))


# ---- 3 · activity (monthly bars) ------------------------------------------------
def activity(data):
    h = 340
    monthly = data["monthly"][-12:]
    best = max(monthly[:-1] or monthly, key=lambda m: m["total"])
    top = best["total"]
    x0, x1, base, maxh, gap = 40, 600, 292, 140, 10
    bw = (x1 - x0 - gap * (len(monthly) - 1)) / len(monthly)
    bars = []
    for i, m in enumerate(monthly):
        partial = i == len(monthly) - 1
        is_best = m is best
        bh = max(4, round(m["total"] / top * maxh))
        x = x0 + i * (bw + gap)
        fill = TECH if is_best else ("#c9c9c4" if partial else INK)
        label = datetime.date.fromisoformat(m["month"] + "-01").strftime("%b")
        bars.append(
            f'<rect class="g" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x:.1f}" y="{base - bh}" '
            f'width="{bw:.1f}" height="{bh}" rx="4" fill="{fill}"><title>{label}: {m["total"]:,}</title></rect>'
            f'<text class="f" style="animation-delay:{2.2 + i * 0.07:.2f}s" x="{x + bw / 2:.1f}" y="{base + 22}" '
            f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{MUTED}">{label}</text>'
        )
        if is_best:
            bars.append(
                f'<text class="p" style="animation-delay:3.2s" x="{x + bw / 2:.1f}" y="{base - bh - 10}" '
                f'text-anchor="middle" font-family="{MONO}" font-size="11" fill="{TECH}">{m["total"]:,}</text>'
            )
    cs = data["current_streak"]["length"]
    ls = data["longest_streak"]["length"]
    streak_note = "current streak, and the longest" if cs >= ls else f"current streak, longest {ls}"
    total_days = len(data["days"])
    stats = [
        (f'{cs} <tspan font-style="italic">days</tspan>', streak_note),
        (f'{data["active_days"]}<tspan fill="#8e8e93"> / {total_days}</tspan>', "days with a commit"),
        (f'{data["best_day"]["count"]}', "on the busiest day"),
    ]
    side = []
    for i, (big, small) in enumerate(stats):
        y = 104 + i * 92
        side.append(
            f'<g class="r" {d(2.6 + i * 0.15)}>'
            f'<text x="650" y="{y}" font-family="{SERIF}" font-size="40" fill="{INK}">{big}</text>'
            f'<text x="650" y="{y + 24}" font-family="{SANS}" font-size="13" fill="{MUTED}">{small}</text></g>'
        )
        if i < 2:
            side.append(f'<rect class="f" {d(2.6)} x="650" y="{y + 44}" width="190" height="1" fill="{RULE}"/>')
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="f" {d(1.9)} x="40" y="58" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">THE LAST 12 MONTHS ON GITHUB</text>
<text class="r" {d(2.0)} x="38" y="114" font-family="{SERIF}" font-size="52" fill="{INK}">{data["total_contributions"]:,} <tspan font-style="italic">contributions</tspan></text>
{''.join(bars)}
{''.join(side)}
"""
    write("activity.svg", svg(W, h, body, ["serif", "serif-i", "sans", "mono"],
                              f'{data["total_contributions"]:,} contributions in the last year, {cs}-day streak'))


# ---- 4 · repo cards -----------------------------------------------------------
REPO_W, REPO_H = 880 / 3 - 8, 176
# Public repos on github.com/emperaspera. Keep the README links in step with this list.
REPOS = [
    ("same-person-or-not", "Rule engine for watchlist screening alerts: clear, confirm or send to review. No LLM calls.", "Python", TECH),
    ("Firewall-Rules", "Multithreaded client/server firewall in C: IP and port range rules, checked over TCP.", "C", STUDIO),
    ("sshSharedOrdering", "Team grocery ordering app with the delivery fee split between housemates.", "JavaScript", LEARN),
]


def repo_card(i, name, desc, lang, color, stars):
    delay = 4.6 + i * 0.12
    meta = f"{lang}  ·  ★ {stars}" if stars else lang
    body = f"""
<rect width="{REPO_W}" height="{REPO_H}" rx="14" fill="{PAPER}"/>
<g class="r" {d(delay)}>
  <rect x="24" y="30" width="8" height="8" rx="2" fill="{color}"/>
  <text x="40" y="39" font-family="{SANS}" font-weight="600" font-size="18" fill="{INK}">{escape(name)}</text>
  {text_lines(24, 72, wrap(desc, 34), 21, f'font-family="{SANS}" font-size="14" fill="{INK_SOFT}"')}
  <text x="24" y="{REPO_H - 24}" font-family="{MONO}" font-size="12" fill="{MUTED}">{escape(meta)}</text>
</g>
"""
    return write(f"repo-{name}.svg", svg(REPO_W, REPO_H, body, ["sans", "sans-b", "mono"], f"{name}: {desc}",
                                         left=4 * i, right=8 - 4 * i))


def section_title(text, italic, theme):
    fg = "#e6edf3" if theme == "dark" else INK
    body = (
        f'<text class="r" {d(4.4)} x="2" y="46" font-family="{SERIF}" font-size="34" fill="{fg}">{escape(text)} '
        f'<tspan font-style="italic">{escape(italic)}</tspan></text>'
    )
    write(f"title-coding-{theme}.svg", svg(W, 64, body, ["serif", "serif-i"], f"{text} {italic}", bottom=0))


# ---- 5 · blue contribution graph -----------------------------------------------
BLUE = [PAPER_DEEP, "#c8d3ff", "#94a8ff", "#6280ff", TECH, "#1a3be0"]


def level_for(c):
    return 0 if c == 0 else 1 if c <= 5 else 2 if c <= 15 else 3 if c <= 30 else 4 if c <= 50 else 5


def heatmap(data):
    days = data["days"]
    first = datetime.date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7  # sunday = 0
    cell, step, gx, gy = 12, 15, 44, 96
    cells, months, seen = [], [], set()
    for i, day in enumerate(days):
        k = i + lead
        col, row = divmod(k, 7)
        date = datetime.date.fromisoformat(day["date"])
        if date.day <= 7 and (date.year, date.month) not in seen and row == 0:
            seen.add((date.year, date.month))
            months.append((col, date.strftime("%b")))
        c = day["count"]
        delay = 1.0 + col * 0.03 + row * 0.02
        cells.append(
            f'<rect class="p" style="animation-delay:{delay:.2f}s" x="{gx + col * step}" y="{gy + row * step}" '
            f'width="{cell}" height="{cell}" rx="3" fill="{BLUE[level_for(c)]}">'
            f'<title>{day["date"]}: {c} contribution{"s" if c != 1 else ""}</title></rect>'
        )
    ncols = (len(days) + lead + 6) // 7
    right = gx + ncols * step - 3
    labels = "".join(
        f'<text x="{gx + col * step}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">{m}</text>'
        for col, m in months if col < ncols - 12
    )
    legend_x = right - len(BLUE) * 14
    legend = "".join(
        f'<rect x="{legend_x + i * 14}" y="{gy + 7 * step + 6}" width="11" height="11" rx="2.5" fill="{c}"/>'
        for i, c in enumerate(BLUE)
    )
    h = gy + 7 * step + 44
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="r" {d(0.8)} x="42" y="62" font-family="{SERIF}" font-size="34" fill="{INK}">Every day, <tspan font-style="italic" fill="{TECH}">in blue</tspan></text>
<text class="f" {d(0.8)} x="{right}" y="60" text-anchor="end" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">REFRESHED DAILY</text>
{''.join(cells)}
<g class="f" {d(2.4)}>{labels}
<text x="{legend_x - 8}" y="{gy + 7 * step + 16}" text-anchor="end" font-family="{MONO}" font-size="11" fill="{MUTED}">less</text>
{legend}
<text x="{legend_x + len(BLUE) * 14 + 2}" y="{gy + 7 * step + 16}" font-family="{MONO}" font-size="11" fill="{MUTED}">more</text></g>
"""
    write("heatmap.svg", svg(W, h, body, ["serif", "serif-i", "mono"],
                             f'Contribution graph: {data["total_contributions"]:,} contributions in the last year'))


def repo_stars():
    stars = {}
    try:
        import requests

        for name, *_ in REPOS:
            r = requests.get(f"https://api.github.com/repos/{PROFILE_USER}/{name}", timeout=10)
            if r.ok:
                stars[name] = r.json().get("stargazers_count", 0)
    except Exception as e:  # offline: keep going without stars
        print(f"stars unavailable: {e}")
    return stars


# ---- rows: three cards in one image, so no renderer can wrap them ---------------
def row(name, cards, h, label):
    """Place already-drawn card SVGs side by side as nested images (each keeps its own fonts and timing)."""
    cw = W / len(cards)
    imgs = "".join(
        f'<image x="{i * cw:.3f}" y="0" width="{cw:.3f}" height="{h}" '
        f'href="data:image/svg+xml;base64,{base64.b64encode(c.encode()).decode()}"/>'
        for i, c in enumerate(cards)
    )
    write(name, f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" '
                f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>{imgs}</svg>')


# ---- 6 · text sections, set like the hero ---------------------------------------
def section_card(name, label, title, italic, rows, label_text, footer=None, start=0.0):
    """A paper card: mono label, serif title with one italic word, then ruled rows.

    rows: list of (left_mono, head, sub, body_lines, tag)."""
    y = 150
    parts = []
    for i, (left, head, sub, body_lines, tag) in enumerate(rows):
        dl = start + 0.35 + i * 0.12
        lines = body_lines
        block = max(46, len(lines) * 21 + (22 if tag else 0))
        parts.append(f'<rect class="f" {d(dl)} x="48" y="{y}" width="{W - 96}" height="1" fill="{RULE}"/>')
        g = [f'<text x="48" y="{y + 31}" font-family="{MONO}" font-size="12" letter-spacing=".6" fill="{MUTED}">{escape(left)}</text>',
             f'<text x="236" y="{y + 32}" font-family="{SANS}" font-weight="600" font-size="16" fill="{INK}">{escape(head)}</text>']
        if sub:
            g.append(f'<text x="236" y="{y + 54}" font-family="{SANS}" font-size="13" fill="{MUTED}">{escape(sub)}</text>')
        g.append(text_lines(500, y + 31, lines, 21, f'font-family="{SANS}" font-size="14" fill="{INK_SOFT}"'))
        if tag:
            g.append(f'<text xml:space="preserve" x="500" y="{y + 31 + len(lines) * 21 + 4}" font-family="{MONO}" font-size="12" fill="{TECH}">{escape(tag)}</text>')
        parts.append(f'<g class="r" {d(dl)}>{"".join(g)}</g>')
        y += block + 30
    parts.append(f'<rect class="f" {d(start + 0.35 + len(rows) * 0.12)} x="48" y="{y}" width="{W - 96}" height="1" fill="{RULE}"/>')
    h = y + (84 if footer else 44)
    foot = ""
    if footer:
        fx = 48 + len(footer) * 7.8 + 12
        foot = (f'<g class="f" {d(start + 0.5 + len(rows) * 0.12)}>'
                f'<text x="48" y="{y + 50}" font-family="{MONO}" font-size="13" fill="{INK}">{escape(footer)}</text>'
                f'<text class="nu" x="{fx:.0f}" y="{y + 50}" font-family="{MONO}" font-size="13" fill="{TECH}">&#8599;</text></g>')
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<g class="f" {d(start)}>
  <rect x="48" y="49" width="8" height="8" rx="2" fill="{TECH}"/>
  <text x="66" y="57" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">{escape(label_text)}</text>
</g>
<text class="r" {d(start + 0.15)} x="44" y="118" font-family="{SERIF}" font-size="56" letter-spacing="-1" fill="{INK}">{escape(title)} <tspan font-style="italic">{escape(italic)}</tspan></text>
{''.join(parts)}
{foot}
"""
    write(f"{name}.svg", svg(W, h, body, ["serif", "serif-i", "sans", "sans-b", "mono"], label))


def title_card(text, italic, note):
    """The 'Public code' heading as a paper strip, readable on light and dark pages alike."""
    h = 96
    body = f"""
<rect width="{W}" height="{h}" rx="14" fill="{PAPER}"/>
<text class="r" {d(0.1)} x="44" y="62" font-family="{SERIF}" font-size="44" letter-spacing="-.8" fill="{INK}">{escape(text)} <tspan font-style="italic">{escape(italic)}</tspan></text>
<text class="f" {d(0.3)} x="{W - 48}" y="58" text-anchor="end" font-family="{MONO}" font-size="12" letter-spacing="1" fill="{MUTED}">{escape(note)}</text>
"""
    write("title-code.svg", svg(W, h, body, ["serif", "serif-i", "mono"], f"{text} {italic}"))


WORK = [
    ("JUL TO SEP 2026", "Quantitative Developer", "Atlas Capital, Almaty",
     "Relative-strength models ranking equities against benchmarks, backtested. Nasdaq data pipelines and MCP servers connecting Claude to live market data; an in-house feed replaced a paid data provider.",
     "~20% more efficient analysis team"),
    ("JUL TO AUG 2025", "Cloud Engineer Intern", "NITEC, Astana",
     "Debugged AWS services and PostgreSQL at 20,000 requests a day; traced DDoS spikes to faulty functions.",
     "recurring errors down ~7%"),
    ("JUN TO JUL 2025", "Business Analyst Intern", "Digital Government Support Centre",
     "Launched a central onboarding platform; redesigned public-sector task flows with BPMN.",
     "training access time down 40%"),
    ("NOV 2024 TO JUN 2025", "Software Engineer", "Big Steps, Almaty, remote",
     "Siemens S7-SCL PLC logic and WinCC SCADA dashboards automating oil extraction and recycling sites.",
     None),
    ("JUL TO AUG 2024", "Full-Stack Developer Intern", "Information Accounting Centre",
     "C# backend and Kafka pipelines for the national digital-services platform: voter registration, petitions, property auctions.",
     "2M+ citizens"),
]

PROJECTS = [
    ("SINCE DEC 2025", "AI generation platform", "solo, live",
     "Image, video, audio and chat generation with ~170 organic sign-ups a day. Voice and video calls on LiveKit, Deepgram and ElevenLabs; self-hosted ComfyUI inference ~30% cheaper; an idempotent billing ledger.",
     "Next.js  TypeScript  Supabase"),
    ("SINCE JUN 2026", "ZHULDYZ OS", "deployed ERP",
     "A corporate operating system for a holding in construction, oil and rentals: approvals with SLA escalation, accounting, a self-hosted LLM layer and AI site-camera summaries.",
     "Frappe/ERPNext  Python  MariaDB"),
    ("MAR TO AUG 2026", "UK property engine", "research tool",
     "Scores buy-to-let deals from Rightmove, Zoopla, Land Registry and ONS data with ROI and stamp-duty models, and Claude reading the photos.",
     "Python  FastAPI  Playwright"),
    ("LIVE", "Payments platform", "e-commerce",
     "Card processing migrated off Authorize.Net with PCI-compliant tokenisation.",
     "Medusa v2  Stripe"),
    ("6 RESTAURANTS", "Restaurant AI CRM", "Kazakhstan",
     "A CRM suite running in six restaurants across Kazakhstan.",
     "Flutter  Supabase"),
]

STUDY = [
    ("2026 TO 2027", "MSc Finance", "University College London",
     "Now studying. Certificates: Real Estate Economics and Finance (LSE), Financial Accounting (Wharton).", None),
    ("2023 TO 2026", "BSc Computer Science", "University of Birmingham",
     "First Class (4.0 of 4.0), First Class final-year project. Machine learning, distributed systems, security.",
     "£4,500 achievement scholarship"),
    ("2021 TO 2023", "A-levels", "King’s Oxford",
     "Further Maths, Maths, Chemistry, Russian. UKMT Silver Award.",
     "£8,397 academic scholarship"),
]


def text_sections():
    wrapped = lambda rows: [(a, b, c, wrap(body, 44), tag) for a, b, c, body, tag in rows]
    section_card("work", "Work history: " + "; ".join(f"{h}, {s} ({a.lower()}): {b}" for a, h, s, b, _ in WORK),
                 "Where I’ve", "worked", wrapped(WORK), "EXPERIENCE, 2024 TO 2026")
    section_card("projects", "Projects: " + "; ".join(f"{h} ({s}): {b}" for _, h, s, b, _ in PROJECTS),
                 "What I’m", "building", wrapped(PROJECTS), "PRIVATE CODE, HAPPY TO WALK THROUGH IT")
    section_card("study", "Education: " + "; ".join(f"{h}, {s} ({a.lower()}): {b}" for a, h, s, b, _ in STUDY),
                 "Where I", "studied", wrapped(STUDY), "EDUCATION",
                 footer="emil.khamedov.uk@gmail.com")


if __name__ == "__main__":
    static_only = "--static" in sys.argv  # no network, no contribution data
    hero()
    tiles = []
    tiles.append(tile("build", "AGENTS", TECH, "#ffffff", SIGNUPS, "a day",
         "organic sign-ups on my solo-built AI image, video and chat SaaS.", 3.1, 0))
    tiles.append(tile("brand", "QUANT", STUDIO, "#ffffff", MCP_GAIN, "gain",
         "in analysis-team efficiency at Atlas Capital, via MCP servers on market data.", 3.35, 1))
    tiles.append(tile("learn", "SYSTEMS", LEARN, INK, CITIZENS, "citizens",
         "use the national digital-services platform I wrote C# backend for.", 3.6, 2))
    stars = {} if static_only else repo_stars()
    repos = [repo_card(i, name, desc, lang, color, stars.get(name))
             for i, (name, desc, lang, color) in enumerate(REPOS)]
    title_card("Public", "code", "GITHUB.COM/EMPERASPERA")
    text_sections()
    if static_only:
        sys.exit(0)
    data = json.load(open(DATA))
    if data.get("username", "").lower() != PROFILE_USER.lower():
        # never draw someone else's contribution numbers under this profile
        sys.exit(f"data/contributions.json is for {data.get('username')}, not {PROFILE_USER}; "
                 f"run scripts/fetch_contributions.py first")
    activity(data)
    heatmap(data)
