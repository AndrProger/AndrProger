"""Render the profile: assets/header.svg, assets/langs.svg and README.md.

Standard library only, so the GitHub Action needs no installs.
    python profile/gen.py            # uses GITHUB_TOKEN if set (needed for pinned repos)
Edit profile/config.json, not README.md: README is regenerated.
"""
import datetime as dt
import json
import os
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "profile/config.json").read_text())
PORTRAIT = json.loads((ROOT / "profile/portrait.json").read_text())
TOKEN = os.environ.get("GITHUB_TOKEN")
API = "https://api.github.com"
FONT = "ui-monospace,SFMono-Regular,'JetBrains Mono',Menlo,Consolas,'Liberation Mono',monospace"

# terminal palette (GitHub dark)
BG, BORDER, BAR, DIM, FG = "#0d1117", "#30363d", "#161b22", "#7d8590", "#e6edf3"
GREEN, CYAN, MAGENTA, YELLOW = "#3fb950", "#39c5cf", "#d2a8ff", "#e3b341"

LANG_COLORS = {  # github-linguist colours for what is likely to show up
    "Java": "#b07219", "Kotlin": "#A97BFF", "Go": "#00ADD8", "Python": "#3572A5",
    "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "Vue": "#41b883", "C++": "#f34b7d",
    "Swift": "#F05138", "PHP": "#4F5D95", "R": "#198CE7", "CSS": "#663399",
    "HTML": "#e34c26", "Shell": "#89e051", "Dockerfile": "#384d54", "SCSS": "#c6538c",
}


# ---------------------------------------------------------------- GitHub data
def get(url, body=None):
    req = urllib.request.Request(url, data=body, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "profile-gen"})
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch():
    login = CFG["login"]
    user = get(f"{API}/users/{login}")
    repos = [r for r in get(f"{API}/users/{login}/repos?per_page=100&type=owner")
             if not r["fork"] and not r["archived"] and r["name"] not in CFG["skip_repos"]]

    langs = {}
    for r in repos:
        for name, size in get(r["languages_url"]).items():
            langs[name] = langs.get(name, 0) + size

    pinned = []
    if TOKEN:
        q = ('{user(login:"%s"){pinnedItems(first:6,types:REPOSITORY){nodes{... on Repository'
             '{name url description stargazerCount primaryLanguage{name}}}}}}' % login)
        try:
            nodes = get(f"{API}/graphql", json.dumps({"query": q}).encode())["data"]["user"]["pinnedItems"]["nodes"]
            pinned = [{"name": n["name"], "url": n["url"], "description": n["description"],
                       "stars": n["stargazerCount"],
                       "lang": (n["primaryLanguage"] or {}).get("name")} for n in nodes]
        except Exception as e:  # pinned repos are a nice-to-have
            print("pinned repos unavailable:", e)
    if not pinned:  # fallback until repos are pinned on the profile
        best = sorted(repos, key=lambda r: (r["stargazers_count"], r["pushed_at"]), reverse=True)
        pinned = [{"name": r["name"], "url": r["html_url"], "description": r["description"],
                   "stars": r["stargazers_count"], "lang": r["language"]} for r in best]
    return user, repos, langs, pinned[: CFG["projects_limit"]]


# ---------------------------------------------------------------- SVG helpers
STYLE = """
  text{font-family:%s;}
  .in{opacity:0;animation:in .28s ease-out forwards;}
  .grow{transform:scaleX(0);transform-box:fill-box;transform-origin:left;animation:grow 1s cubic-bezier(.2,.8,.2,1) forwards;}
  .cur{animation:blink 1.1s steps(1) infinite;}
  @keyframes in{to{opacity:1;}}
  @keyframes grow{to{transform:scaleX(1);}}
  @keyframes blink{50%%{opacity:0;}}
  @media (prefers-reduced-motion:reduce){.in,.grow{animation:none;opacity:1;transform:none;}}
""" % FONT


def window(w, h, title, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title)}">
<style>{STYLE}</style>
<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" fill="{BG}" stroke="{BORDER}"/>
<path d="M12.5 .5h{w-25}a12 12 0 0 1 12 12v21.5h-{w-1}v-21.5a12 12 0 0 1 12-12z" fill="{BAR}"/>
<line x1="1" y1="34.5" x2="{w-1}" y2="34.5" stroke="{BORDER}"/>
<circle cx="22" cy="17.5" r="6" fill="#ff5f57"/><circle cx="42" cy="17.5" r="6" fill="#febc2e"/><circle cx="62" cy="17.5" r="6" fill="#28c840"/>
<text x="{w/2}" y="22" text-anchor="middle" font-size="12" fill="{DIM}">{escape(title)}</text>
{body}
</svg>
"""


def prompt(x, y, cmd, start, user="andrey"):
    """`andrey@astana ~ % cmd` where the command is typed character by character."""
    host = CFG["host"]
    out = [f'<text x="{x}" y="{y}" font-size="13">'
           f'<tspan fill="{GREEN}">{user}@{host}</tspan><tspan fill="{CYAN}"> ~</tspan>'
           f'<tspan fill="{FG}"> % </tspan>']
    for i, ch in enumerate(cmd):
        out.append(f'<tspan class="in" style="animation-delay:{start + i * 0.07:.2f}s" fill="{FG}">{escape(ch)}</tspan>')
    out.append("</text>")
    return "".join(out), start + len(cmd) * 0.07


# ---------------------------------------------------------------- header.svg
def header(user, repos):
    W, PX, LH, CW = 960, 24, 9.3, 5.4
    rows, cols = PORTRAIT["rows"], PORTRAIT["cols"]
    top = 80
    H = int(top + rows * LH + 46)
    parts = []

    p, t = prompt(PX, 60, "whoami", 0.35)
    parts.append(p)

    # coloured ASCII portrait, revealed top to bottom
    t0 = t + 0.25
    for i, runs in enumerate(PORTRAIT["lines"]):
        y = top + i * LH
        spans = "".join(
            f'<tspan fill="{c}">{escape(s)}</tspan>' if c else escape(s) for s, c in runs)
        parts.append(f'<text class="in" style="animation-delay:{t0 + i * 0.028:.3f}s" x="{PX}" y="{y:.1f}" '
                     f'font-size="9" textLength="{cols * CW:.0f}" lengthAdjust="spacingAndGlyphs" '
                     f'xml:space="preserve">{spans}</text>')

    # neofetch-style facts on the right
    rx, ry, step = PX + cols * CW + 36, top + 40, 27
    since = user["created_at"][:4]
    lines = [
        f'<tspan fill="{CYAN}" font-weight="700">{CFG["login"].lower()}</tspan><tspan fill="{FG}">@</tspan>'
        f'<tspan fill="{CYAN}" font-weight="700">github</tspan>',
        f'<tspan fill="{DIM}">{"─" * 30}</tspan>',
        f'<tspan fill="{FG}" font-weight="700">{escape(CFG["name"])}</tspan>',
        "",
    ]
    for k, v in CFG["facts"]:
        lines.append(f'<tspan fill="{MAGENTA}">{escape(k):<7}</tspan><tspan fill="{FG}">{escape(v)}</tspan>')
    lines += ["",
              f'<tspan fill="{YELLOW}">github </tspan><tspan fill="{FG}">since {since} · '
              f'{len(repos)} public repos · {user["followers"]} followers</tspan>',
              ""]
    lt = t0 + 0.4
    for i, ln in enumerate(lines):
        if ln:
            parts.append(f'<text class="in" style="animation-delay:{lt + i * 0.1:.2f}s" x="{rx}" '
                         f'y="{ry + i * step}" font-size="14" xml:space="preserve">{ln}</text>')
    # colour blocks, the neofetch signature
    by = ry + len(lines) * step - 14
    for j, c in enumerate(["#ff7b72", GREEN, YELLOW, "#58a6ff", MAGENTA, CYAN, FG, DIM]):
        parts.append(f'<rect class="in" style="animation-delay:{lt + len(lines) * 0.1 + j * 0.05:.2f}s" '
                     f'x="{rx + j * 30}" y="{by}" width="26" height="16" rx="3" fill="{c}"/>')

    # idle prompt with a blinking cursor
    end = max(t0 + rows * 0.028, lt + len(lines) * 0.1) + 0.3
    p, _ = prompt(PX, H - 20, "", end)
    parts.append(f'<g class="in" style="animation-delay:{end:.2f}s">{p}'
                 f'<rect class="cur" x="{PX + 18 * 7.8:.0f}" y="{H - 33}" width="8" height="16" fill="{FG}"/></g>')
    return window(W, H, f"{CFG['login'].lower()}@{CFG['host']}: ~ — whoami", "\n".join(parts))


# ---------------------------------------------------------------- langs.svg
def langs_svg(langs, n_repos, today):
    W = 960
    total = sum(langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)
    shown = top[:6]
    rest = sum(v for _, v in top[6:])
    if rest:
        shown.append(("other", rest))
    H = 104 + len(shown) * 30 + 30
    parts = []
    p, t = prompt(28, 60, "./langs.sh --public", 0.3)
    parts.append(p)
    bx, bw = 170, 640
    for i, (name, size) in enumerate(shown):
        y = 96 + i * 30
        pct = size / total * 100
        d = t + 0.3 + i * 0.12
        col = LANG_COLORS.get(name, DIM)
        parts.append(f'<g class="in" style="animation-delay:{d:.2f}s">'
                     f'<text x="44" y="{y + 12}" font-size="14" fill="{FG}">{escape(name)}</text>'
                     f'<rect x="{bx}" y="{y}" width="{bw}" height="16" rx="4" fill="{BAR}"/>'
                     f'<rect class="grow" style="animation-delay:{d:.2f}s" x="{bx}" y="{y}" '
                     f'width="{max(4, bw * pct / 100):.1f}" height="16" rx="4" fill="{col}"/>'
                     f'<text x="{bx + bw + 20}" y="{y + 12}" font-size="14" fill="{DIM}">{pct:5.1f}%</text></g>')
    parts.append(f'<text class="in" style="animation-delay:{t + 1.2:.2f}s" x="44" y="{H - 22}" font-size="12" '
                 f'fill="{DIM}"># bytes of code across {n_repos} public repos · updated {today}</text>')
    return window(W, H, "langs.sh", "\n".join(parts))


# ---------------------------------------------------------------- README.md
def readme(pinned):
    login = CFG["login"]
    badges = " ".join(
        f'<a href="{url}"><img src="https://img.shields.io/badge/{name}-{color}?style=for-the-badge&logo={logo}&logoColor=white" alt="{name}"/></a>'
        for name, url, color, logo in CFG["links"])
    about = "\n".join(f"- {line}" for line in CFG["about"])
    rows = "\n".join(
        f"| [**{p['name']}**]({p['url']}) | {p['lang'] or '—'} | {p['description'] or '—'} | {p['stars'] or ''} |"
        for p in pinned)
    return f"""<!-- Generated by profile/gen.py. Edit profile/config.json instead of this file. -->
<div align="center">

<img src="assets/header.svg" width="100%" alt="Terminal window: whoami prints an ASCII portrait of {escape(CFG['name'])} and a short profile"/>

{badges}

</div>

### about

{about}

### projects

| repo | lang | what | ★ |
|---|---|---|---|
{rows}

<img src="assets/langs.svg" width="100%" alt="Languages across public repositories of {login}"/>
"""


def main():
    user, repos, langs, pinned = fetch()
    today = dt.date.today().isoformat()
    (ROOT / "assets").mkdir(exist_ok=True)
    (ROOT / "assets/header.svg").write_text(header(user, repos))
    (ROOT / "assets/langs.svg").write_text(langs_svg(langs, len(repos), today))
    (ROOT / "README.md").write_text(readme(pinned))
    print(f"ok: {len(repos)} repos, {len(langs)} languages, projects: {[p['name'] for p in pinned]}")


if __name__ == "__main__":
    main()
