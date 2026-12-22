"""Draw one all-time coding graph (WakaTime history + Hackatime) in README.md.

WakaTime history is imported into Hackatime, so Hackatime alone holds the
combined data and nothing is counted twice.
"""

import json
import os
import re
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

API_URL = "https://hackatime.hackclub.com/api/v1/users/my/stats?features=languages"
README = "README.md"
SECTION = re.compile(
    r"(<!--START_SECTION:coding-->\n).*?(\n<!--END_SECTION:coding-->)", re.DOTALL
)
SINCE = "20 March 2023"  # first day of the WakaTime history
LANG_COUNT = 10
BAR_LENGTH = 25
# Keep the current graph if the new total is below this share of it, e.g. when
# the WakaTime import has not finished yet.
MIN_SHARE = 0.5


def fetch_stats(key):
    request = urllib.request.Request(
        API_URL,
        headers={"Authorization": f"Bearer {key}", "User-Agent": "tham9500-readme"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)["data"]


def duration(seconds):
    hours, minutes = divmod(int(seconds) // 60, 60)
    return f"{hours:,} hrs {minutes} mins"


def bar(percent):
    halves = min(round(percent / 100 * BAR_LENGTH * 2), BAR_LENGTH * 2)
    full, half = divmod(halves, 2)
    return "🟩" * full + "🟨" * half + "⬜" * (BAR_LENGTH - full - half)


def render(stats):
    languages = Counter()
    for item in stats["languages"]:
        languages[item["name"]] += item["total_seconds"]
    # Percentages are relative to the sum, so they add up to 100.
    total = sum(languages.values()) or 1
    top = [(n, s) for n, s in languages.most_common(LANG_COUNT) if s > 0]
    width = max((len(name) for name, _ in top), default=0)

    today = datetime.now(timezone(timedelta(hours=7))).strftime("%d %B %Y")
    lines = [
        f"From: {SINCE} - To: {today}",
        "",
        f"Total Time: {duration(stats['total_seconds'])}",
        "",
    ]
    for name, seconds in top:
        percent = seconds / total * 100
        lines.append(
            f"{name:<{width}}   {duration(seconds):<22}{bar(percent)}   {percent:05.2f} %"
        )
    return "\n```txt\n" + "\n".join(lines) + "\n```\n"


def main():
    key = os.environ.get("HACKATIME_API_KEY", "").strip()
    if not key:
        sys.exit("::error::Add the HACKATIME_API_KEY repository secret first.")

    with open(README, encoding="utf-8") as file:
        readme = file.read()
    section = SECTION.search(readme)
    if not section:
        sys.exit("::error::The coding section markers are missing from README.md.")

    stats = fetch_stats(key)
    new_hours = stats["total_seconds"] / 3600
    shown = re.search(r"Total Time: ([\d,]+) hrs", section.group(0))
    old_hours = int(shown.group(1).replace(",", "")) if shown else 0
    if new_hours < old_hours * MIN_SHARE and os.environ.get("FORCE") != "true":
        print(
            f"::warning::Hackatime has {new_hours:,.0f} hrs but the README shows "
            f"{old_hours:,} hrs. Kept the current graph; is the WakaTime import done?"
        )
        return

    block = section.group(1) + render(stats) + section.group(2)
    with open(README, "w", encoding="utf-8") as file:
        file.write(readme[: section.start()] + block + readme[section.end() :])


if __name__ == "__main__":
    main()
