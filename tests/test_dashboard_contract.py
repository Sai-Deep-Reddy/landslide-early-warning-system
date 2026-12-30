"""Static dashboard checks, including JS parsing when Node is installed."""
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path
import pytest
PUBLIC_DIR = Path(__file__).resolve().parents[1] / "public"
PAGE = PUBLIC_DIR / "research-status.html"
INDEX_PAGE = PUBLIC_DIR / "index.html"
JS_MODULES = (PUBLIC_DIR / "api.js", PUBLIC_DIR / "app.js")

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.tabs = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.append(attrs["id"])
        if attrs.get("data-tab"):
            self.tabs.append(attrs["data-tab"])


def test_dashboard_structure_and_no_fake_values():
    html = PAGE.read_text(encoding="utf-8")
    parser = PageParser()
    parser.feed(html)
    assert len(parser.ids) == len(set(parser.ids))
    assert len(parser.tabs) == 5
    assert all(tab in parser.ids for tab in parser.tabs)
    assert "innerHTML" not in html
    assert "images.unsplash.com" not in html
    assert "Math.random" not in html
    for id_ in re.findall(r"\$\('([^']+)'\)", html):
        assert id_ in parser.ids, id_

    index_html = INDEX_PAGE.read_text(encoding="utf-8")
    index_parser = PageParser()
    index_parser.feed(index_html)
    assert len(index_parser.ids) == len(set(index_parser.ids))
    assert "innerHTML" not in index_html
    assert "images.unsplash.com" not in index_html
    assert "Math.random" not in index_html


def test_dashboard_javascript_syntax(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node unavailable; browser JavaScript remains unverified")
    html = PAGE.read_text(encoding="utf-8")
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    assert scripts
    file = tmp_path / "dashboard.js"
    file.write_text("\n".join(scripts), encoding="utf-8")
    result = subprocess.run([node, "--check", str(file)], capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    for js_file in JS_MODULES:
        assert js_file.is_file(), js_file
        mod_result = subprocess.run([node, "--check", str(js_file)], capture_output=True, text=True, timeout=30)
        assert mod_result.returncode == 0, mod_result.stderr
