"""Regenerate assets/metrics-{dark,light}.svg from live GitHub data.

Runs nightly in .github/workflows/profile.yml. Uses the default GITHUB_TOKEN.
Counts come from the public contribution calendar, which includes private
contributions because "Include private contributions" is on in profile settings.
"""
import os, json, math, html, random, datetime, urllib.request, pathlib

LOGIN = os.environ.get("GH_LOGIN", "SeanPalacay")
CAREER_START = datetime.date(2021, 1, 1)
DEVS_LED = 5
OUT = pathlib.Path("assets")

THEMES = {
    'dark':  dict(bg='#0a0a0a', panel='#121212', line='#2a2a2a', fg='#fafafa', sub='#b5b5b5', mute='#6b6b6b', faint='#1f1f1f'),
    'light': dict(bg='#ffffff', panel='#f7f7f7', line='#e2e2e2', fg='#0a0a0a', sub='#4a4a4a', mute='#9a9a9a', faint='#f0f0f0'),
}
SANS = "'Inter', 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"



def frame(t, W, H):
    return (f'<rect width="{W}" height="{H}" rx="18" fill="{t["bg"]}"/>'
            f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="18" fill="none" stroke="{t["line"]}"/>')


def stars(t, W, H, n, seed, avoid=None, band=None):
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        x, y = rnd.uniform(20, W - 20), rnd.uniform(20, H - 20)
        if avoid and math.dist((x, y), avoid[:2]) < avoid[2]:
            continue
        if band and band[0] < y < band[1]:
            continue
        out.append(f'<circle class="tw" style="animation-delay:-{rnd.uniform(0,4):.2f}s;animation-duration:{rnd.uniform(2.5,5):.2f}s" '
                   f'cx="{x:.0f}" cy="{y:.0f}" r="{rnd.choice([1,1,1.4,1.8])}" fill="{t["fg"]}"/>')
    return ''.join(out)


TW_CSS = ".tw{opacity:.1;animation:tw 4s ease-in-out infinite}@keyframes tw{50%{opacity:.7}}"


def metrics(t, METRICS, aria):
    W, H = 1200, 200
    css = [TW_CSS, """
    .in{opacity:0;animation:in 1s ease forwards}@keyframes in{to{opacity:1}}
    .bar{transform-box:fill-box;transform-origin:0 0;transform:scaleX(0);animation:bar 1.6s cubic-bezier(.6,0,.2,1) forwards}
    @keyframes bar{to{transform:scaleX(1)}}
    """]
    g = [frame(t, W, H), stars(t, W, H, 40, 3, band=(40, 182))]
    colw = (W - 104) / 4
    FS, DH = 64, 72
    for i, (pre, num, suf, label) in enumerate(METRICS):
        x0 = 52 + i * colw + 8
        if i:
            g.append(f'<line x1="{x0-14:.0f}" y1="44" x2="{x0-14:.0f}" y2="{H-44}" stroke="{t["line"]}"/>')
        delay = 0.3 + i * 0.25
        cx = x0
        parts = [f'<g class="in" style="animation-delay:{delay:.2f}s">']
        cwid = FS * 0.62
        if pre:
            parts.append(f'<text x="{cx:.0f}" y="118" font-family="{SANS}" font-size="{FS*0.55:.0f}" font-weight="600" fill="{t["mute"]}">{html.escape(pre)}</text>')
            cx += len(pre) * FS * 0.36
        for j, ch in enumerate(num):
            if ch == ',':
                parts.append(f'<text x="{cx:.0f}" y="118" font-family="{SANS}" font-size="{FS}" font-weight="800" fill="{t["fg"]}">,</text>')
                cx += FS * 0.28
                continue
            dgt = int(ch)
            spins = 10 + dgt  # roll through 0-9 once, land on digit
            col = ''.join(f'<text x="{cx:.0f}" y="{118 + k*DH}" font-family="{SANS}" font-size="{FS}" font-weight="800" fill="{t["fg"]}">{k % 10}</text>' for k in range(spins + 1))
            cid = f'm{i}{j}'
            css.append(f".{cid}{{animation:{cid} {1.6 + j*0.3:.1f}s cubic-bezier(.2,.8,.2,1) forwards {delay:.2f}s}}"
                       f"@keyframes {cid}{{to{{transform:translateY(-{spins*DH}px)}}}}")
            parts.append(f'<clipPath id="k{cid}"><rect x="{cx-4:.0f}" y="60" width="{cwid+8:.0f}" height="{DH}"/></clipPath>'
                         f'<g clip-path="url(#k{cid})"><g class="{cid}">{col}</g></g>')
            cx += cwid
        if suf:
            parts.append(f'<text x="{cx+2:.0f}" y="118" font-family="{SANS}" font-size="{FS*0.6:.0f}" font-weight="700" fill="{t["fg"]}">{html.escape(suf)}</text>')
        parts.append(f'<text x="{x0:.0f}" y="158" font-family="{MONO}" font-size="14" letter-spacing="2" fill="{t["sub"]}">{html.escape(label)}</text>')
        parts.append(f'<rect class="bar" style="animation-delay:{delay+0.4:.2f}s" x="{x0:.0f}" y="172" width="{colw-40:.0f}" height="2" fill="{t["fg"]}"/>')
        parts.append('</g>')
        g.append(''.join(parts))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="{html.escape(aria)}">'
            f'<style>{"".join(css)}</style>{"".join(g)}</svg>')




def fetch():
    q = """query($login:String!){ user(login:$login){ contributionsCollection{ contributionCalendar{
          totalContributions weeks{ contributionDays{ contributionCount } } } } } }"""
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": q, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"})
    cal = json.load(urllib.request.urlopen(req))["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]]
    return cal["totalContributions"], sum(1 for c in days if c > 0)


def main():
    if os.environ.get("GITHUB_TOKEN"):
        total, active = fetch()
        if total == 0:  # data hidden (e.g. token lacks access): keep the last good images
            print("no contribution data returned; leaving counters unchanged")
            return
    else:  # local preview
        total, active = int(os.environ.get("DEMO_TOTAL", 2721)), int(os.environ.get("DEMO_ACTIVE", 354))
    years = max(1, (datetime.date.today() - CAREER_START).days // 365)
    data = [
        ("", str(years), "", "YEARS SHIPPING"),
        ("", f"{total:,}", "", "CONTRIBUTIONS · 12 MO"),
        ("", str(active), "", "ACTIVE DAYS · 12 MO"),
        ("", str(DEVS_LED), "", "DEVS LED"),
    ]
    aria = (f"{years} years shipping. {total:,} contributions in the last 12 months. "
            f"{active} active days in the last 12 months. Led teams of up to {DEVS_LED} developers.")
    OUT.mkdir(exist_ok=True)
    for name, t in THEMES.items():
        (OUT / f"metrics-{name}.svg").write_text(metrics(t, data, aria))
    print(f"years={years} total={total} active={active}")


if __name__ == "__main__":
    main()
