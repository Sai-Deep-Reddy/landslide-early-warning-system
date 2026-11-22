"""Static dashboard checks, including JS parsing when Node is installed."""
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path
import pytest
PAGE = Path(__file__).resolve().parents[1] / "frontend" / "research-status.html"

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
