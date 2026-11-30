"""时装回廊临时扩槽及 SkinGalleryV2 页面迁移，复用本项目 Wiki 客户端。

    uv run python scripts/skin_gallery_apply.py slider          # 预览临时补丁
    uv run python scripts/skin_gallery_apply.py verify          # 检查线上可见图片
    uv run python scripts/skin_gallery_apply.py series --apply  # 切两个反馈系列页
    uv run python scripts/skin_gallery_apply.py home --apply    # 切首页
    uv run python scripts/skin_gallery_apply.py dev --apply     # 同步开发微件快照

默认只预览，显式 --apply 才编辑；凭证沿用 .env 和 WIKI_* 环境变量。
备份与目标稿写入 reports/skin-gallery，编辑带修订冲突检查，完成后读回校验。
正式迁移先检查 Widget 构建及 KV 图片已发布；保留旧模板作为期号和 SkinShop 数据源。
开发微件快照在 migration/skin-gallery，更新前与 prts-widgets 的模板和加载器核对。
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote, unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import Settings, get_settings, load_config
from wikibot.log import logger
from wikibot.wiki import Wiki

ROOT = Path(__file__).resolve().parents[1]
SKIN_TABLE = "https://torappu.prts.wiki/gamedata/latest/excel/skin_table.json"
STATIC = "https://static.prts.wiki/widgets/production/"
KV = "https://torappu.prts.wiki/assets/skin_kv/"
DEV_SOURCE = ROOT / "migration/skin-gallery/Widget_SkinGalleryV2_dev.wiki"


def expand_slider(source: str) -> str:
    """仅复制第 10 槽，保留倒序、空槽隐藏、CSS 和脚本；可重复执行。"""
    slots = re.findall(r"\$sliderimg_(\d+|default)\|", source)
    if slots == [*map(str, range(20, 0, -1)), "default"]:
        return source
    if slots != [*map(str, range(10, 0, -1)), "default"]:
        raise ValueError("Slider 槽位结构已变化，停止自动修改")
    match = re.search(
        r'<div class="swiper-slide"[^\n]*\$sliderimg_10\|[^\n]*</div>', source
    )
    if not match or "$imgdis_10|" not in match[0]:
        raise ValueError("未找到第 10 槽及隐藏参数")
    block = match[0]
    added = "\n                    ".join(
        block.replace("_10|", f"_{i}|") for i in range(20, 10, -1)
    )
    return source.replace(block, f"{added}\n                    {block}", 1)


def replace_carousel(source: str, brand: str) -> str:
    """按嵌套括号找轮播调用边界，避免截断内部 filepath 模板。"""
    replacement = f"{{{{#Widget:SkinGalleryV2|mode=carousel|brand={brand}}}}}"
    if replacement in source:
        return source
    marker = "{{时装回廊/轮播"
    if source.count(marker) != 1:
        raise ValueError("页面应恰有一个旧轮播模板")
    start = source.index(marker)
    depth = 0
    for match in re.finditer(r"\{\{|\}\}", source[start:]):
        depth += 1 if match[0] == "{{" else -1
        if depth == 0:
            return source[:start] + replacement + source[start + match.end() :]
    raise ValueError("轮播模板括号不匹配")


def replace_home(source: str) -> str:
    replacement = "{{#Widget:SkinGalleryV2}}"
    if replacement in source:
        return source
    if source.count("{{时装回廊}}") != 1:
        raise ValueError("首页应恰有一个时装回廊模板")
    return source.replace("{{时装回廊}}", replacement)


async def skin_table(wiki: Wiki) -> dict:
    response = await wiki.http.get(SKIN_TABLE)
    response.raise_for_status()
    return response.json()


async def require_published_assets(wiki: Wiki, stage: str) -> None:
    widget = await wiki.read("Widget:SkinGalleryV2")
    if widget.missing or "prts-skin-gallery-v2" not in widget.content:
        raise RuntimeError("请先发布 Widget:SkinGalleryV2")
    scripts = re.findall(r'<script[^>]+src="([^"]+)"', widget.content)
    links = re.findall(r'<link[^>]+href="([^"]+)"', widget.content)
    if not scripts or not all(url.startswith(STATIC) for url in [*scripts, *links]):
        raise RuntimeError("新 Widget 尚未全部指向正式构建")
    for url in [*scripts, *links]:
        response = await wiki.http.head(url)
        response.raise_for_status()
    table = await skin_table(wiki)
    brands = (
        table["brandList"].values()
        if stage == "home"
        else [table["brandList"][key] for key in ("summer", "epoque")]
    )
    for brand in brands:
        ids = [item["kvImgId"] for item in brand["kvImgIdList"]]
        # 默认图的 brandId 保留大小写，例如 ambienceSynesthesia。
        for image_id in [*ids, f"default_kv_{brand['brandId']}"]:
            response = await wiki.http.head(f"{KV}{quote(image_id, safe='')}.png")
            response.raise_for_status()
            if not response.headers.get("content-type", "").startswith("image/"):
                raise RuntimeError(f"KV 资源尚未发布：{image_id}")


async def verify_slider(wiki: Wiki) -> None:
    """用 parse 结果排除 display:none 空槽，不把固定 21 个 DOM 槽当可见图。"""
    for series, expected, latest in (
        ("珊瑚海岸", 12, "珊瑚海岸11"),
        ("时代", 15, "时代15"),
        ("斗争血脉", 9, "斗争血脉8"),
    ):
        data = await wiki.get(
            action="parse", page=f"时装回廊/{series}", prop="text", maxage="0"
        )
        slides = re.findall(
            r'<div class="swiper-slide" style="([^"]*)"><img src="([^"]*)"',
            data["parse"]["text"],
        )
        visible = [
            src
            for style, src in slides
            if "display:none" not in re.sub(r"\s", "", style)
        ]
        if len(slides) != 21 or len(visible) != expected:
            raise RuntimeError(f"{series}: 槽位数或可见图片数量与预期不符")
        if latest not in unquote(visible[0]):
            raise RuntimeError(f"{series}: 最新图未位于首位")
        logger.info("{}: {} 张可见图 / 21 槽位，最新图与倒序正常", series, expected)


async def migrate(wiki: Wiki, stage: str, output: Path) -> None:
    if not wiki.dry_run and stage in {"series", "home"}:
        await require_published_assets(wiki, stage)
    pages = {
        "slider": [("Widget:SkinGallery/Slider", expand_slider)],
        "series": [
            ("时装回廊/珊瑚海岸", lambda s: replace_carousel(s, "summer")),
            ("时装回廊/时代", lambda s: replace_carousel(s, "epoque")),
        ],
        "home": [("时装回廊", replace_home)],
        "dev": [("Widget:SkinGalleryV2/dev", lambda _: DEV_SOURCE.read_text())],
    }[stage]
    await asyncio.to_thread(output.mkdir, parents=True, exist_ok=True)
    # 所有目标先读取、转换、备份，再开始写入，避免后一个页面结构不符时只迁了一半。
    pending = []
    for title, transform in pages:
        page = await wiki.read(title)
        if page.missing and stage != "dev":
            raise RuntimeError(f"{title} 不存在")
        if (
            stage == "dev"
            and page.content
            and 'class="prts-skin-gallery-v2"' not in page.content
        ):
            raise RuntimeError(f"{title} 已存在且不是预期的开发页面")
        content = transform(page.content).rstrip()
        base = output / f"{re.sub(r'[/:]', '_', title)}.{page.revid}"
        await asyncio.to_thread(Path(f"{base}.before.wiki").write_text, page.content)
        await asyncio.to_thread(Path(f"{base}.after.wiki").write_text, content)
        if content == page.content:
            logger.info("{}: 无变化（rev {}）", title, page.revid)
            continue
        diff = difflib.unified_diff(
            page.content.splitlines(),
            content.splitlines(),
            f"{title} (old)",
            f"{title} (new)",
            lineterm="",
        )
        logger.info("{}\n备份及目标稿：{}.*.wiki", "\n".join(diff), base)
        pending.append((page, content, base))
    if wiki.dry_run:
        return
    summary = (
        "修复时装回廊宣传图截断：扩展为 default + 图1–20，保留倒序及空槽隐藏"
        if stage == "slider"
        else "时装回廊迁移至 SkinGalleryV2，保留运营表格和旧期号数据源"
    )
    for page, content, base in pending:
        result = await wiki.edit(
            page.title,
            content,
            summary,
            baserevid=page.revid,
            nocreate=not page.missing,
            createonly=page.missing,
        )
        current = await wiki.read(page.title)
        if current.missing or current.content != content:
            raise RuntimeError(f"{page.title} 编辑后内容校验失败")
        await asyncio.to_thread(
            Path(f"{base}.result.json").write_text,
            json.dumps(
                {
                    "title": page.title,
                    "before": page.revid,
                    "after": result["edit"].get("newrevid", current.revid),
                },
                ensure_ascii=False,
                indent=2,
            ),
        )
        logger.info("{}: 已写入 rev {}", page.title, current.revid)
    titles = [title for title, _ in pages]
    if stage == "slider":
        table = await skin_table(wiki)
        titles += ["模板:时装回廊/轮播"] + [
            "时装回廊/" + re.sub(r"^0011/", "0011-", brand["brandName"].strip())
            for brand in table["brandList"].values()
        ]
    for title in titles:
        # 与现有迁移脚本一致：逐页清缓存，避免 Smarty 全局计数污染批量重解析。
        if await wiki.purge([title], forcelinkupdate=False) != 1:
            raise RuntimeError(f"清理缓存失败：{title}")


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("stage", choices=("slider", "series", "home", "dev", "verify"))
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="应用编辑（默认只预览）")
    mode.add_argument("--dry-run", action="store_true", help="只预览（默认）")
    ap.add_argument("-c", "--config", type=Path)
    ap.add_argument("--credentials", type=Path, help="替代本项目 .env")
    ap.add_argument("--output", type=Path, default=ROOT / "reports/skin-gallery")
    ns = ap.parse_args()
    cfg = load_config(ns.config)
    dry_run = not ns.apply or ns.stage == "verify"
    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=dry_run) as wiki:
        logger.info(
            "目标站点：{}；{}", cfg.api_url, "只读预览" if dry_run else "应用编辑"
        )
        if not dry_run:
            settings = (
                Settings(_env_file=ns.credentials) if ns.credentials else get_settings()
            )
            await wiki.login(*settings.require_credentials())
        if ns.stage == "verify":
            await verify_slider(wiki)
        else:
            await migrate(wiki, ns.stage, ns.output)


if __name__ == "__main__":
    asyncio.run(main())
