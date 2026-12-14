"""Refresh the two dashboard images from the public GitHub contribution calendar."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
import json
import re

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github-contributions-api.jogruber.de/v4/NotDimension"

def calculate(payload, today):
    days = {}
    for item in payload["contributions"]:
        day = date.fromisoformat(item["date"])
        count = int(item["count"])
        if day <= today and count >= 0:
            days[day] = count
    if not days or not any(days.values()):
        raise ValueError("Contribution data is empty; retaining previous dashboard")
    if max(days) < today - timedelta(days=2):
        raise ValueError("Contribution data is stale; retaining previous dashboard")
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

def main():
    req = Request(URL, headers={"Accept": "application/json", "User-Agent": "NotDimension-profile-dashboard"})
    with urlopen(req, timeout=25) as response:
        payload = json.load(response)
    values = calculate(payload, datetime.now(timezone.utc).date())
    files = [ROOT / "assets" / f"dashboard-{mode}.svg" for mode in ("dark", "light")]
    rendered = [(p, render(p.read_text(encoding="utf-8"), values)) for p in files]
    for p, svg in rendered:
        p.write_text(svg, encoding="utf-8")
    print(values)

if __name__ == "__main__":
    main()
