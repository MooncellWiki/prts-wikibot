"""条目页暗色区块落位（scripts/theme_apply.py）的单测。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from theme_apply import (
    _duel_channel_titlebar,
    _event_shop_r2,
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


def test_event_shop_r2_preserves_gsub_and_is_idempotent() -> None:
    lua = (
        "local p = {}\n"
        "function p.list(frame)\n"
        '\tif import_func then\n\t\ttable.insert(res_table, list_func .. "\\n")\n'
        "\tend\n"
        "\ttable.insert(res_table, string.format("
        '\'{| class="wikitable logo eventshoplist" '
        'style="width:600px;max-width:100%%;"\\n\'))\n'
        '\t\t\t\tlocal style_text = ""\n'
        "\t\t\t\tif datum_table[3] or datum_table[4] then\n"
        '\t\t\t\t\tstyle_text = "style=\\"text-align:center;"\n'
        '\t\t\t\t\tif datum_table[3] then style_text = style_text..'
        '"background:"..datum_table[3]..";" end\n'
        '\t\t\t\t\tif datum_table[4] then style_text = style_text..'
        '"color:"..datum_table[4]..";" end\n'
        '\t\t\t\t\tstyle_text = style_text .."\\""\n'
        "\t\t\t\tend\n"
        "\t\t\tif datum_table[3] or datum_table[4] then\n"
        '\t\t\t\tlocal str = "|style=\\"text-align:center; "\n'
        '\t\t\t\tif datum_table[3] then str = str.."background:"..'
        'datum_table[3].."; " end\n'
        '\t\t\t\tif datum_table[4] then str = str.."color:"..'
        'datum_table[4]..";" end\n'
        '\t\t\t\tstr = str..string.format("\\" colspan=4|\'\'\'%s\'\'\'\\n", name)\n'
        '\t\t\tlocal str = "|__style__ __curColl__ colspan=4|%s\\n"\n'
        "\t\t\t--换行\n"
        "\t\t\tlocal str = '|-__style__ __curColl__\\n'\n"
        '\t\t\tif color~="" or textColor~="" then\n'
        '\t\t\t\tstr = str:gsub("__style__", string.format('
        '"style=\\"background:%s;color:%s\\"", colorTable[color] or color, '
        "textColor) )\n"
        "\t\t\telse\n"
        '\t\t\t\tstr = str:gsub("__style__ ", "")\n'
        "\t\t\tend\n"
        "end\n"
    )
    out = _event_shop_r2(lua)
    assert out is not None
    assert "EventShopList/styles.css" in out
    assert "width:min(600px, 100%%);max-width:100%%;" in out
    assert "eventshoplist-tone-onestar" in out
    assert "eventshoplist-section-title" in out
    assert "eventshoplist-fixed-light" in out
    assert 'str:gsub("__style__"' in out
    assert 'str:gsub("__curColl__"' in out
    assert _event_shop_r2(out) is None
