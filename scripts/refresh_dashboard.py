"""Refresh the two dashboard images from the public GitHub contribution calendar."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
import json
import re

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github-contributions-api.jogruber.de/v4/NotDimension?y=last"

def calculate(payload, today):
    days = {}
    for item in payload["contributions"]:
        day = date.fromisoformat(item["date"])
        count = item["count"]
        if type(count) is not int or count < 0:
            raise ValueError("Invalid contribution count")
        if today - timedelta(days=364) <= day <= today and count >= 0:
            days[day] = count
    if not days:
        raise ValueError("Contribution data is empty; retaining previous dashboard")
    if len(days) != 365:
        raise ValueError("Incomplete contribution calendar; retaining previous dashboard")
    total = sum(days.values())
    longest = run = 0
    previous = None
    for day, count in sorted(days.items()):
        if count:
            run = run + 1 if previous == day - timedelta(days=1) else 1
            longest = max(longest, run)
            previous = day
        else:
            run = 0
            previous = None
    day = today if days.get(today, 0) else today - timedelta(days=1)
    current = 0
    while days.get(day, 0):
        current += 1
        day -= timedelta(days=1)
    return {"stat-total": f"{total:,}", "stat-current": str(current),
            "stat-longest": str(longest), "stat-date": f"Public GitHub activity · {today.strftime('%d %b %Y')}"}

def render(svg, values):
    for key, value in values.items():
        pattern = r'(<text\b[^>]*\bid="' + re.escape(key) + r'"[^>]*>)[^<]*(</text>)'
        svg, count = re.subn(pattern, lambda m: m[1] + value + m[2], svg)
        if count != 1:
            raise ValueError(f"Expected exactly one {key} field, got {count}")
    return svg

def render_heatmap(svg, payload, today, mode):
    from html import escape
    counts = {date.fromisoformat(item["date"]): int(item["count"]) for item in payload["contributions"]}
    palette = ["#393735", "#69512A", "#9A7028", "#CC982C", "#F2C64C"] if mode == "dark" else ["#E9E1E4", "#E6C895", "#CB994D", "#A96D1B", "#7D4C10"]
    start = today - timedelta(days=364)
    start -= timedelta(days=(start.weekday() + 1) % 7)
    squares = []
    for i in range((today - start).days + 1):
        day = start + timedelta(days=i)
        if day < today - timedelta(days=364):
            continue
        count = counts.get(day)
        if count is None:
            continue
        level = 0 if count == 0 else 1 if count < 4 else 2 if count < 8 else 3 if count < 16 else 4
        x = 46 + (i // 7) * 19
        y = 542 + (i % 7) * 15
        label = escape(f"{day.isoformat()}: {count} contributions")
        squares.append(f'<rect x="{x}" y="{y}" width="15" height="12" rx="2" fill="{palette[level]}" data-theme-fill="heat{level}"><title>{label}</title></rect>')
    replacement = '<g id="heatmap">' + "".join(squares) + '</g>'
    svg, n = re.subn(r'<g id="heatmap">[\s\S]*?</g>', lambda _: replacement, svg)
    if n != 1:
        raise ValueError("Missing contribution heatmap")
    return svg

def main():
    req = Request(URL, headers={"Accept": "application/json", "User-Agent": "NotDimension-profile-dashboard"})
    with urlopen(req, timeout=25) as response:
        payload = json.load(response)
    today = datetime.now(timezone.utc).date()
    values = calculate(payload, today)
    files = [ROOT / "assets" / f"dashboard-{mode}.svg" for mode in ("dark", "light")]
    rendered = [(p, render_heatmap(render(p.read_text(encoding="utf-8"), values), payload, today, "dark" if p.stem.endswith("dark") else "light")) for p in files]
    for p, svg in rendered:
        p.write_text(svg, encoding="utf-8")
    print(values)

if __name__ == "__main__":
    main()
