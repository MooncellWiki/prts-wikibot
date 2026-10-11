"""七个大模板的 {{#widget:style}} 搬进 TemplateStyles。见 migration/widget-style/README.md。

- 敌方情报 / 道具信息 / 干员密录 / 敌方情报pro：新建 模板:X/styles.css（源文件
  migration/widget-style/模板_X_styles.css），调用处换成 <templatestyles src="X/styles.css" />；
- 模组 / 敌人信息/levelcontent：已有样式页，且模板开头已无条件引入。把 CSS（源文件 *_styles.prepend.css）
  并到样式页最前面——原来微件的规则比样式页的低一级特异性，放前面，两边冲突时仍是样式页的赢——再删掉调用；
- 人员档案：唯一一条 span#Clerk-Files a.image img 选不中任何元素（MediaWiki 新的图片结构没有 a.image），
  核对后整段删掉，不建样式页。

源文件与模板里调用的 CSS 不一致（忽略空白；敌方情报那段先删掉 -webkit-overflow-scrolling）就停下，
说明线上改过，先更新源文件。先写样式页再改模板：模板引用了不存在的样式页时，TemplateStyles 会在正文里输出报错。
幂等：已是目标状态就跳过。

    uv run python scripts/widget_style_apply.py --dry-run                            # 只打印 diff
    uv run python scripts/widget_style_apply.py -c config.sandbox.toml --sync-live   # 沙箱：先把这几页同步成线上正文
    uv run python scripts/widget_style_apply.py -c config.sandbox.toml               # 沙箱演练
    uv run python scripts/widget_style_apply.py                                      # 线上落地
    … --only 敌方情报 --only 模组                                                     # 只做其中几个
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config
from wikibot.wiki import Page, Wiki

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "migration" / "widget-style"
LIVE_API = "https://prts.wiki/api.php"
README = "见 prts-skin-migration/migration/widget-style/README.md"

CALL = re.compile(r"\{\{\s*#widget\s*:\s*style\s*\|\s*style\s*=", re.IGNORECASE)


@dataclass(frozen=True)
class Target:
    name: str  # 模板名，不带名字空间
    prepend: bool = False  # 已有样式页：并到最前面
    drop: tuple[str, ...] = ()  # 搬之前从 CSS 里删掉的整行（去掉首尾空白后比较）
    dead: str = ""  # 调用里只有这段不起作用的 CSS：核对后整段删掉，不建样式页

    @property
    def template(self) -> str:
        return f"模板:{self.name}"

    @property
    def styles(self) -> str:
        return f"模板:{self.name}/styles.css"

    @property
    def tag(self) -> str:
        return f'<templatestyles src="{self.name}/styles.css" />'

    @property
    def source(self) -> Path:
        stem = "模板_" + self.name.replace("/", "_") + "_styles"
        return SRC / (stem + (".prepend.css" if self.prepend else ".css"))


TARGETS = (
    Target("敌方情报", drop=("-webkit-overflow-scrolling:touch;",)),
    Target("敌人信息/levelcontent", prepend=True),
    Target("道具信息"),
    Target("人员档案", dead="span#Clerk-Files a.image img{transform:rotate(270deg);}"),
    Target("模组", prepend=True),
    Target("干员密录"),
    Target("敌方情报pro"),
)


def squash(css: str) -> str:
    return re.sub(r"\s+", "", css)


def find_call(title: str, text: str) -> tuple[int, int, str]:
    """唯一一处 {{#widget:style|style=…}}：返回 (起, 止, CSS)。按 {{ / }} 配对找结尾。"""
    found = list(CALL.finditer(text))
    if len(found) != 1:
        raise SystemExit(
            f"{title}: 期望 1 处 {{{{#widget:style}}}}，实际 {len(found)} 处"
        )
    match = found[0]
    depth, pos = 1, match.end()
    while pos < len(text):
        if text.startswith("{{", pos):
            depth += 1
            pos += 2
        elif text.startswith("}}", pos):
            depth -= 1
            if depth == 0:
                return match.start(), pos + 2, text[match.end() : pos].strip()
            pos += 2
        else:
            pos += 1
    raise SystemExit(f"{title}: {{{{#widget:style}}}} 没有结尾")


def moved_css(target: Target, css: str) -> str:
    lines = css.split("\n")
    kept = [line for line in lines if line.strip() not in target.drop]
    if len(lines) - len(kept) != len(target.drop):
        raise SystemExit(f"{target.template}: 要删的行 {target.drop} 没找全")
    return "\n".join(kept)


def rewrite_template(target: Target, text: str) -> str:
    start, end, css = find_call(target.template, text)
    if target.dead:
        if squash(css) != squash(target.dead):
            raise SystemExit(
                f"{target.template}: 调用里的 CSS 不再只是 {target.dead}（线上改过？）"
            )
    else:
        source = target.source.read_text(encoding="utf-8").strip()
        if squash(moved_css(target, css)) != squash(source):
            raise SystemExit(
                f"{target.template}: 调用里的 CSS 和 {target.source.name} 对不上（线上改过？），先更新源文件"
            )
        if not target.prepend:
            return text[:start] + target.tag + text[end:]
        if target.tag not in text:
            raise SystemExit(f"{target.template}: 没有引入 {target.tag}")
    # 调用独占一行（或紧跟 <includeonly>）时连同行尾一起删，不留空行
    at_line_start = text[start - 1 : start] == "\n" or text[:start].endswith(
        "<includeonly>"
    )
    if at_line_start and text[end : end + 1] == "\n":
        end += 1
    return text[:start] + text[end:]


def rewrite_styles(target: Target, page: Page) -> str:
    source = target.source.read_text(encoding="utf-8").strip() + "\n"
    if not target.prepend:
        if not page.missing and squash(page.content) != squash(source):
            raise SystemExit(f"{target.styles} 已存在且内容不同，不覆盖")
        return source
    if page.missing:
        raise SystemExit(f"{target.styles} 不存在")
    if squash(page.content).startswith(squash(source)):
        return page.content
    return source + "\n" + page.content


def summaries(target: Target) -> tuple[str, str]:
    if target.dead:
        return (
            "",
            f"删掉 {{{{#widget:style}}}}：唯一一条 {target.dead.split('{')[0]} 选不中任何元素"
            f"（MediaWiki 新的图片结构没有 a.image），一直没生效。{README}",
        )
    if target.prepend:
        return (
            f"并入 模板:{target.name} 里 {{{{#widget:style}}}} 的样式，放在最前面。{README}",
            f"删掉 {{{{#widget:style}}}}，样式已并入 {target.name}/styles.css（模板开头已引入）。{README}",
        )
    extra = (
        "；删掉 -webkit-overflow-scrolling（TemplateStyles 不认，iOS 13 起已无效）"
        if target.drop
        else ""
    )
    return (
        f"从 模板:{target.name} 的 {{{{#widget:style}}}} 原样搬来{extra}。{README}",
        f"{{{{#widget:style}}}} 换成 {target.tag}，样式不变。{README}",
    )


def show_diff(title: str, old: str, new: str) -> None:
    diff = difflib.unified_diff(
        old.split("\n"),
        new.split("\n"),
        f"{title} (old)",
        f"{title} (new)",
        lineterm="",
        n=0,
    )
    print("\n".join(line[:300] for line in diff))


async def write(wiki: Wiki, page: Page, new: str, summary: str, dry_run: bool) -> bool:
    if not page.missing and page.content == new:
        print(f"  = {page.title}: 已是目标状态，跳过")
        return False
    show_diff(page.title, "" if page.missing else page.content, new)
    if dry_run:
        print(f"  [dry-run] {page.title}（r{page.revid}）")
        return True
    await wiki.edit(
        page.title,
        new,
        summary,
        baserevid=None if page.missing else page.revid,
        nocreate=not page.missing,
    )
    print(f"  ✔ {page.title} 已写入")
    return True


async def match_protection(wiki: Wiki, target: Target, dry_run: bool) -> None:
    """样式页的保护不低于模板本身：改样式页等于改所有嵌入页的外观。"""
    current = await wiki.protection([target.template, target.styles])
    want, have = current.get(target.template, {}), current.get(target.styles, {})
    if not want or have == want:
        return
    print(f"  保护 {target.styles}：{have or '无'} → {want}")
    await wiki.protect(
        target.styles, want, f"与 {target.template} 同级（样式由该模板引入）。{README}"
    )


async def sync_live(wiki: Wiki, cfg, targets: list[Target], dry_run: bool) -> None:
    """沙箱库比线上旧：把模板与已有样式页写成线上当前正文，好在沙箱里量「改前」。"""
    async with Wiki(LIVE_API, cfg.user_agent, cfg.client, dry_run=True) as live:
        for target in targets:
            for title in (
                target.template,
                *((target.styles,) if target.prepend else ()),
            ):
                src, dst = await live.read(title), await wiki.read(title)
                if src.missing:
                    raise SystemExit(f"线上没有 {title}")
                if not dst.missing and dst.content == src.content:
                    print(f"  = {title}: 已与线上 r{src.revid} 一致")
                    continue
                if dry_run:
                    print(f"  [dry-run] {title}: 同步成线上 r{src.revid}")
                    continue
                await wiki.edit(
                    title,
                    src.content,
                    f"同步线上 r{src.revid}（沙箱演练用）",
                    baserevid=None if dst.missing else dst.revid,
                    nocreate=False,
                )
                print(f"  ✔ {title}: 同步成线上 r{src.revid}")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml"
    )
    ap.add_argument(
        "--sync-live",
        action="store_true",
        help="只把这几页同步成线上正文（沙箱用），不搬",
    )
    ap.add_argument(
        "--only", action="append", default=[], help="只做这几个模板（不带「模板:」）"
    )
    ns = ap.parse_args()

    targets = [t for t in TARGETS if not ns.only or t.name in ns.only]
    if unknown := set(ns.only) - {t.name for t in TARGETS}:
        raise SystemExit(f"不认识：{'、'.join(sorted(unknown))}")

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    async with Wiki(
        cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run
    ) as wiki:
        await wiki.login(*get_settings().require_credentials())
        if ns.sync_live:
            if cfg.api_url == LIVE_API:
                raise SystemExit("--sync-live 只用于沙箱：目标站点已经是线上")
            await sync_live(wiki, cfg, targets, ns.dry_run)
            return
        for target in targets:
            print(f"— {target.template}")
            template, styles = (
                await wiki.read(target.template),
                await wiki.read(target.styles),
            )
            if template.missing:
                raise SystemExit(f"{target.template} 不存在")
            moved = target.prepend or target.dead
            if not CALL.search(template.content) and (
                moved or target.tag in template.content
            ):
                print(f"  = {target.template}: {'调用已删' if moved else '已经换好'}")
            else:
                new_template = rewrite_template(target, template.content)
                styles_summary, template_summary = summaries(target)
                if not target.dead:
                    new_styles = rewrite_styles(target, styles)
                    await write(wiki, styles, new_styles, styles_summary, ns.dry_run)
                await write(wiki, template, new_template, template_summary, ns.dry_run)
            if not target.dead:
                await match_protection(wiki, target, ns.dry_run)


if __name__ == "__main__":
    asyncio.run(main())
