# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Скрипты страницы должны разбираться: 15.12.2026 из-за кавычек в строке таблица «Every token» была пустой."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PAGE = (Path(__file__).resolve().parents[1] / "docs" / "index.html").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="node is needed to parse the scripts")
def test_inline_scripts_parse(tmp_path):
    for i, code in enumerate(re.findall(r"<script>(.*?)</script>", PAGE, re.S)):
        f = tmp_path / f"s{i}.js"; f.write_text(code, encoding="utf-8")
        r = subprocess.run([shutil.which("node"), "--check", str(f)], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stderr[:400]


def test_links_on_the_page_have_targets():
    for a in re.findall(r'href="#([\w-]+)"', PAGE):
        assert f'id="{a}"' in PAGE, a
