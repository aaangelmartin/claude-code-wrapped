# Claude Code Wrapped

<a href="https://aaangelmartin.com"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/aaangelmartin-ivory.svg"><img src="assets/aaangelmartin-ink.svg" alt="made by aaangelmartin" height="22"></picture></a>

Your year in Claude Code, as a story you can swipe through: tokens, the API bill you didn't pay, your model of the year, your streak, the hour you code, your top projects and languages, your word of the year, and a poster made for sharing.

It reads the data Claude Code already keeps on your machine (`~/.claude`) and builds one HTML file. **Nothing is uploaded anywhere.**

<img src="examples/poster.png" alt="The summary poster of a made-up user" width="320">

## Make yours

Paste this into Claude Code:

```
Make my Claude Code Wrapped: https://github.com/aaangelmartin/claude-code-wrapped
```

Or run it yourself. You need Python 3.9+ and nothing else:

```sh
git clone https://github.com/aaangelmartin/claude-code-wrapped claude-code-wrapped
cd claude-code-wrapped
python3 wrapped.py --name "Your name" --lang en    # or --lang es
```

Your wrapped opens in the browser. Swipe (or use ← →) to move, hold (or press space) to pause. The second-to-last screen is the poster; the last one has a button to download it as a 1080×1920 image, ready for a story or a post.

## If you are Claude

Someone asked you to make their Claude Code Wrapped with this link. Do this:

1. Clone this repository somewhere outside their projects, for example `~/claude-code-wrapped`. If it is already there, `git pull`.
2. Ask them two things in one question: the name to greet them with (default: their OS first name) and the language, `en` or `es` (default: their system language).
3. Run `python3 wrapped.py --name "<name>" --lang <en|es>` from the repository. It needs no dependencies and no network, apart from Google Fonts when the page opens.
4. Before they share it: the page shows their project folder names, the first prompt they wrote this year and the titles of recent conversations. Tell them that, and if a name is private, rebuild with `--rename folder=shown-name` (repeatable).
5. Tell them where the file is (`dist/index.html`), that it opened in their browser, that the poster is the second-to-last screen, and that the last screen downloads it as an image.

Don't upload, publish or send the generated file or `data/wrapped.json` anywhere: they hold the person's prompts and project names. If the Claude desktop app is installed, the page embeds Anthropic's fonts from it, which must not be redistributed either.

## Options

| Option | What it does |
| --- | --- |
| `--name Ana` | Name in the greeting and on the poster. Defaults to your OS first name. |
| `--lang en\|es` | Language of the page. Defaults to your system language. Numbers are always formatted in English. |
| `--year 2026` | Year to wrap. Defaults to the current year. |
| `--rename old=new` | Show a project folder under another name. Repeatable. |
| `--no-open` | Build without opening the browser. |
| `--demo` | Build `dist/demo.html` from made-up data in `examples/demo.json`. |

See a demo with made-up data at [wrapped.00b5e2.app](https://wrapped.00b5e2.app).

To keep your options, put them in `config.json` (git-ignored):

```json
{ "name": "Ana", "lang": "en", "rename": { "secret-client": "client work" } }
```

## Where the numbers come from

| File in `~/.claude` | Covers | Used for |
| --- | --- | --- |
| `stats-cache.json` | the whole year | tokens per model, sessions, messages, tool calls, longest session |
| `history.jsonl` | every prompt you typed | messages, projects, hours, weekdays, streak, word of the year, `/` commands |
| `projects/**/*.jsonl` | recent weeks only, since Claude Code cleans up old transcripts | tools, shell commands, languages, lines written, subagents |

- If `stats-cache.json` is missing, tokens are counted from the transcripts instead, so they only cover recent weeks.
- `/usage` entries are skipped: tools that poll it would otherwise dominate the count.
- The API cost is an estimate at public list prices ([platform.claude.com/docs/en/about-claude/pricing](https://platform.claude.com/docs/en/about-claude/pricing)), with cache writes priced as 1-hour writes, which is what Claude Code uses. It is not what you paid.
- Set `CLAUDE_CONFIG_DIR` if your Claude Code data lives somewhere other than `~/.claude`.

## Design

- Type: Anthropic Serif and Anthropic Sans. They are proprietary and ship inside the Claude desktop app, so `scripts/build.py` reads them from your own install at build time. Without the app, the page uses Source Serif 4 and Instrument Sans.
- Colour: claude.ai's palette: ivory `#faf9f5`, ink `#141413`, app dark `#262624`, clay `#d97757` and the warm grays.
- Pieces from Claude itself: the greeting and composer of claude.ai, chat bubbles, the Claude Code terminal with its spinner, the recents sidebar, the Claude spark and Clawd.
- Every screen fits on one screen, from a small phone to a desktop. Motion respects `prefers-reduced-motion`.

## Layout

```
wrapped.py            one command: analyze, build, open
scripts/analyze.py    ~/.claude -> data/wrapped.json
scripts/build.py      data + fonts + src/index.html -> dist/index.html
scripts/make_demo.py  writes examples/demo.json
src/index.html        the page template
examples/             demo data and the poster image above
site/                 the public demo at wrapped.00b5e2.app (python3 wrapped.py --site), with llms.txt
```

`data/`, `dist/` and `config.json` are git-ignored: they hold your prompts and project names.

## Made by

[aaangelmartin](https://aaangelmartin.com).

## Not affiliated with Anthropic

This is a fan project. Claude, Claude Code, the Claude logo and Clawd are trademarks of Anthropic. The fonts are Anthropic's and are never included in this repository.
