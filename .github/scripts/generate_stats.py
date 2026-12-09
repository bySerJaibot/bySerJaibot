import json
import os
import urllib.request

USERNAME = os.environ.get("GITHUB_ACTOR", "bySerJaibot")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_PATH = os.path.join("assets", "stats.svg")
EXCLUDED_REPOS = {
    r.strip().strip('"').strip("'").lower().split("/")[-1]
    for r in os.environ.get("EXCLUDED_REPOS", "").split(",")
    if r.strip()
}


def graphql(query: str, variables: dict) -> dict:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "bySerJaibot-stats-generator",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_stats(username: str) -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        contributionsCollection {
          totalCommitContributions
          restrictedContributionsCount
        }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
          nodes {
            name
            stargazerCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
          }
        }
      }
    }
    """
    data = graphql(query, {"login": username})["data"]["user"]
    repos = [
        r for r in data["repositories"]["nodes"]
        if r["name"].lower() not in EXCLUDED_REPOS
    ]
    stars = sum(r["stargazerCount"] for r in repos)
    commits = (
        data["contributionsCollection"]["totalCommitContributions"]
        + data["contributionsCollection"]["restrictedContributionsCount"]
    )

    lang_sizes = {}
    for r in repos:
        for edge in r["languages"]["edges"]:
            name = edge["node"]["name"]
            lang_sizes[name] = lang_sizes.get(name, 0) + edge["size"]

    total_size = sum(lang_sizes.values()) or 1
    top_langs = sorted(lang_sizes.items(), key=lambda x: x[1], reverse=True)[:4]
    top_langs_pct = [(name, round((size / total_size) * 100, 1)) for name, size in top_langs]

    return {
        "repos": len(repos),
        "stars": stars,
        "commits": commits,
        "followers": data["followers"]["totalCount"],
        "top_langs": top_langs_pct,
    }


def render_svg(stats: dict) -> str:
    lang_bars = []
    y = 148
    for idx, (name, pct) in enumerate(stats["top_langs"]):
        bar_w = max(8, int((pct / 100) * 320))
        delay = idx * 0.25
        lang_bars.append(
            f'<text x="380" y="{y}" class="mono label">{name}</text>'
            f'<text x="768" y="{y}" text-anchor="end" class="mono dim">{pct}%</text>'
            f'<rect x="380" y="{y + 6}" width="388" height="8" rx="2" fill="#041407" stroke="#008f11" stroke-width="0.6"/>'
            f'<rect x="380" y="{y + 6}" width="{bar_w}" height="8" rx="2" fill="#00ff41">'
            f'<animate attributeName="width" from="0" to="{bar_w}" dur="1.2s" begin="{delay}s" fill="freeze"/>'
            f"</rect>"
        )
        y += 30

    langs_svg = "\n  ".join(lang_bars) if lang_bars else '<text x="380" y="160" class="mono dim">No language data</text>'

    return f"""<svg width="800" height="270" viewBox="0 0 800 270" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>
  <style>
    .mono {{ font-family: "JetBrains Mono", "Fira Code", Consolas, monospace; }}
    .cmd {{ font-size: 13px; fill: #00ff41; }}
    .dim {{ font-size: 12px; fill: #008f11; }}
    .label {{ font-size: 13px; fill: #00ff41; }}
    .val {{ font-size: 20px; font-weight: 700; fill: #00ff41; }}
    .section {{ font-size: 12px; fill: #008f11; letter-spacing: 1px; }}
  </style>

  <rect width="800" height="270" rx="10" fill="#000000" stroke="#008f11" stroke-width="1.2"/>
  <text x="20" y="26" class="mono cmd">$ gh stats --user {USERNAME} --theme matrix</text>
  <text x="780" y="26" text-anchor="end" class="mono dim">[LIVE_SYNC]</text>
  <line x1="16" y1="38" x2="784" y2="38" stroke="#008f11" stroke-width="1" opacity="0.4"/>

  <text x="24" y="64" class="mono section">// SYSTEM_METRICS</text>

  <rect x="24" y="78" width="155" height="72" rx="6" fill="#030a04" stroke="#008f11" stroke-width="1"/>
  <text x="38" y="102" class="mono dim">COMMITS (1Y)</text>
  <text x="38" y="132" class="mono val" filter="url(#glow)">{stats["commits"]}</text>

  <rect x="193" y="78" width="155" height="72" rx="6" fill="#030a04" stroke="#008f11" stroke-width="1"/>
  <text x="207" y="102" class="mono dim">STARS</text>
  <text x="207" y="132" class="mono val" filter="url(#glow)">{stats["stars"]}</text>

  <rect x="24" y="164" width="155" height="72" rx="6" fill="#030a04" stroke="#008f11" stroke-width="1"/>
  <text x="38" y="188" class="mono dim">REPOSITORIES</text>
  <text x="38" y="218" class="mono val" filter="url(#glow)">{stats["repos"]}</text>

  <rect x="193" y="164" width="155" height="72" rx="6" fill="#030a04" stroke="#008f11" stroke-width="1"/>
  <text x="207" y="188" class="mono dim">FOLLOWERS</text>
  <text x="207" y="218" class="mono val" filter="url(#glow)">{stats["followers"]}</text>

  <text x="380" y="64" class="mono section">// TOP_LANGUAGES</text>
  <line x1="380" y1="78" x2="768" y2="78" stroke="#008f11" stroke-width="1" opacity="0.3"/>
  <text x="380" y="106" class="mono dim">Language distribution across owned repos:</text>

  {langs_svg}
</svg>
"""


def main():
    stats = fetch_stats(USERNAME)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(render_svg(stats))


if __name__ == "__main__":
    main()
