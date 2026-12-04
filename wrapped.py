#!/usr/bin/env python3
"""Claude Code Wrapped: your year in Claude Code, from the data already on your machine.

  python3 wrapped.py                 analyze ~/.claude, build the page and open it
  python3 wrapped.py --name Ana --lang en
  python3 wrapped.py --demo          build the demo with made-up data
  python3 wrapped.py --no-open       build without opening a browser
  python3 wrapped.py --site          build the public demo site into site/

Every other option is passed to scripts/analyze.py (see --help there).
Nothing is uploaded anywhere: the result is one HTML file in dist/.
"""
import os
import subprocess
import sys
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = "https://github.com/aaangelmartin/claude-code-wrapped"


def run(script, *args):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", script), *args])
    if r.returncode:
        sys.exit(r.returncode)


def main():
    argv = sys.argv[1:]
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return
    open_it = "--no-open" not in argv
    argv = [a for a in argv if a != "--no-open"]
    if "--site" in argv:  # the public demo served at wrapped.00b5e2.app
        out = os.path.join(ROOT, "site", "index.html")
        run("build.py", "--data", os.path.join(ROOT, "examples", "demo.json"), "--out", out, "--no-fonts", "--site", REPO)
        print(f"\nSite built: {out}")
        return
    if "--demo" in argv:
        out = os.path.join(ROOT, "dist", "demo.html")
        run("build.py", "--data", os.path.join(ROOT, "examples", "demo.json"), "--out", out, "--no-fonts")
    else:
        out = os.path.join(ROOT, "dist", "index.html")
        run("analyze.py", *argv)
        run("build.py", "--out", out)
    print(f"\nYour wrapped is ready: {out}")
    if open_it:
        webbrowser.open("file://" + out)


if __name__ == "__main__":
    main()
