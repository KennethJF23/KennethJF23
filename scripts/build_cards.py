#!/usr/bin/env python3
"""Builds the themed stat cards in assets/cards/ from public GitHub pages.
No token needed. Run: python scripts/build_cards.py
"""
import datetime as dt
import html
import os
import re
import urllib.request
from collections import Counter

USER = os.environ.get("GH_USER", "KennethJF23")
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "cards")
os.makedirs(OUT, exist_ok=True)

W, H = 495, 195
BG, BORDER, TEXT, MUTED = "#0c0f1d", "#2a2f55", "#e6e8ff", "#8b93c9"
GREEN, GOLD, ORANGE, MAGENTA, CYAN = "#3ddc84", "#f5c542", "#ff7a45", "#e052d0", "#5ee7ff"
MONO = "'Courier New',Consolas,monospace"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")


# ---------- data ----------
def contributions():
    start = 2023
    days = {}
    for y in range(start, dt.date.today().year + 1):
        t = get(f"https://github.com/users/{USER}/contributions?from={y}-01-01&to={y}-12-31")
        for d, tip in re.findall(r'data-date="(\d{4}-\d\d-\d\d)".*?<tool-tip[^>]*>([^<]*)</tool-tip>', t, re.S):
            m = re.match(r"(\d+) contribution", tip)
            days[d] = int(m.group(1)) if m else 0
    return dict(sorted(days.items()))


def streaks(days):
    today = dt.date.today()
    best = (0, None, None)
    run = 0
    run_start = None
    prev = None
    for d, n in days.items():
        date = dt.date.fromisoformat(d)
        if date > today:
            break
        if n > 0:
            if prev is not None and (date - prev).days == 1 and run:
                run += 1
            else:
                run, run_start = 1, date
            prev = date
            if run > best[0]:
                best = (run, run_start, date)
        else:
            run = 0
            prev = None
    cur = 0
    cur_start = None
    d = today
    if days.get(d.isoformat(), 0) == 0:
        d -= dt.timedelta(days=1)
    while days.get(d.isoformat(), 0) > 0:
        cur += 1
        cur_start = d
        d -= dt.timedelta(days=1)
    return cur, cur_start, best


def repos():
    out, page = [], 1
    while True:
        t = get(f"https://github.com/{USER}?tab=repositories&page={page}")
        parts = re.split(r'itemprop="name codeRepository"', t)[1:]
        if not parts:
            break
        for p in parts:
            seg = p[:3500]
            name = re.search(r">\s*([^<\s][^<]*?)\s*<", p).group(1)
            lang = re.search(r'itemprop="programmingLanguage">([^<]+)<', seg)
            out.append({"name": name, "lang": lang.group(1) if lang else None,
                        "fork": "Forked from" in seg[:1500]})
        if 'rel="next"' not in t:
            break
        page += 1
    return out


def followers():
    t = get(f"https://github.com/{USER}")
    m = re.search(r'text-bold[^>]*>\s*(\d+)\s*</span>\s*followers', t)
    return int(m.group(1)) if m else 0


def fmt(d):
    return d.strftime("%b %-d") if d else "-"


# ---------- svg helpers ----------
def frame(inner, bg=BG, border=BORDER, defs="", w=None, h=None):
    w, h = w or W, h or H
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<defs>{defs}</defs><rect x=".5" y=".5" width="{w-1}" height="{h-1}" rx="8" fill="{bg}" stroke="{border}"/>'
            f'{inner}</svg>')


def text(x, y, s, size=12, fill=TEXT, anchor="start", weight="normal", spacing=0):
    return (f'<text x="{x}" y="{y}" font-family="{MONO}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}" letter-spacing="{spacing}">{html.escape(str(s))}</text>')


# ---------- cards ----------
def card_match(total, active, nrepos, nfollow, since):
    pitch = "#1f5a3d"
    lines = (f'<rect x="10" y="10" width="{W-20}" height="{H-20}" rx="4" fill="none" stroke="{pitch}"/>'
             f'<line x1="{W/2}" y1="10" x2="{W/2}" y2="{H-10}" stroke="{pitch}"/>'
             f'<circle cx="{W/2}" cy="{H/2}" r="38" fill="none" stroke="{pitch}"/>'
             f'<rect x="10" y="62" width="50" height="71" fill="none" stroke="{pitch}"/>'
             f'<rect x="{W-60}" y="62" width="50" height="71" fill="none" stroke="{pitch}"/>')
    tiles = ""
    items = [("REPOS", nrepos), ("FOLLOWERS", nfollow), ("CONTRIBS", total), ("ACTIVE DAYS", active)]
    for i, (lab, val) in enumerate(items):
        x = 22 + i * 115
        tiles += (f'<rect x="{x}" y="66" width="104" height="66" rx="6" fill="#07130d" stroke="{pitch}"/>'
                  + text(x + 52, 102, val, 30, "#ffcf4d", "middle", "bold")
                  + text(x + 52, 122, lab, 10, "#9fd9b8", "middle", spacing=1.5))
    inner = (lines + text(24, 38, "MATCH SHEET", 15, GREEN, weight="bold", spacing=3)
             + text(W - 24, 38, f"SINCE {since}", 11, "#9fd9b8", "end", spacing=2) + tiles
             + text(24, 166, f"{USER}  |  public record", 11, "#9fd9b8", spacing=1))
    return frame(inner, bg="#0b2318", border=pitch)


def card_chess(langs):
    pal = [GOLD, GREEN, ORANGE, MAGENTA, CYAN]
    total = sum(langs.values()) or 1
    top = langs.most_common(5)
    mx = top[0][1] if top else 1
    inner = text(24, 36, "OPENING BOOK", 15, GOLD, weight="bold", spacing=3)
    inner += text(W - 24, 36, "LANGUAGES BY REPO", 10, MUTED, "end", spacing=2)
    for i, (name, n) in enumerate(top):
        y = 56 + i * 26
        c = pal[i % len(pal)]
        inner += text(24, y + 13, name, 12, TEXT)
        cnt = max(1, round(n / mx * 32))
        for k in range(cnt):
            for r in range(2):
                shade = c if (k + r) % 2 == 0 else "#1b1f3a"
                inner += f'<rect x="{128 + k*8}" y="{y + r*8}" width="8" height="8" fill="{shade}"/>'
        inner += text(W - 24, y + 13, f"{round(n/total*100)}%", 12, MUTED, "end")
    return frame(inner, bg="#0d1020", border="#3b3a2a")


def card_bike(cur, cur_start, best, total, since):
    def wheel(cx, num, label, sub, color):
        spokes = "".join(
            f'<line x1="{cx}" y1="100" x2="{cx + 44*__import__("math").cos(a*3.14159/8):.1f}" '
            f'y2="{100 + 44*__import__("math").sin(a*3.14159/8):.1f}" stroke="{color}" stroke-opacity=".22"/>'
            for a in range(16))
        size = 24 if len(str(num)) < 4 else 19
        return (f'<circle cx="{cx}" cy="100" r="46" fill="none" stroke="{color}" stroke-width="5"/>' + spokes
                + f'<circle cx="{cx}" cy="100" r="27" fill="#150e0c" stroke="{color}" stroke-opacity=".5"/>'
                + text(cx, 108, num, size, TEXT, "middle", "bold")
                + text(cx, 165, label, 10, color, "middle", spacing=1.5)
                + text(cx, 179, sub, 9, MUTED, "middle"))
    road = f'<line x1="14" y1="152" x2="{W-14}" y2="152" stroke="#3a2a22" stroke-dasharray="10 8"/>'
    inner = (text(24, 34, "BIKE COMPUTER", 15, ORANGE, weight="bold", spacing=3)
             + text(W - 24, 34, "STREAK LOG", 10, MUTED, "end", spacing=2) + road
             + wheel(85, cur, "CURRENT", fmt(cur_start) + " - now" if cur else "start a ride", GOLD if cur else ORANGE)
             + wheel(247, best[0], "LONGEST", f"{fmt(best[1])} - {fmt(best[2])}", ORANGE)
             + wheel(410, total, "TOTAL", f"{since} - now", ORANGE))
    return frame(inner, bg="#150e0c", border="#4a2f22")


def card_arcade(total, best, maxday, active):
    lvl = int((total / 10) ** 0.5) + 1
    lo, hi = (lvl - 1) ** 2 * 10, lvl ** 2 * 10
    ratio = (total - lo) / (hi - lo)
    filled = round(ratio * 20)
    scan = ('<pattern id="s" width="4" height="4" patternUnits="userSpaceOnUse">'
            '<rect width="4" height="1" fill="#fff" opacity=".05"/></pattern>')
    bar = "".join(
        f'<rect x="{24 + i*21}" y="86" width="17" height="16" fill="{MAGENTA if i < filled else "#2a1840"}"/>'
        for i in range(20))
    inner = (text(24, 36, "PLAYER 1", 15, MAGENTA, weight="bold", spacing=3)
             + text(W - 24, 36, f"LEVEL {lvl}", 15, GOLD, "end", "bold", 2)
             + text(24, 76, "XP", 11, MUTED, spacing=2) + bar
             + text(24, 122, f"{total} / {hi} to next level", 11, TEXT)
             + text(24, 150, f"HI-SCORE   {maxday} commits in a day", 11, CYAN)
             + text(24, 168, f"COMBO      {best} day streak", 11, GOLD)
             + text(W - 24, 168, f"{active} active days", 11, MUTED, "end")
             + f'<rect width="{W}" height="{H}" rx="8" fill="url(#s)"/>')
    return frame(inner, bg="#120a1f", border="#4a2a6a", defs=scan)


def card_calendar(days):
    WW, HH = 1000, 218
    today = dt.date.today()
    start = today - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)
    cols = (today - start).days // 7 + 1
    pal = ["#1b1f3a", GREEN, GOLD, ORANGE, MAGENTA]
    def lvl(n):
        return 0 if n == 0 else 1 if n == 1 else 2 if n <= 3 else 3 if n <= 6 else 4
    cell, gap, x0, y0 = 14, 3, 40, 62
    inner, last_m, year_total = "", None, 0
    for c in range(cols):
        for r in range(7):
            d = start + dt.timedelta(days=c * 7 + r)
            if d > today:
                continue
            n = days.get(d.isoformat(), 0)
            year_total += n
            inner += (f'<rect x="{x0 + c*(cell+gap)}" y="{y0 + r*(cell+gap)}" width="{cell}" height="{cell}" '
                      f'rx="2" fill="{pal[lvl(n)]}"/>')
        d0 = start + dt.timedelta(days=c * 7)
        if d0.month != last_m and c < cols - 1:
            inner += text(x0 + c * (cell + gap), 54, d0.strftime("%b").upper(), 10, MUTED)
            last_m = d0.month
    for r, lab in ((1, "MON"), (3, "WED"), (5, "FRI")):
        inner += text(8, y0 + r * (cell + gap) + 11, lab, 9, MUTED)
    head = (text(24, 32, "SEASON CALENDAR", 15, GREEN, weight="bold", spacing=3)
            + text(WW - 24, 32, f"{year_total} CONTRIBUTIONS IN THE LAST YEAR", 10, MUTED, "end", spacing=2))
    leg = text(WW - 24 - 5 * 17 - 40, 203, "LESS", 9, MUTED, "end")
    for i, c in enumerate(pal):
        leg += f'<rect x="{WW - 24 - (5-i)*17 - 34}" y="193" width="12" height="12" rx="2" fill="{c}"/>'
    leg += text(WW - 24 + 2, 203, "MORE", 9, MUTED, "end")
    return frame(head + inner + leg, bg="#0b1220", border="#1f3a4a", w=WW, h=HH)


def card_form(days):
    WW, HH = 1000, 190
    today = dt.date.today()
    months = []
    y, m = today.year, today.month
    for _ in range(12):
        months.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    months.reverse()
    vals = [sum(v for k, v in days.items() if k.startswith(f"{y}-{m:02d}")) for y, m in months]
    mx = max(vals) or 1
    inner = (text(24, 32, "FORM GUIDE", 15, GOLD, weight="bold", spacing=3)
             + text(WW - 24, 32, "CONTRIBUTIONS PER MONTH", 10, MUTED, "end", spacing=2))
    bw, base = 52, 160
    for i, ((y, m), v) in enumerate(zip(months, vals)):
        x = 40 + i * 78
        h = int(v / mx * 90)
        col = GOLD if v == mx else GREEN
        inner += f'<rect x="{x}" y="{base - h}" width="{bw}" height="{max(h, 2)}" rx="3" fill="{col}" fill-opacity="{1 if v else .25}"/>'
        inner += text(x + bw / 2, base - h - 6, v, 11, TEXT, "middle")
        inner += text(x + bw / 2, base + 16, dt.date(y, m, 1).strftime("%b").upper(), 10, MUTED, "middle")
    inner += f'<line x1="24" y1="{base}" x2="{WW-24}" y2="{base}" stroke="#1f5a3d"/>'
    return frame(inner, bg="#0b2318", border="#1f5a3d", w=WW, h=HH)


def main():
    days = contributions()
    total = sum(days.values())
    active = sum(1 for v in days.values() if v > 0)
    cur, cur_start, best = streaks(days)
    rp = repos()
    own = [r for r in rp if not r["fork"]]
    langs = Counter(r["lang"] for r in own if r["lang"])
    since = "NOV 2023"
    files = {
        "match.svg": card_match(total, active, len(own), followers(), since),
        "openings.svg": card_chess(langs),
        "bike.svg": card_bike(cur, cur_start, best, total, "Nov 2023"),
        "arcade.svg": card_arcade(total, best[0], max(days.values() or [0]), active),
        "calendar.svg": card_calendar(days),
        "form.svg": card_form(days),
    }
    for name, svg in files.items():
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(svg)
    print("ok", total, active, cur, best[0], dict(langs))


if __name__ == "__main__":
    main()
