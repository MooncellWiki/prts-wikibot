"""高调用量模板在 Arknights 皮肤下的排版：把 migration/template-modules/*.css
写进 MediaWiki:Arknights.css。

一个文件一个 layout:begin/end 区块，互不依赖，可以只上其中几块。
重跑只替换标记之间的内容。
区块放在 theme-os 之前（那一段由 theme_apply.py 生成，总在末尾）。
见 migration/template-modules/README.md。

    uv run python scripts/template_modules_apply.py --dry-run             # 只打印 diff
    uv run python scripts/template_modules_apply.py -c config.sandbox.toml  # 沙箱
    uv run python scripts/template_modules_apply.py --only enemy-table    # 只上一块
    uv run python scripts/template_modules_apply.py                       # 线上落地
    uv run python scripts/template_modules_apply.py --remove --only navbox  # 撤一块
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config
from wikibot.wiki import Wiki

CSS_DIR = Path(__file__).resolve().parents[1] / "migration" / "template-modules"
TITLE = "MediaWiki:Arknights.css"
README = "prts-wikibot/migration/template-modules/README.md"
THEME_OS = "/* theme-os:begin"
# 区块名（同时是文件名）→ 编辑摘要里的说明
BLOCKS = {
    "info-table": "信息表统一到正文栏宽，窄屏收紧内边距",
    "enemy-table": "敌方情报表头不再一字一行，横滑时名称列固定",
    "idnav": "道具 / 敌人的上一个 / 下一个改三栏，手机上也显示",
    "navbox": "导航框与正文留间距，手机上三层分组不再挤成一字一行",
    "labels": "角标数字、小标签、图标外框归到设计系统的字号与直角",
    "contrast": "几处写死的配色提到 4.5:1",
}


def _block_re(name: str) -> re.Pattern[str]:
    tag = re.escape(f"tpl-{name}")
    return re.compile(rf"/\* layout:begin {tag} .*?/\* layout:end {tag} \*/", re.S)


def upsert(text: str, name: str, css: str) -> str:
    """放进 ``layout:begin/end tpl-<name>`` 区块：已有就只换中间的内容，没有就追加。"""
    block = (
        f"/* layout:begin tpl-{name} {BLOCKS[name]}，见 {README} */\n"
        f"{css.strip()}\n/* layout:end tpl-{name} */"
    )
    pattern = _block_re(name)
    if pattern.search(text):
        return pattern.sub(lambda _: block, text, count=1)
    head, sep, tail = text.partition(THEME_OS)
    head = head.rstrip("\n")
    joined = f"{head}\n\n{block}\n" if head else f"{block}\n"
    return joined + (f"\n{sep}{tail}" if sep else "")


def remove(text: str, name: str) -> str:
    return re.sub(rf"\n*{_block_re(name).pattern}\n*", "\n\n", text, flags=re.S)


def transform(text: str, names: list[str], *, drop: bool = False) -> str:
    for name in names:
        if drop:
            text = remove(text, name)
        else:
            css = (CSS_DIR / f"{name}.css").read_text(encoding="utf-8")
            text = upsert(text, name, css)
    return text


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", nargs="+", choices=BLOCKS, help="只处理这几块，默认全部")
    ap.add_argument("--remove", action="store_true", help="撤掉区块")
    ap.add_argument(
        "-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml"
    )
    ns = ap.parse_args()
    names = [name for name in BLOCKS if not ns.only or name in ns.only]

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    async with Wiki(
        cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run
    ) as wiki:
        await wiki.login(*get_settings().require_credentials())
        page = await wiki.read(TITLE)
        if page.missing:
            raise SystemExit(f"{TITLE} 不存在")
        new = transform(page.content, names, drop=ns.remove)
        if new.rstrip() == page.content.rstrip():
            print(f"  = {TITLE}: 已是目标状态，跳过")
            return
        diff = difflib.unified_diff(
            page.content.split("\n"),
            new.split("\n"),
            f"{TITLE} (old)",
            f"{TITLE} (new)",
            lineterm="",
            n=2,
        )
        print("\n".join(diff))
        if ns.dry_run:
            print(f"  [dry-run] {TITLE}（r{page.revid}）")
            return
        what = "、".join(names) if ns.remove else "；".join(BLOCKS[n] for n in names)
        verb = "撤掉模板排版：" if ns.remove else "模板排版："
        await wiki.edit(
            TITLE,
            new,
            f"{verb}{what}。见 {README}",
            baserevid=page.revid,
            nocreate=True,
        )
        print(f"  ✔ {TITLE} 已写入")


if __name__ == "__main__":
    asyncio.run(main())
