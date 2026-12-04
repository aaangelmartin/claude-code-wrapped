#!/usr/bin/env python3
"""Read your local Claude Code data in ~/.claude and write data/wrapped.json.

Nothing leaves your machine: this script only reads files and writes one JSON.

Sources:
  stats-cache.json   year-long aggregates (tokens per model, daily activity)
  history.jsonl      every prompt you typed, with project and timestamp
  projects/**.jsonl  full transcripts (Claude Code cleans up old ones, so these
                     only cover recent weeks)

Usage:
  python3 scripts/analyze.py [--name Ana] [--lang en|es] [--year 2026]
                             [--rename old-folder=shown-name ...]

Options can also live in config.json at the root of this repo (git-ignored):
  {"name": "Ana", "lang": "en", "rename": {"old-folder": "shown-name"}}
"""
import argparse
import collections
import datetime as dt
import glob
import json
import locale
import os
import re
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HOME = os.path.expanduser("~")
CLAUDE = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(HOME, ".claude")

# USD per million tokens: input, 1h cache write, cache read, output.
# Source: platform.claude.com/docs/en/about-claude/pricing (Claude Code writes 1h caches).
PRICES = {
    "claude-fable-5-2": (8, 16, 0.20, 40), "claude-mythos-5-2": (8, 16, 0.20, 40),
    "claude-fable-5-1": (10, 20, 0.25, 50), "claude-mythos-5-1": (10, 20, 0.25, 50),
    "claude-fable-5": (10, 20, 1, 50), "claude-mythos-5": (10, 20, 1, 50),
    "claude-opus-5-5": (4, 8, 0.20, 20), "claude-opus-5": (5, 10, 0.50, 25),
    "claude-opus-4-8": (5, 10, 0.50, 25), "claude-opus-4-7": (5, 10, 0.50, 25),
    "claude-opus-4-6": (5, 10, 0.50, 25), "claude-opus-4-5": (5, 10, 0.50, 25),
    "claude-opus-4-1": (15, 30, 1.50, 75), "claude-opus-4": (15, 30, 1.50, 75),
    "claude-sonnet-5-5": (2, 4, 0.10, 10), "claude-sonnet-5": (2, 4, 0.20, 10),
    "claude-sonnet-4-6": (3, 6, 0.30, 15), "claude-sonnet-4-5": (3, 6, 0.30, 15),
    "claude-sonnet-4": (3, 6, 0.30, 15),
    "claude-haiku-5-5": (0.10, 0.20, 0.01, 0.50), "claude-haiku-4-5": (1, 2, 0.10, 5),
}

LANG = {".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".jsx": "JavaScript",
        ".mjs": "JavaScript", ".cjs": "JavaScript", ".py": "Python", ".swift": "Swift", ".rs": "Rust",
        ".go": "Go", ".md": "Markdown", ".mdx": "Markdown", ".html": "HTML", ".css": "CSS",
        ".scss": "CSS", ".json": "JSON", ".sh": "Shell", ".zsh": "Shell", ".bash": "Shell",
        ".kt": "Kotlin", ".kts": "Kotlin", ".yml": "YAML", ".yaml": "YAML", ".toml": "TOML",
        ".sql": "SQL", ".astro": "Astro", ".vue": "Vue", ".svelte": "Svelte", ".java": "Java",
        ".rb": "Ruby", ".php": "PHP", ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++",
        ".hpp": "C++", ".cs": "C#", ".dart": "Dart", ".lua": "Lua", ".ex": "Elixir", ".exs": "Elixir",
        ".zig": "Zig", ".scala": "Scala", ".r": "R", ".m": "Objective-C", ".tf": "Terraform"}

# Harness plumbing, not work the user would recognise.
INTERNAL = {"SubagentHandback", "ToolSearch", "SendMessage", "TaskStop", "TaskOutput", "TodoWrite",
            "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "ExitPlanMode", "EnterPlanMode"}

STOP = set("""de la que el en y a los se del las un por con no una su para es al lo como más mas
pero sus le ya o este sí si porque esta entre cuando muy sin sobre también tambien me hasta hay donde quien
desde todo nos durante todos uno les ni contra otros ese eso ante ellos e esto mí antes algunos qué que
unos yo otro otras otra él tanto esa estos mucho quienes nada muchos cual poco ella estar estas algunas
algo nosotros mi mis tú te ti tu tus ellas os mío mía bien hacer ahora vale tiene haz pon mira quiero
tenemos va hace ver puedes cosas cosa aqui aquí ademas además solo luego debe decir todas mismo entonces
poder igual cada tener hecho usar sigue arriba cuenta está esta estan están
the to and of a in is it that for on this you with be are as i can if do not so have we my all
from what about just like make sure also then there their them they will would should could some
want need more when your into only than here each been were which these those other does dont don't
it's its can't cant lets let's please thanks thank okay yeah yes still very much really""".split())

POLITE = r"\b(por favor|porfa|gracias|please|thanks|thank you|ty)\b"


# ---------------------------------------------------------------- helpers
def price_for(model):
    return PRICES.get(re.sub(r"-\d{8}$", "", model))


def pretty_model(model):
    m = re.sub(r"-\d{8}$", "", model).replace("claude-", "")
    parts = m.split("-")
    return parts[0].capitalize() + (" " + ".".join(parts[1:]) if len(parts) > 1 else "")


def ts_local(value):
    if isinstance(value, (int, float)):
        return dt.datetime.fromtimestamp(value / 1000)
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)


def longest_streak(days):
    best = cur = 0
    best_end = prev = None
    for d in sorted(set(days)):
        cur = cur + 1 if prev and (d - prev).days == 1 else 1
        if cur > best:
            best, best_end = cur, d
        prev = d
    start = best_end - dt.timedelta(days=best - 1) if best_end else None
    return best, start, best_end


def default_name():
    """First name from the OS account, if there is one."""
    full = ""
    try:
        full = subprocess.run(["id", "-F"], capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    if not full:
        try:
            import pwd
            full = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0]
        except (ImportError, KeyError, AttributeError):
            full = ""
    return full.split()[0] if full.split() else ""


def default_lang():
    loc = os.environ.get("LC_ALL") or os.environ.get("LANG") or (locale.getlocale()[0] or "")
    return "es" if loc.lower().startswith("es") else "en"


def jsonl(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue
    except OSError:
        return


# ---------------------------------------------------------------- options
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--name", help="name shown in the greeting (default: your OS first name)")
ap.add_argument("--lang", choices=["en", "es"], help="language of the page (default: from $LANG)")
ap.add_argument("--year", type=int, help="year to wrap (default: this year)")
ap.add_argument("--rename", action="append", default=[], metavar="OLD=NEW",
                help="show a project folder under another name (repeatable)")
ap.add_argument("--out", default=os.path.join(ROOT, "data", "wrapped.json"))
args = ap.parse_args()

cfg = {}
cfg_path = os.path.join(ROOT, "config.json")
if os.path.exists(cfg_path):
    cfg = json.load(open(cfg_path, encoding="utf-8"))
NAME = args.name if args.name is not None else cfg.get("name", default_name())
LANG_UI = args.lang or cfg.get("lang") or default_lang()
YEAR = args.year or cfg.get("year") or dt.date.today().year
RENAME = dict(cfg.get("rename", {}))
RENAME.update(dict(r.split("=", 1) for r in args.rename if "=" in r))

if not os.path.isdir(CLAUDE):
    raise SystemExit(f"No Claude Code data found at {CLAUDE}. Use Claude Code for a while first.")


def rename(text):
    for old, new in RENAME.items():
        text = text.replace(old, new)
    return text


def project_name(path):
    if not path:
        return "?"
    path = path.rstrip("/\\")
    if path == HOME:
        return "~"
    base = os.path.basename(path) or path
    return RENAME.get(base, base)


# ---------------------------------------------------------------- stats-cache
stats_path = os.path.join(CLAUDE, "stats-cache.json")
stats = json.load(open(stats_path, encoding="utf-8")) if os.path.exists(stats_path) else {}
daily = [d for d in stats.get("dailyActivity", []) if d["date"].startswith(str(YEAR))]
usage = {m: dict(u) for m, u in stats.get("modelUsage", {}).items()}

# ---------------------------------------------------------------- history.jsonl
prompts = []
for o in jsonl(os.path.join(CLAUDE, "history.jsonl")):
    if "timestamp" not in o:
        continue
    t = ts_local(o["timestamp"])
    if t.year != YEAR:
        continue
    text = o.get("display", "") or ""
    if text.startswith("/usage"):  # often polled automatically, not typed
        continue
    prompts.append((t, text, o.get("project", ""), o.get("sessionId")))
prompts.sort(key=lambda p: p[0])
if not prompts:
    raise SystemExit(f"No prompts from {YEAR} in {CLAUDE}/history.jsonl.")

typed = [p for p in prompts if not p[1].startswith("/")]
slash = collections.Counter(p[1].split()[0] for p in prompts if p[1].startswith("/") and len(p[1]) > 1)
proj_prompts = collections.Counter(project_name(p[2]) for p in typed)
proj_days = collections.defaultdict(set)
for p in prompts:
    proj_days[project_name(p[2])].add(p[0].date())

hours = collections.Counter(p[0].hour for p in typed)
weekdays = collections.Counter(p[0].weekday() for p in typed)
months = collections.Counter(p[0].month for p in typed)
active_days = sorted({p[0].date() for p in prompts} | {dt.date.fromisoformat(d["date"]) for d in daily})
streak, streak_start, streak_end = longest_streak(active_days)
per_day = collections.Counter(p[0].date() for p in typed)
top_day, top_day_prompts = per_day.most_common(1)[0] if per_day else (prompts[0][0].date(), 0)

lengths = [len(p[1]) for p in typed if not p[1].startswith("[Pasted")]
pasted = sum(1 for p in typed if "[Pasted text" in p[1])
words = collections.Counter()
for p in typed:
    if p[1].startswith("[Pasted"):
        continue
    clean = re.sub(r"\[(image|pasted text)[^\]]*\]", " ", p[1].lower())
    clean = re.sub(r"https?://\S+|`[^`]*`|\S+/\S+", " ", clean)  # links, code, paths
    clean = clean.translate(str.maketrans("áéíóú", "aeiou"))
    for w in re.findall(r"[a-zñü]{4,}", clean):
        if w not in STOP:
            words[w] += 1

politeness = sum(1 for p in typed if re.search(POLITE, p[1], re.I))
night = sum(c for h, c in hours.items() if h < 6)
first = next((p for p in typed if not p[1].startswith("[Pasted") and len(p[1]) > 15), None)

sessions_span = collections.defaultdict(list)
for p in prompts:
    if p[3]:
        sessions_span[p[3]].append(p[0])

# ---------------------------------------------------------------- transcripts
tools, bash_cmds, exts = collections.Counter(), collections.Counter(), collections.Counter()
files_touched, titles, seen_msg = set(), [], set()
lines_written = subagents = web = 0
transcript_from = None
need_usage = not usage
day_tokens = collections.defaultdict(int)
for f in glob.glob(os.path.join(CLAUDE, "projects", "**", "*.jsonl"), recursive=True):
    is_sub = f"{os.sep}subagents{os.sep}" in f
    subagents += is_sub
    for o in jsonl(f):
        kind = o.get("type")
        if kind == "ai-title" and not is_sub:
            titles.append(o.get("aiTitle"))
            continue
        if kind != "assistant":
            continue
        ts = o.get("timestamp")
        t = ts_local(ts) if ts else None
        if t and t.year != YEAR:
            continue
        msg = o.get("message") or {}
        if t:
            transcript_from = min(transcript_from or t, t)
        if need_usage and msg.get("usage") and msg.get("id") not in seen_msg and not str(msg.get("model", "")).startswith("<"):
            seen_msg.add(msg.get("id"))
            u = msg["usage"]
            acc = usage.setdefault(msg.get("model", "unknown"), {"inputTokens": 0, "outputTokens": 0, "cacheReadInputTokens": 0, "cacheCreationInputTokens": 0})
            acc["inputTokens"] += u.get("input_tokens", 0) or 0
            acc["outputTokens"] += u.get("output_tokens", 0) or 0
            acc["cacheReadInputTokens"] += u.get("cache_read_input_tokens", 0) or 0
            acc["cacheCreationInputTokens"] += u.get("cache_creation_input_tokens", 0) or 0
            if t:
                day_tokens[t.date().isoformat()] += sum(u.get(k, 0) or 0 for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        for c in msg.get("content", []) or []:
            if not isinstance(c, dict) or c.get("type") != "tool_use":
                continue
            name = c.get("name", "?")
            inp = c.get("input") or {}
            if name not in INTERNAL:
                tools[name.split("__")[1] + " (MCP)" if name.startswith("mcp__") and name.count("__") >= 2 else name] += 1
            if name == "Bash":
                cmd = re.sub(r"^(cd \S+ &&\s*)", "", (inp.get("command") or "").strip())
                head = re.split(r"[\s;&|]+", cmd)[0] if cmd else ""
                if head and "/" not in head and head not in ("cd", "for", "if", "while", "do", "export"):
                    bash_cmds[head] += 1
            if name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
                fp = inp.get("file_path") or inp.get("notebook_path") or ""
                files_touched.add(fp)
                ext = os.path.splitext(fp)[1].lower()
                if ext in LANG:
                    exts[LANG[ext]] += 1
                body = inp.get("content") or inp.get("new_string") or ""
                lines_written += body.count("\n") + (1 if body else 0)
            if name in ("WebSearch", "WebFetch"):
                web += 1

# ---------------------------------------------------------------- models and cost
models = []
for model, u in usage.items():
    total = sum(u.get(k, 0) for k in ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens"))
    if not total:
        continue
    p = price_for(model)
    cost = None
    if p:
        cost = (u.get("inputTokens", 0) * p[0] + u.get("cacheCreationInputTokens", 0) * p[1]
                + u.get("cacheReadInputTokens", 0) * p[2] + u.get("outputTokens", 0) * p[3]) / 1e6
    models.append({"id": model, "name": pretty_model(model), "total": total,
                   "input": u.get("inputTokens", 0), "output": u.get("outputTokens", 0),
                   "cacheRead": u.get("cacheReadInputTokens", 0), "cacheWrite": u.get("cacheCreationInputTokens", 0),
                   "costUSD": round(cost, 2) if cost is not None else None})
models.sort(key=lambda m: -m["total"])
tokens = {k: sum(m[k] for m in models) for k in ("total", "input", "output", "cacheRead", "cacheWrite")}

# ---------------------------------------------------------------- output
ls = stats.get("longestSession") or {}
if not ls and sessions_span:
    ts_list = max(sessions_span.values(), key=lambda v: max(v) - min(v))
    ls = {"duration": (max(ts_list) - min(ts_list)).total_seconds() * 1000, "messageCount": len(ts_list),
          "timestamp": min(ts_list).isoformat()}
daily_tokens = [{"date": d["date"], "total": sum(d["tokensByModel"].values())}
                for d in stats.get("dailyModelTokens", []) if d["date"].startswith(str(YEAR))]
if not daily_tokens:
    daily_tokens = [{"date": k, "total": v} for k, v in sorted(day_tokens.items())]
top_day_project = collections.Counter(project_name(p[2]) for p in typed if p[0].date() == top_day).most_common(1)

data = {
    "year": YEAR,
    "lang": LANG_UI,
    "user": {"name": NAME},
    "generatedAt": dt.datetime.now().isoformat(timespec="minutes"),
    "firstSession": stats.get("firstSessionDate") or prompts[0][0].isoformat(),
    "first": {"date": first[0].isoformat(timespec="minutes"), "project": project_name(first[2]),
              "text": rename(first[1][:220])} if first else None,
    "totals": {
        "sessions": stats.get("totalSessions") or len(sessions_span),
        "messages": sum(d["messageCount"] for d in daily) or stats.get("totalMessages") or len(prompts),
        "toolCalls": sum(d["toolCallCount"] for d in daily) or sum(tools.values()),
        "prompts": len(typed), "slashCommands": sum(slash.values()),
        "activeDays": len(active_days), "projects": len(proj_prompts),
        "pasted": pasted, "politePrompts": politeness, "nightPrompts": night,
        "avgPromptChars": round(sum(lengths) / len(lengths)) if lengths else 0,
    },
    "tokens": tokens,
    "costUSD": round(sum(m["costUSD"] or 0 for m in models), 2),
    "models": models,
    "streak": {"days": streak, "start": str(streak_start), "end": str(streak_end)},
    "topDay": {"date": str(top_day), "prompts": top_day_prompts,
               "project": top_day_project[0][0] if top_day_project else "?"},
    "longestSession": {"hours": round(ls.get("duration", 0) / 3.6e6, 1), "messages": ls.get("messageCount") or 0,
                       "start": ls.get("timestamp") or prompts[0][0].isoformat()},
    "hours": [hours.get(h, 0) for h in range(24)],
    "weekdays": [weekdays.get(d, 0) for d in range(7)],
    "months": [months.get(m, 0) for m in range(1, 13)],
    "dailyPrompts": {str(k): v for k, v in sorted(per_day.items())},
    "dailyTokens": daily_tokens,
    "topProjects": [{"name": n, "prompts": c, "days": len(proj_days[n])} for n, c in proj_prompts.most_common(10)],
    "slash": slash.most_common(10),
    "words": words.most_common(30),
    "transcripts": {
        "since": transcript_from.date().isoformat() if transcript_from else None,
        "tools": tools.most_common(15), "bash": bash_cmds.most_common(12),
        "languages": exts.most_common(10), "filesTouched": len(files_touched),
        "linesWritten": lines_written, "subagents": subagents, "webCalls": web,
        "titles": list(dict.fromkeys(rename(t) for t in titles if t))[-40:],
    },
}
os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
with open(args.out, "w", encoding="utf-8") as fh:
    json.dump(data, fh, ensure_ascii=False, indent=1, default=str)
print(f"wrote {os.path.abspath(args.out)}")
