"""模板排版区块（scripts/template_modules_apply.py）的单测，不联网。"""

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from template_modules_apply import BLOCKS, CSS_DIR, remove, transform, upsert

NAMES = list(BLOCKS)
PAGE = (
    "/* 站内兜底 */\n.a {\n  color: red;\n}\n\n"
    "/* theme-os:begin 自动偏好 */\n.b {\n  color: blue;\n}\n/* theme-os:end */\n"
)


def test_blocks_go_before_theme_os_and_rerun_is_noop() -> None:
    once = transform(PAGE, NAMES)
    assert once.startswith("/* 站内兜底 */")
    assert once.rstrip().endswith("/* theme-os:end */")
    assert [once.count(f"layout:begin tpl-{n} ") for n in NAMES] == [1] * len(NAMES)
    assert transform(once, NAMES) == once


def test_rerun_replaces_only_its_own_block() -> None:
    page = transform(PAGE, NAMES)
    changed = upsert(page, "navbox", ".x {\n  margin: 0;\n}")
    assert ".x {\n  margin: 0;\n}" in changed
    assert (
        upsert(changed, "navbox", (CSS_DIR / "navbox.css").read_text("utf-8")) == page
    )


def test_single_block_and_remove_round_trip() -> None:
    page = transform(PAGE, ["enemy-table"])
    assert "tpl-enemy-table" in page
    assert "tpl-navbox" not in page
    assert remove(page, "enemy-table") == PAGE
    assert transform(transform(PAGE, NAMES), NAMES, drop=True) == PAGE


@pytest.mark.parametrize("name", NAMES)
def test_css_only_touches_arknights_skin(name: str) -> None:
    css = (CSS_DIR / f"{name}.css").read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    assert css.count("{") == css.count("}")
    assert "</" not in css
    heads = [h.strip() for h in re.findall(r"([^{}]+)\{", css)]
    rules = [h for h in heads if not h.startswith("@")]
    assert rules
    for head in rules:
        for selector in head.split(",\n"):
            assert selector.strip().startswith(".skin-arknights "), selector


def test_every_css_file_has_a_block() -> None:
    assert {p.stem for p in CSS_DIR.glob("*.css")} == set(NAMES)
