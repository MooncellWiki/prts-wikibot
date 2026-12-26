"""条目页暗色区块落位（scripts/theme_apply.py）的单测。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from theme_apply import (
    _duel_channel_titlebar,
    _simple_collapse_styles,
    _simple_collapse_tpl,
    place_page_block,
)


def test_sub_page_block_glued_to_noinclude() -> None:
    out = place_page_block("正文\n<noinclude>\n{{导航}}\n</noinclude>\n", "a{}", sub=True)
    assert "</noinclude><noinclude>{{#widget:style|style=\n" in out


def test_sub_page_block_glued_to_content() -> None:
    out = place_page_block("{|\n|x\n|}\n\n", "a{}", sub=True)
    assert "|}<noinclude>{{#widget:style|style=\n" in out


def test_heading_at_page_end_keeps_its_line() -> None:
    out = place_page_block("|}\n====匿名信息====\n", "a{}", sub=True)
    assert "====匿名信息====\n<noinclude>{{#widget:style|style=\n" in out
    rerun = place_page_block(out, "b{}", sub=True)
    assert "====匿名信息====\n<noinclude>{{#widget:style|style=\n" in rerun


def test_rerun_removes_gap_from_old_placement() -> None:
    old = place_page_block("正文</noinclude>", "a{}", sub=True)
    gapped = old.replace("</noinclude><noinclude>", "</noinclude>\n<noinclude>", 1)
    out = place_page_block(gapped, "b{}", sub=True)
    assert "</noinclude><noinclude>{{#widget:style|style=\n" in out
    assert "\nb{}\n" in out and "a{}" not in out


def test_simple_collapse_tpl_and_styles_idempotent() -> None:
    tpl = (
        '<includeonly><div class="mw-customtoggle-1 simple-collapse-toggle '
        '{{{class|}}}">a</div><div class="mw-customtoggle-1 '
        'simple-collapse-toggle {{{class|}}}">b</div></includeonly>'
    )
    out = _simple_collapse_tpl(tpl)
    assert out is not None
    # 不能插 <templatestyles>（Flow 版头 模板:反馈与建议/描述 会把样式吐成正文）
    assert "<templatestyles" not in out
    # 空格必须在 #if 外面，防止类名粘连成 simple-collapse-togglesimple-collapse-custom
    assert "simple-collapse-toggle {{#if:" in out
    assert out.count("|simple-collapse-custom}}") == 2
    assert _simple_collapse_tpl(out) is None

    css = (
        "html.skin-theme-clientpref-night body .simple-collapse-toggle {\n"
        "\tbackground: #34373d !important;\n"
        "\tcolor: #f1f3f5 !important;\n"
        "\tborder: 1px solid #54595d;\n"
        "}\n\n"
        "html.skin-theme-clientpref-night body "
        ".simple-collapse-toggle .mw-collapsible-text,\n"
        "html.skin-theme-clientpref-night body .simple-collapse-toggle .mdi {\n"
        "\tcolor: #a7c0ff !important;\n"
        "}\n"
    )
    css_out = _simple_collapse_styles(css)
    assert css_out is not None
    assert ":not(.simple-collapse-custom)" in css_out
    assert _simple_collapse_styles(css_out) is None


def test_duel_channel_titlebar_idempotent() -> None:
    css = (
        "\nhtml.skin-theme-clientpref-night body .duel-channel-article "
        "{ background: #202122; }\n"
    )
    out = _duel_channel_titlebar(css)
    assert out.startswith(".duel-channel-article .titlebar { color: #fff; }\n")
    assert _duel_channel_titlebar(out) == out

