"""Pathnav2 照设计稿改用路径条组件（.ak-pathnav），各皮肤统一：
把 migration/pathnav2/ 下的两个源文件写进 模板:Pathnav2/doc 和 模板:Pathnav2。

整页覆盖（源文件是唯一来源）。组件样式在皮肤里（prts-design v0.1.28 起的
components/pathnav.css，镜像 v1.43.9-51 起），目标站点的皮肤还没有这个组件就停下来：
模板输出的类名没有样式，所有皮肤上都会是一行裸链接。
其他皮肤由 微件:AkComponents（悖论模拟时建的）加载同一套组件样式。
每页只在还是盘点时那一版（PAGES 里的修订号）时才改，别人动过就停下来人工看。
见 migration/pathnav2/README.md。

    uv run python scripts/pathnav2_apply.py --dry-run     # 只打印 diff
    uv run python scripts/pathnav2_apply.py -c config.sandbox.toml --any-base
                                                          # 沙箱演练
    uv run python scripts/pathnav2_apply.py               # 线上落地
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config
from wikibot.wiki import Wiki

SRC_DIR = Path(__file__).resolve().parents[1] / "migration" / "pathnav2"
DOC = "prts-skin-migration/migration/pathnav2/README.md"
# (标题, 源文件, 盘点时的线上版本, 编辑摘要)。
# 先写文档再写模板，模板页上的示例一次渲染成新样子
PAGES = [
    (
        "模板:Pathnav2/doc",
        "模板_Pathnav2_doc.wiki",
        34881,
        f"补上用法与参数说明（模板改用设计系统路径条 .ak-pathnav）。见 {DOC}",
    ),
    (
        "模板:Pathnav2",
        "模板_Pathnav2.wiki",
        401994,
        "照设计稿改用路径条 .ak-pathnav（Skin:Arknights 原生样式，"
        "其他皮肤由 微件:AkComponents 加载样式）：首页 · 所属一览两块深色板 + 本页，"
        "单份 DOM（去掉 nomobile / nodesktop 双份与写死的定宽、绝对定位）；"
        f"去掉无人使用的 FGO 分支（Pathnav2/core）；参数不变。见 {DOC}",
    ),
]
# 写完后清解析缓存、方便马上复测的页面：
# 干员 / 关卡 / 家具（经 模板:家具信息）/ 长页名的子页面
SAMPLES = [
    "模板:Pathnav2",
    "银灰",
    "A-3 最后的炎魔",
    "纸箱小凳",
    "重启锚点/外勤储备中心",
]


async def skin_has_pathnav(wiki: Wiki, api_url: str) -> bool:
    """目标站点的 skins.arknights.components 里有没有 .ak-pathnav。

    不带版本号的 load.php 在 CDN 上缓存 5 分钟，加一个随机参数直接问源站。
    """
    resp = await wiki.http.get(
        api_url.removesuffix("api.php") + "load.php",
        params={
            "modules": "skins.arknights.components",
            "only": "styles",
            "skin": "arknights",
            "_": str(time.time()),
        },
    )
    resp.raise_for_status()
    return ".ak-pathnav" in resp.text


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml"
    )
    ap.add_argument(
        "--any-base",
        action="store_true",
        help="不核对底稿版本（沙箱的修订号和线上对不上）",
    )
    ns = ap.parse_args()

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    async with Wiki(
        cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run
    ) as wiki:
        if not await skin_has_pathnav(wiki, cfg.api_url):
            raise SystemExit(
                "目标站点的皮肤还没有 .ak-pathnav"
                "（要 v1.43.9-51 及以后的镜像），先部署皮肤"
            )
        await wiki.login(*get_settings().require_credentials())
        todo = []
        for title, src, base, summary in PAGES:
            page = await wiki.read(title)
            if page.missing:
                raise SystemExit(f"{title} 不存在")
            new = (SRC_DIR / src).read_text(encoding="utf-8").rstrip("\n")
            if page.content == new:
                print(f"  = {title}: 已是目标内容，跳过")
                continue
            if page.revid != base and not ns.any_base:
                raise SystemExit(
                    f"{title} 现在是 r{page.revid}，不是盘点时的 r{base}，人工看一下"
                )
            todo.append((page, new, summary))
        for page, new, summary in todo:
            title = page.title
            diff = difflib.unified_diff(
                page.content.split("\n"),
                new.split("\n"),
                f"{title} (old)",
                f"{title} (new)",
                lineterm="",
                n=2,
            )
            print("\n".join(diff))
            if ns.dry_run:
                print(f"  [dry-run] {title}（r{page.revid}）")
                continue
            await wiki.edit(title, new, summary, baserevid=page.revid, nocreate=True)
            print(f"  ✔ {title} 已写入（原 r{page.revid}）")
        if todo and not ns.dry_run:
            # 其余 7000 来个嵌入页由模板改动自动排的 htmlCacheUpdate 刷新
            purged = await wiki.purge(SAMPLES, forcelinkupdate=False)
            print(f"  ✔ 已清 {purged} / {len(SAMPLES)} 个抽样页的解析缓存")


if __name__ == "__main__":
    asyncio.run(main())
