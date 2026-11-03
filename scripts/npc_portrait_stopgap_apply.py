"""泰拉大典:角色/其他 解析超时止血：`模板:剧情立绘` 的 DPL 取图从 titleregexp 换成 titlematch 前缀。

titleregexp 生成不带锚点的 `page_title REGEXP`，每次都扫完文件名字空间的标题；一页 358 次，整页解析 39 s，
超过网页请求 25 s 的上限，保存、预览、purge、缓存过期后的首次访问都会 5xx。titlematch 是 `page_title LIKE '前缀%'`，
走索引。前缀由新建的 `模块:剧情立绘` 生成（下划线写成空格，DPL 转义成 `\\_`，否则会被当成 LIKE 通配符）。
取到的文件和原来一致（全页 511 个条目逐个比过，见 README）。

    uv run python scripts/npc_portrait_stopgap_apply.py --dry-run   # 只打印 diff
    uv run python scripts/npc_portrait_stopgap_apply.py             # 线上落地
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config  # noqa: E402
from wikibot.wiki import Wiki  # noqa: E402

DIR = Path(__file__).resolve().parents[1] / "migration" / "npc-portrait"
MODULE = "模块:剧情立绘"
TEMPLATE = "模板:剧情立绘"
PAGE = "泰拉大典:角色/其他"
README = "见 prts-skin-migration/migration/npc-portrait/README.md"
MODULE_SUMMARY = f"新建：模板:剧情立绘 的 DPL 前缀取图条件（titlematch，走索引）。{README}"
TEMPLATE_SUMMARY = (
    "止血：DPL 取图由 titleregexp（每次全表 REGEXP 扫描）改为 titlematch 前缀（走索引），取到的文件不变；"
    f"泰拉大典:角色/其他 整页解析不再超时。{README}"
)

OLD_LINE = (
    "|titleregexp={{#arraydefine:{{{id|{{{1}}}}}}|{{{id|{{#invoke:GetNpcKey|get|{{{1}}}}}}}}|,}}"
    "{{#arrayprint:{{{id|{{{1}}}}}}|{{!}}|@@@|@@@\\.png${{!}}@@@[_\\-\\$].*\\.png$}}"
)
NEW_LINE = "|titlematch={{#invoke:剧情立绘|titlematch|id={{{id|}}}|{{{1|}}}}}"


def show_diff(title: str, old: str, new: str) -> None:
    diff = difflib.unified_diff(
        old.split("\n"), new.split("\n"), f"{title} (old)", f"{title} (new)", lineterm="", n=0
    )
    print("\n".join(diff))


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml 先在沙箱演练")
    ns = ap.parse_args()

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    module_src = (DIR / "模块_剧情立绘.lua").read_text()
    template_src = (DIR / "模板_剧情立绘.wiki").read_text()

    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run) as wiki:
        await wiki.login(*get_settings().require_credentials())

        # 模块先上：模板一改就要调用它
        module = await wiki.read(MODULE)
        if not module.missing and module.content.strip() == module_src.strip():
            print(f"  = {MODULE}: 已是目标状态，跳过")
        else:
            if not module.missing:
                raise SystemExit(f"{MODULE} 已存在且内容不同（rev {module.revid}），人工看一下")
            print(f"  + {MODULE}（新建，{len(module_src)} 字节）")
            if not ns.dry_run:
                await wiki.edit(MODULE, module_src, MODULE_SUMMARY, nocreate=False)
                print(f"  ✔ {MODULE} 已创建")

        template = await wiki.read(TEMPLATE)
        if template.missing:
            raise SystemExit(f"{TEMPLATE} 不存在")
        if NEW_LINE in template.content:
            print(f"  = {TEMPLATE}: 已是目标状态，跳过")
        else:
            if template.content.count(OLD_LINE) != 1:
                raise SystemExit(f"{TEMPLATE} 的写法和脚本里记的不一样了（rev {template.revid}），人工看一下")
            expected = template.content.replace(OLD_LINE, NEW_LINE)
            if expected.strip() != template_src.strip():
                raise SystemExit(f"{TEMPLATE} 替换后和 migration 里的目标稿对不上，人工看一下")
            show_diff(TEMPLATE, template.content, expected)
            if ns.dry_run:
                print(f"  [dry-run] {TEMPLATE}（原 rev {template.revid}）")
                return
            await wiki.edit(TEMPLATE, expected, TEMPLATE_SUMMARY, baserevid=template.revid, nocreate=True)
            print(f"  ✔ {TEMPLATE} 已写入（原 rev {template.revid}）")

        if ns.dry_run:
            return
        titles = [ref.title async for ref in wiki.iter_embeddedin(TEMPLATE)]
        # 主页面单独清、带 forcelinkupdate：顺带在这次请求里重新解析，确认不再超时
        purged = await wiki.purge([PAGE], forcelinkupdate=True)
        print(f"  ✔ 已清 {PAGE} 的解析缓存（{purged}）")
        others = [t for t in titles if t != PAGE]
        if others:
            purged = await wiki.purge(others, forcelinkupdate=False)
            print(f"  ✔ 已清其余 {purged} / {len(others)} 个嵌入页的解析缓存")


if __name__ == "__main__":
    asyncio.run(main())
