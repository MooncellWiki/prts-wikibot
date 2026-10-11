"""手机上仍把整页撑宽的几页（mobile-table 第四步之后剩下的，加上复测时新找到的两处）。

第四步的外壳只包了顶层表格，剩下的不是表格、或者表格写在缩进里：

- 缩进里的表（`: {|`、`:: {|`）：`岁的界园志异/藏钱木盒` 的「升级通宝」、`墟/PRTS御影手记` 的「最低兴味-倍率对照表」。
  外壳要另起一行，所以把 `:` 换成等价的 `<dl><dd>`（表格解析器对 `: {|` 输出的就是这个结构），里面包
  `<div class="ak-table-scroll" style="margin:0">`。旧皮肤不认这个类，外壳是个没有边距的普通块，渲染不变。
- `游戏数据基础` 的「拉力-位移近似对应表」：格子里的公式由 MathJax 在浏览器里排，第四步换进静态 HTML 量不出来。
- `沉沦者的黑流树海/引擎配件目录` 的「零件清单」（`沉沦者的黑流树海` 用 `#lsth` 嵌）：`{{UnlockMobileImg}}` 让图标不缩，
  展开后 451px。同上包外壳。
- 「镜中集」的标题（`关卡一览/活动关卡`、`关卡一览/曲谱`、`关卡一览/曲谱/sandbox`）：`scaleX(1.2)` 放大的是整格宽的块，
  左右各伸出 10%，右边那截把手机整页撑宽 12–36px。块的宽度改成按文字（`width:max-content`）再居中，放大后的样子不变。
- `岁的界园志异/钱盒预览`：钱盒是定宽画布（最宽 600px，里面的通宝按百分比绝对定位，不能缩），外面包一层
  最宽 100% 的横向滚动；画布加 `vertical-align:top`，外层不多出行内空隙。边上的通宝伸出画布 2px，外层用 4px 内边距
  装下、-4px 外边距抵消，版面与原来相同、不裁东西。
- `模板:敌方情报pro`、`模板:敌人信息/level` 的文档示例：130px 的攻击范围图在固定布局的表格里伸出格子，
  文档框比正文栏窄，手机上整页被撑宽。只改文档示例（`敌方情报pro` 整个示例包一层横向滚动；`敌人信息/level` 已废弃，
  示例开头有段 SMW 警告文字，整个包起来会多出一段，只包攻击范围那一格），真实条目在 360 宽下放得下。

见 migration/mobile-table/README.md「第九步」。

    uv run python scripts/mobile_overflow_residual_apply.py --dry-run
    uv run python scripts/mobile_overflow_residual_apply.py --emit build/residual   # 导出改前 / 改后的 wikitext 供预演
    uv run python scripts/mobile_overflow_residual_apply.py
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config  # noqa: E402
from wikibot.wiki import Wiki  # noqa: E402

README = "见 prts-skin-migration/migration/mobile-table/README.md"
INDENT = "缩进里的表在手机上伸出正文栏：`:` 换成等价的 <dl><dd>，表格外面包横滑外壳（旧皮肤不认这个类，渲染不变）。"
WRAP = "手机上撑宽页面的表格包横滑外壳（旧皮肤不认这个类，渲染不变）。"
TITLE = "「镜中集」标题放大的是整格宽的块，手机上向右伸出、整页能横拖：块的宽度改成按文字、居中，放大后的样子不变。"
COIN = "钱盒是定宽画布，手机上撑宽页面：外面包一层最宽 100% 的横向滚动，画布本身不动。"
DOC = "文档示例里 130px 的攻击范围图伸出固定布局的表格，手机上整页被撑宽：示例外面包一层横向滚动。"
DOC_CELL = "文档示例里 130px 的攻击范围图伸出固定布局的表格，手机上整页被撑宽：攻击范围那一格包一层横向滚动。"

SCROLL = '<div class="ak-table-scroll">'
SCROLL_FLAT = '<div class="ak-table-scroll" style="margin:0">'
DOC_SCROLL = '<div style="overflow-x:auto">'


def table_after(head: str) -> str:
    """从表格开头（含）到这张表自己的 `|}`（不含嵌套表）。head 是正则片段，必须从行首开始。"""
    return head + r"\n(?:(?!\{\|).*\n)*?\|\}"


# 块的宽度改成按文字、居中：以格子中线为轴放大，文字位置与原来相同。不在标题格上 overflow:hidden，免得裁到「本章回想」角标的阴影
TITLE_OLD = '<div style="transform: scaleX(1.2) scaleY(0.9);"><big><big>镜中'
TITLE_NEW = '<div style="width:max-content;max-width:100%;margin:0 auto;transform: scaleX(1.2) scaleY(0.9);"><big><big>镜中'

# 页面 → [(摘要, 旧, 新, 命中次数)]；旧是 re.Pattern 时按正则替换（新里可用 \1）
EDITS: dict[str, list[tuple[str, str | re.Pattern[str], str, int]]] = {
    "岁的界园志异/藏钱木盒": [
        (
            INDENT,
            re.compile(
                "^: ("
                + table_after(
                    r'\{\| class="wikitable coppernav mw-collapsible-dark ro5-fragment-nav prts-table-dark" style="width:100px;[^\n]*\n'
                    r"!colspan=5\|\{\{color\|DeepGray\|升级通宝\}\}"
                )
                + ")$",
                re.M,
            ),
            f"<dl><dd>{SCROLL_FLAT}\n\\1\n</div></dd></dl>",
            1,
        )
    ],
    "墟/PRTS御影手记": [
        (
            INDENT,
            re.compile(
                "^:: ("
                + table_after(
                    r'\{\| class="wikitable mw-collapsible mw-collapsed" style="display:table;white-space:normal;text-align:center;margin-top:0;"\n'
                    r"\|-\n! colspan=8 \| 最低兴味-倍率对照表[^\n]*"
                )
                + ")$",
                re.M,
            ),
            f"<dl><dd><dl><dd>{SCROLL_FLAT}\n\\1\n</div></dd></dl></dd></dl>",
            1,
        )
    ],
    "游戏数据基础": [
        (
            WRAP,
            # 上面「推力-位移近似对应表」开头一字不差，但没有公式、放得下，只包「拉力」这张
            re.compile(
                r"^(====拉力-位移近似对应表====\n\*[^\n]*\n)("
                + table_after(
                    r'\{\|class="wikitable" style="width:min\(600px, 100%\); display:table; text-align:center; white-space:normal;"\n'
                    r"!力度减重量"
                )
                + ")$",
                re.M,
            ),
            f"\\1{SCROLL}\n\\2\n</div>",
            1,
        )
    ],
    "沉沦者的黑流树海/引擎配件目录": [
        (
            WRAP,
            # 外层表里嵌着三张折叠表，正好以两个 |} 收尾，紧接「加工品」一节
            re.compile(
                r'^(\{\| class="wikitable coppernav mw-collapsible mw-collapsed [^\n]*\n(?:.*\n)*?\|\}\n\|\})\n(==加工品==)$',
                re.M,
            ),
            f"{SCROLL}\n\\1\n</div>\n\\2",
            1,
        )
    ],
    "关卡一览/活动关卡": [(TITLE, TITLE_OLD, TITLE_NEW, 1)],
    "关卡一览/曲谱": [(TITLE, TITLE_OLD, TITLE_NEW, 1)],
    "关卡一览/曲谱/sandbox": [(TITLE, TITLE_OLD, TITLE_NEW, 1)],
    "岁的界园志异/钱盒预览": [
        (
            COIN,
            '<includeonly><span style="display:inline-block;position:relative;width:',
            # 边上几枚通宝因 translate(-50%,-50%) 取整伸出画布 2px：外层 4px 内边距装下它们，-4px 外边距抵消，版面不变
            '<includeonly><span style="display:inline-block;max-width:100%;overflow-x:auto;overflow-y:hidden;padding:4px;margin:-4px;">'
            '<span style="display:inline-block;position:relative;vertical-align:top;width:',
            1,
        ),
        (COIN, "\n</span></includeonly>", "\n</span></span></includeonly>", 1),
    ],
    "模板:敌方情报pro/doc": [
        (
            DOC,
            re.compile(r"^(\{\{敌方情报pro\n\|名称=“自在”\n\|级别=1\n(?:.*\n)*?\}\})$", re.M),
            f"{DOC_SCROLL}\n\\1\n</div>",
            1,
        )
    ],
    # 已废弃的模板，示例输出开头有一段 SMW 警告的行内文字，整个示例包起来会自成一段、多出 43px；只包攻击范围那一格
    "模板:敌人信息/level/doc": [(DOC_CELL, "|技能0范围={{攻击范围|x-6}}\n", f"|技能0范围={DOC_SCROLL}{{{{攻击范围|x-6}}}}</div>\n", 1)],
}

# 改完要清解析缓存的嵌入页
PURGE = ["沉沦者的黑流树海", "岁的界园志异", "岁的界园志异/深入探索", "模板:敌方情报pro", "模板:敌人信息/level"]

# 改过的标志：全部出现就跳过
MARKERS = {
    "岁的界园志异/藏钱木盒": [f"<dl><dd>{SCROLL_FLAT}\n{{| class=\"wikitable coppernav"],
    "墟/PRTS御影手记": [f"<dl><dd><dl><dd>{SCROLL_FLAT}\n"],
    "游戏数据基础": [f"====拉力-位移近似对应表====\n*以力学模型计算出的近似值。\n{SCROLL}\n"],
    "沉沦者的黑流树海/引擎配件目录": [f'{SCROLL}\n{{| class="wikitable coppernav'],
    "关卡一览/活动关卡": [TITLE_NEW],
    "关卡一览/曲谱": [TITLE_NEW],
    "关卡一览/曲谱/sandbox": [TITLE_NEW],
    "岁的界园志异/钱盒预览": ["padding:4px;margin:-4px;\"><span style=\"display:inline-block;position:relative;vertical-align:top;"],
    "模板:敌方情报pro/doc": [f"{DOC_SCROLL}\n{{{{敌方情报pro\n|名称=“自在”"],
    "模板:敌人信息/level/doc": [f"|技能0范围={DOC_SCROLL}{{{{攻击范围|x-6}}}}</div>"],
}


def rewrite(title: str, content: str) -> tuple[str, list[str]]:
    if all(m in content for m in MARKERS[title]):
        return content, []
    applied: list[str] = []
    for summary, old, new, count in EDITS[title]:
        if isinstance(old, re.Pattern):
            content, n = old.subn(new, content)
        else:
            n = content.count(old)
            content = content.replace(old, new)
        if n != count:
            raise SystemExit(f"{title} 的写法和脚本里记的不一样了（应命中 {count} 次，实际 {n} 次），人工看一下")
        if summary not in applied:
            applied.append(summary)
    return content, applied


def slug(title: str) -> str:
    return title.replace("/", "_").replace(":", "_")


async def apply(wiki: Wiki, title: str, *, dry_run: bool, emit: Path | None) -> bool:
    page = await wiki.read(title)
    if page.missing:
        raise SystemExit(f"{title} 不存在")
    content, applied = rewrite(title, page.content)
    if emit:
        for sub, text in (("before", page.content), ("after", content)):
            (emit / sub).mkdir(parents=True, exist_ok=True)
            (emit / sub / f"{slug(title)}.wiki").write_text(text, encoding="utf-8")
    if not applied:
        print(f"  = {title}: 已是目标状态，跳过")
        return False
    diff = difflib.unified_diff(
        page.content.split("\n"), content.split("\n"), f"{title} (old)", f"{title} (new)", lineterm="", n=0
    )
    print("\n".join(line[:200] for line in diff))
    if dry_run:
        print(f"  [dry-run] {title}（原 rev {page.revid}）")
        return False
    await wiki.edit(title, content, "".join(applied) + README, baserevid=page.revid, nocreate=True)
    print(f"  ✔ {title} 已写入（原 rev {page.revid}）")
    return True


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--emit", type=Path, help="把改前 / 改后的 wikitext 写到这个目录的 before/、after/ 下（隐含 --dry-run）")
    ap.add_argument("--only", help="只处理这些页面，用 | 隔开")
    ap.add_argument("-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml 先在沙箱演练")
    ns = ap.parse_args()
    dry_run = ns.dry_run or ns.emit is not None
    titles = ns.only.split("|") if ns.only else list(EDITS)

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=dry_run) as wiki:
        await wiki.login(*get_settings().require_credentials())
        wrote = [t for t in titles if await apply(wiki, t, dry_run=dry_run, emit=ns.emit)]
        if wrote:
            purged = await wiki.purge(PURGE + wrote, forcelinkupdate=False)
            print(f"  ✔ 已清 {purged} 页的解析缓存")


if __name__ == "__main__":
    asyncio.run(main())
