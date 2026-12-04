#!/usr/bin/env python3
"""Write examples/demo.json: a made-up year so the page can be shown without anyone's data."""
import datetime as dt
import json
import os
import random

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
R = random.Random(7)
YEAR = 2026
start, end = dt.date(YEAR, 2, 2), dt.date(YEAR, 12, 4)

daily = {}
d = start
while d <= end:
    busy = 0.82 if d.weekday() < 5 else 0.45
    if R.random() < busy:
        daily[d.isoformat()] = int(R.gauss(48, 26) * (1.6 if d.month in (9, 10) else 1)) + 4
    d += dt.timedelta(days=1)
daily["2026-10-17"] = 388  # launch day
prompts = sum(daily.values())
hours = [int(v) for v in [120, 70, 35, 14, 6, 4, 10, 40, 160, 380, 520, 560, 430, 470, 590, 640, 610, 520, 360, 300, 330, 380, 300, 210]]
scale = prompts / sum(hours)
hours = [round(h * scale) for h in hours]
months = [0] * 12
for k, v in daily.items():
    months[int(k[5:7]) - 1] += v
weekdays = [0] * 7
for k, v in daily.items():
    weekdays[dt.date.fromisoformat(k).weekday()] += v

models = [("claude-opus-5-5", "Opus 5.5", 6.1e9, (4, 8, 0.20, 20)), ("claude-sonnet-5-5", "Sonnet 5.5", 1.9e9, (2, 4, 0.10, 10)),
          ("claude-opus-5", "Opus 5", 0.7e9, (5, 10, 0.5, 25)), ("claude-haiku-5-5", "Haiku 5.5", 0.12e9, (0.1, 0.2, 0.01, 0.5))]
M = []
for mid, name, total, p in models:
    cr, cw, out = total * 0.962, total * 0.033, total * 0.0048
    inp = total - cr - cw - out
    cost = (inp * p[0] + cw * p[1] + cr * p[2] + out * p[3]) / 1e6
    M.append({"id": mid, "name": name, "total": int(total), "input": int(inp), "output": int(out),
              "cacheRead": int(cr), "cacheWrite": int(cw), "costUSD": round(cost, 2)})
tokens = {k: sum(m[k] for m in M) for k in ("total", "input", "output", "cacheRead", "cacheWrite")}

data = {
    "year": YEAR, "lang": "en", "user": {"name": "Ada"}, "generatedAt": f"{YEAR}-12-04T18:00",
    "firstSession": f"{YEAR}-02-02T09:12:00",
    "first": {"date": f"{YEAR}-02-02T09:12", "project": "tidepool",
              "text": "Set up a small Astro site for tidepool with a landing page, a docs section and a changelog that reads from our GitHub releases."},
    "totals": {"sessions": 312, "messages": 96410, "toolCalls": 61288, "prompts": prompts, "slashCommands": 214,
               "activeDays": len(daily), "projects": 23, "pasted": 141, "politePrompts": 388, "nightPrompts": sum(hours[:6]), "avgPromptChars": 142},
    "tokens": tokens, "costUSD": round(sum(m["costUSD"] for m in M), 2), "models": M,
    "streak": {"days": 34, "start": f"{YEAR}-09-08", "end": f"{YEAR}-10-11"},
    "topDay": {"date": f"{YEAR}-10-17", "prompts": 388, "project": "tidepool"},
    "longestSession": {"hours": 214.5, "messages": 2870, "start": f"{YEAR}-10-09T10:02:00Z"},
    "hours": hours, "weekdays": weekdays, "months": months,
    "dailyPrompts": daily,
    "dailyTokens": [{"date": f"{YEAR}-10-17", "total": 412000000}],
    "topProjects": [{"name": n, "prompts": p, "days": dd} for n, p, dd in [
        ("tidepool", 2410, 71), ("lumen-api", 1630, 48), ("field-notes", 1180, 39), ("orbit-cli", 860, 22),
        ("dotfiles", 540, 31), ("recipes-app", 410, 12), ("portfolio", 330, 15), ("kiln", 290, 9),
        ("advent-2026", 240, 6), ("scratch", 180, 20)]],
    "slash": [["/model", 61], ["/compact", 44], ["/resume", 38], ["/clear", 29], ["/review", 17]],
    "words": [[w, c] for w, c in [("ship", 742), ("tests", 611), ("deploy", 402), ("refactor", 388), ("looks", 360), ("great", 351),
        ("component", 330), ("error", 322), ("build", 318), ("page", 301), ("check", 296), ("docs", 280), ("api", 271),
        ("fix", 260), ("nice", 244), ("types", 231), ("schema", 219), ("design", 206), ("button", 198), ("release", 190),
        ("branch", 177), ("mobile", 170), ("cache", 161), ("perfect", 155)]],
    "transcripts": {
        "since": f"{YEAR}-09-30",
        "tools": [["Bash", 14210], ["Read", 6120], ["Edit", 3980], ["Write", 1410], ["Grep", 1260], ["WebSearch", 410], ["Agent", 180]],
        "bash": [["git", 3120], ["pnpm", 2410], ["rg", 1630], ["ls", 980], ["python3", 760], ["gh", 540]],
        "languages": [["TypeScript", 2140], ["Astro", 610], ["CSS", 420], ["Markdown", 390], ["Python", 210], ["Go", 140], ["Shell", 80]],
        "filesTouched": 1288, "linesWritten": 141260, "subagents": 180, "webCalls": 520,
        "titles": ["Fix flaky auth test", "Changelog from GitHub releases", "Dark mode tokens", "Migrate to pnpm workspaces",
                   "Rate limiter for lumen-api", "Orbit CLI install script", "Search page with Pagefind", "Ship tidepool v1",
                   "Recipe import from URLs", "Speed up CI cache", "Docs sidebar order", "Launch day checklist"],
    },
}
os.makedirs(os.path.join(ROOT, "examples"), exist_ok=True)
with open(os.path.join(ROOT, "examples", "demo.json"), "w", encoding="utf-8") as fh:
    json.dump(data, fh, ensure_ascii=False, indent=1)
print("wrote examples/demo.json")
