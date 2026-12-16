import json
import os
import sys
import urllib.request
from datetime import datetime

COLORS = {
    "NONE": "#161b22",
    "FIRST_QUARTILE": "#0e4429",
    "SECOND_QUARTILE": "#006d32",
    "THIRD_QUARTILE": "#26a641",
    "FOURTH_QUARTILE": "#39d353",
}

MONTHS_PT = [
    "Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
    "Jul", "Ago", "Set", "Out", "Nov", "Dez",
]

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            contributionLevel
            date
            weekday
          }
        }
      }
    }
  }
}
"""


def fetch_calendar(username: str, token: str) -> dict:
    payload = json.dumps({"query": QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "contributions-svg-generator",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL error: {data['errors']}")

    return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def build_svg(calendar: dict) -> str:
    weeks = calendar["weeks"]
    total = calendar["totalContributions"]

    cell = 11
    gap = 3
    step = cell + gap
    left_pad = 44
    top_pad = 36
    right_pad = 20
    bottom_pad = 38

    grid_w = len(weeks) * step - gap
    grid_h = 7 * step - gap
    width = left_pad + grid_w + right_pad
    height = top_pad + grid_h + bottom_pad

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Quadro de contribuições no GitHub">',
        "  <style>",
        "    text { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; fill: #8b949e; }",
        "  </style>",
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="8" fill="#0d1117" stroke="#30363d" stroke-width="1"/>',
    ]

    # Month labels
    last_month = None
    last_label_x = -100
    for w_idx, week in enumerate(weeks):
        days = week["contributionDays"]
        if not days:
            continue
        first_date = datetime.strptime(days[0]["date"], "%Y-%m-%d")
        month = first_date.month
        x = left_pad + w_idx * step
        if month != last_month:
            if x - last_label_x >= step * 3:
                lines.append(f'  <text x="{x}" y="22" font-size="10">{MONTHS_PT[month - 1]}</text>')
                last_label_x = x
            last_month = month

    # Weekday labels
    for weekday_idx, label in ((1, "Seg"), (3, "Qua"), (5, "Sex")):
        y = top_pad + weekday_idx * step + 9
        lines.append(f'  <text x="14" y="{y}" font-size="10">{label}</text>')

    # Contribution squares
    for w_idx, week in enumerate(weeks):
        x = left_pad + w_idx * step
        for day in week["contributionDays"]:
            y = top_pad + day["weekday"] * step
            color = COLORS.get(day["contributionLevel"], COLORS["NONE"])
            count = day["contributionCount"]
            date_str = day["date"]
            plural = "contribuição" if count == 1 else "contribuições"
            lines.append(
                f'  <rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" ry="2" '
                f'fill="{color}" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1">'
                f"<title>{count} {plural} em {date_str}</title></rect>"
            )

    # Footer: total contributions + legend
    footer_y = top_pad + grid_h + 24
    total_label = f"{total} contribuição no último ano" if total == 1 else f"{total} contribuições no último ano"
    lines.append(f'  <text x="{left_pad}" y="{footer_y}" font-size="11">{total_label}</text>')

    legend_levels = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
    legend_right = width - right_pad
    mais_w = 26
    squares_w = len(legend_levels) * step - gap
    squares_start = legend_right - mais_w - 6 - squares_w
    menos_x = squares_start - 38

    lines.append(f'  <text x="{menos_x}" y="{footer_y}" font-size="10">Menos</text>')
    for idx, level in enumerate(legend_levels):
        lx = squares_start + idx * step
        ly = footer_y - 9
        lines.append(
            f'  <rect x="{lx}" y="{ly}" width="{cell}" height="{cell}" rx="2" ry="2" '
            f'fill="{COLORS[level]}" stroke="#ffffff" stroke-opacity="0.06" stroke-width="1"/>'
        )
    lines.append(f'  <text x="{squares_start + squares_w + 6}" y="{footer_y}" font-size="10">Mais</text>')

    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def main() -> None:
    output_path = sys.argv[1] if len(sys.argv) > 1 else "contributions-dark.svg"
    username = os.environ.get("GITHUB_USERNAME") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "otaviosrb"
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN environment variable is required")

    calendar = fetch_calendar(username, token)
    svg = build_svg(calendar)
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(svg)


if __name__ == "__main__":
    main()
