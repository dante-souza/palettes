#!/usr/bin/env python3
"""Static release validation; no application dependencies."""
from pathlib import Path
import json
import re
import subprocess
import tempfile
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parents[1]
HEX = re.compile(r"#[0-9A-Fa-f]{6}")
class Page(HTMLParser):
    def __init__(self, raw):
        super().__init__()
        self.ids = set()
        self.links = []
        self.scripts = []
        self.active = False
        self.feed(raw)
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "script" and a.get("type", "") not in ("application/json", "application/ld+json") and "src" not in a:
            self.scripts.append("")
            self.active = True
    def handle_data(self, data):
        if self.active:
            self.scripts[-1] += data
    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False

catalogs = sorted(ROOT.rglob("palettes.json"))
total = 0
for path in catalogs:
    raw = json.loads(path.read_text(encoding="utf-8"))
    themes = raw if isinstance(raw, list) else raw["themes"]
    assert themes, path
    assert len({t["id"] for t in themes}) == len(themes), path
    for theme in themes:
        colors = theme.get("colors") or theme.get("tokens")
        assert colors and all(HEX.fullmatch(v) for v in colors.values()), (path, theme["id"])
    total += len(themes)
assert len(catalogs) == 21, len(catalogs)
assert total == 126, total

portal = Page((ROOT / "index.html").read_text(encoding="utf-8"))
for link in portal.links:
    if not link.startswith(("#", "http:", "https:", "mailto:")):
        assert (ROOT / link).is_file(), link
editors = sorted(ROOT.rglob("palette.html")) + [ROOT / "tools/palette-factory.html"]
assert len(editors) == 22, len(editors)
for path in editors:
    raw = path.read_text(encoding="utf-8")
    page = Page(raw)
    assert {"copyCSS", "saveCSS", "copyJSON", "saveJSON", "saveHTML", "reset", "swatches"} <= page.ids, path
    assert "function exportHTML()" in raw, path
    assert page.scripts, path
for path in sorted(ROOT.rglob("*.html")):
    page = Page(path.read_text(encoding="utf-8"))
    for script in page.scripts:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".js", encoding="utf-8") as f:
            f.write(script)
            f.flush()
            subprocess.run(["node", "--check", f.name], check=True, capture_output=True)
print(f"OK: {total} themes, {len(catalogs)} catalogs, {len(editors)} editors/tools; portal links and inline JavaScript checked")
