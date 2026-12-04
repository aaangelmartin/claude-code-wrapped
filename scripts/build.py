#!/usr/bin/env python3
"""Inline a wrapped.json and Anthropic's fonts into src/index.html.

The Anthropic Sans and Serif fonts are proprietary. They ship inside the
Claude desktop app, so this script reads them from your own install at build
time and never copies them anywhere else. Without the app, the page falls
back to Source Serif 4 and Instrument Sans from Google Fonts.

Usage: python3 scripts/build.py [--data data/wrapped.json] [--out dist/index.html] [--no-fonts]
"""
import argparse
import base64
import glob
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FONT_DIRS = [
    "/Applications/Claude.app/Contents/Resources/fonts",
    os.path.expanduser("~/Applications/Claude.app/Contents/Resources/fonts"),
    *glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "AnthropicClaude", "app-*", "resources", "fonts")),
    *glob.glob("/usr/lib/claude*/resources/fonts"), *glob.glob("/opt/Claude*/resources/fonts"),
]
FONTS = [  # family, file pattern, style
    ("Anthropic Serif", "AnthropicSerif-Romans*", "normal"),
    ("Anthropic Serif", "AnthropicSerif-Italics*", "italic"),
    ("Anthropic Sans", "AnthropicSans-Romans*", "normal"),
    ("Anthropic Sans", "AnthropicSans-Italics*", "italic"),
]


def font_faces():
    for d in FONT_DIRS:
        if not os.path.isdir(d):
            continue
        faces = []
        for family, pattern, style in FONTS:
            hits = sorted(glob.glob(os.path.join(d, pattern)))
            if not hits:
                continue
            ext = os.path.splitext(hits[0])[1].lstrip(".").lower()
            fmt = {"ttf": "truetype", "otf": "opentype", "woff2": "woff2", "woff": "woff"}.get(ext, "truetype")
            mime = {"woff2": "font/woff2", "woff": "font/woff", "otf": "font/otf"}.get(ext, "font/ttf")
            b64 = base64.b64encode(open(hits[0], "rb").read()).decode()
            faces.append(f'@font-face{{font-family:"{family}";src:url(data:{mime};base64,{b64}) format("{fmt}");'
                         f"font-weight:300 800;font-style:{style};font-display:block}}")
        if faces:
            return faces
    return []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=os.path.join(ROOT, "data", "wrapped.json"))
    ap.add_argument("--out", default=os.path.join(ROOT, "dist", "index.html"))
    ap.add_argument("--no-fonts", action="store_true", help="skip Anthropic's fonts (use the free fallbacks)")
    ap.add_argument("--site", metavar="REPO_URL", help="public demo mode: add a Make yours link to this repo")
    args = ap.parse_args()

    faces = [] if args.no_fonts else font_faces()
    data = json.load(open(args.data, encoding="utf-8"))
    if args.site:
        data["site"] = {"repo": args.site}
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")  # never close the script tag
    tpl = open(os.path.join(ROOT, "src", "index.html"), encoding="utf-8").read()
    out = tpl.replace("/*__DATA__*/null", blob).replace("/*__FONTS__*/", "\n".join(faces))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(out)
    note = "Anthropic fonts from your Claude app" if faces else "fallback fonts" + ("" if args.no_fonts else " (Claude desktop app not found)")
    print(f"wrote {os.path.abspath(args.out)} ({len(out) // 1024} KB, {note})")


if __name__ == "__main__":
    main()
