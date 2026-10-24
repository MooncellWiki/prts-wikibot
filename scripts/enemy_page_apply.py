"""敌人页在 Arknights 皮肤上换成新设计（prts-design preview/enemy*.html），旧皮肤照旧看表格。

不改 1834 个敌人页的正文，只改模板：
- 模板:敌人信息/common2 多输出一张图鉴卡（模块:EnemyPage 的 head）；
- 模板:敌人信息/levelcontent 的卡片换成 模块:EnemyPage 的 level：在编辑写的「级别N」章节里原地输出这一级的
  「级别信息」「属性」「技能与天赋」三张表；
- 样式在新建的 微件:EnemyPage（TemplateStyles 放不下设计系统的令牌写法），在 Arknights 皮肤上把新版换上来；
  两个 styles.css 默认藏起新版、所有皮肤看原来的表格，所以样式没到时也只是照旧；
- 微件:EnemyDataController 接上新版的评级按钮与键盘操作、去掉 Smarty 的 global 计数，模板:变动数值 加上类名供新版改画。

整页覆盖（源文件 migration/enemy-page/ 是唯一来源）。已有的页只在还是盘点时那一版（PAGES 里的修订号）时才改，
别人动过就停下来人工看。写入顺序照 PAGES：模块与微件先建好；两组都是样式页先于模板——新样式页默认显示原来的表格，
Arknights 皮肤上藏表格、换新版由 common2 带出的 微件:EnemyPage 负责，所以每一步的中间状态都对。
见 migration/enemy-page/README.md。

    uv run python scripts/enemy_page_apply.py -c config.sandbox.toml --sync-live --sync-only   # 沙箱：只同步成线上，量改前
    uv run python scripts/enemy_page_apply.py -c config.sandbox.toml --sync-live               # 沙箱演练
    uv run python scripts/enemy_page_apply.py --dry-run                                        # 只打印 diff
    uv run python scripts/enemy_page_apply.py                                                  # 线上落地
    uv run python scripts/enemy_page_apply.py --rollback --dry-run                             # 回滚预演
    uv run python scripts/enemy_page_apply.py --rollback                                       # 回滚到底稿修订（新建的模块 / 微件留着，没有调用）
"""

from __future__ import annotations

import argparse
import asyncio
import difflib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config
from wikibot.wiki import Wiki

LIVE_API = "https://prts.wiki/api.php"
SRC = Path(__file__).resolve().parents[1] / "migration" / "enemy-page"
DOC = "prts-skin-migration/migration/enemy-page/README.md"
# (标题, 源文件, 盘点时的线上版本（None = 新建）, 编辑摘要)，按写入顺序
PAGES = [
    (
        "模块:EnemyPage",
        SRC / "模块_EnemyPage.lua",
        441663,  # 10-17 18:50 上线时新建；回滚时留着没删（没有调用）
        "敌人页新版数据区：图鉴卡；每个「级别N」章节原地放这一级的「级别信息」「属性」「技能与天赋」三张表（表里没有级别列，"
        "与组里第一级不同的值标出来；只有天赋时标题写「天赋与能力」）。只在 Arknights 皮肤上显示。"
        f"见 {DOC}",
    ),
    (
        "微件:EnemyPage",
        SRC / "微件_EnemyPage.wiki",
        441664,  # 同上
        "敌人页新版的样式（设计系统令牌写法 TemplateStyles 不认，放微件）：在 Arknights 皮肤上把新版换上来、藏起原来的表格；"
        "防重复改由 common2 的 Variables 负责（不再用 Smarty 的 global 计数）。"
        f"见 {DOC}",
    ),
    (
        "微件:EnemyDataController",
        SRC / "微件_EnemyDataController.wiki",
        441678,  # 10-17 19:12 回滚后的修订，正文 = r441216
        "新版敌人页的评级字母（.en-grade）点开同一个评级对话框、可用 Enter / 空格操作；去掉 Smarty 的 global 计数"
        "（进程级静态变量，一个进程连续解析几页时会吞掉后面几页的输出），防重复改由 模板:敌人信息/common2 的 Variables 负责。"
        f"旧表格的行为不变。见 {DOC}",
    ),
    (
        "模板:变动数值",
        SRC / "模板_变动数值.wiki",
        441679,  # 10-17 19:12 回滚后的修订，正文 = r364215
        "加类名 prts-delta / prts-delta--up / --down / --text（外观不变），供新版敌人页改画成淡青底 + ▲ ▼ ●。"
        f"见 {DOC}",
    ),
    (
        "模板:敌人信息/common2/styles.css",
        SRC / "模板_敌人信息_common2_styles.css",
        441675,  # 10-17 19:12 回滚后的修订，正文 = r429563
        "新旧二选一：默认藏起新版图鉴卡、所有皮肤看原来的红表头表格，微件:EnemyPage 的样式在 Arknights 皮肤上把新版换上来"
        f"（样式没到时照旧看表格）。见 {DOC}",
    ),
    (
        "模板:敌人信息/common2",
        SRC / "模板_敌人信息_common2.wiki",
        441676,  # 10-17 19:12 回滚后的修订，正文 = r441226
        "多输出一张新版图鉴卡（模块:EnemyPage），只在 Arknights 皮肤上显示；两个微件改用 Variables 防重复。"
        f"其他皮肤照旧看红表头表格。见 {DOC}",
    ),
    (
        "模板:敌人信息/levelcontent/styles.css",
        SRC / "模板_敌人信息_levelcontent_styles.css",
        441677,  # 10-17 19:12 回滚后的修订，正文 = r441633
        "新旧二选一：默认藏起新版、所有皮肤看原来的表格，微件:EnemyPage 的样式在 Arknights 皮肤上把新版换上来；"
        f"去掉只有原卡片用到的规则，旧表格的样式不变。见 {DOC}",
    ),
    (
        "模板:敌人信息/levelcontent",
        SRC / "模板_敌人信息_levelcontent.wiki",
        441674,  # 10-17 19:12 回滚后的修订，正文 = r441634
        "Arknights 皮肤上的卡片换成新版（模块:EnemyPage）：这一级的「级别信息」「属性」「技能与天赋」三张表，"
        "与组里第一级不同的值标出来。旧皮肤的表格、变量与 SMW 子对象不变。"
        f"见 {DOC}",
    ),
]
# 回滚顺序：levelcontent 先回模板再回样式页，common2 也是先回模板再回样式页，最后是两个无害的改动。
# 每一步的中间状态都对：新样式页默认显示原来的表格，Arknights 皮肤上藏表格由 common2 带出的 微件:EnemyPage 负责
ROLLBACK = [
    "模板:敌人信息/levelcontent",
    "模板:敌人信息/levelcontent/styles.css",
    "模板:敌人信息/common2",
    "模板:敌人信息/common2/styles.css",
    "微件:EnemyDataController",
    "模板:变动数值",
]
# 沙箱演练前同步成线上当前正文的页：样本页、它们用到的模板 / 模块（由线上 prop=templates 列出），以及不进 templatelinks 的微件
WIDGETS = [
    "微件:EnemyDataController",
    "微件:AkComponents",
    "微件:Enemyiconstyle",
    "微件:Style",
]
SAMPLES = [
    "圣徒瓦列里奥",
    "源石虫",
    "蔓德拉",
    "杜卡雷，“君主之红”",
    "“Touch”，再生之流",
    "阵地击球手",
    "落石",
    "变异沙地兽α",
    "反巫术变位炸弹",
    "霜星S",
    "士兵",
    "“弹跳独轮车”",
]


async def _content_at(live: Wiki, revid: int) -> str:
    data = await live.get(
        action="query",
        prop="revisions",
        revids=str(revid),
        rvprop="content",
        rvslots="main",
        formatversion="2",
    )
    return data["query"]["pages"][0]["revisions"][0]["slots"]["main"]["content"]


async def _templates_of(live: Wiki, titles: list[str]) -> list[str]:
    found: set[str] = set()
    for title in titles:
        params = {
            "action": "query",
            "prop": "templates",
            "titles": title,
            "tllimit": "max",
            "formatversion": "2",
        }
        while True:
            data = await live.get(**params)
            for page in data["query"]["pages"]:
                for t in page.get("templates", []):
                    found.add(t["title"])
            if "continue" not in data:
                break
            params.update(data["continue"])
    return sorted(found)


async def sync_live(wiki: Wiki, cfg, dry_run: bool) -> None:
    """沙箱库比线上旧：目标页写成盘点时的线上版本（新建的删不掉，留着无妨——没有模板调用它们），依赖页与样本页写成线上当前正文。"""
    async with Wiki(LIVE_API, cfg.user_agent, cfg.client, dry_run=True) as live:
        wanted: list[tuple[str, str, int]] = []
        targets = {title for title, *_ in PAGES}
        for title, _, base, _ in PAGES:
            if base is not None:
                wanted.append((title, await _content_at(live, base), base))
        deps = [t for t in await _templates_of(live, SAMPLES) if t not in targets]
        for title in [*deps, *[w for w in WIDGETS if w not in targets], *SAMPLES]:
            src = await live.read(title)
            if src.missing:
                print(f"  - {title}: 线上没有，跳过")
                continue
            wanted.append((title, src.content, src.revid))
        for title, content, revid in wanted:
            dst = await wiki.read(title)
            if not dst.missing and dst.content == content:
                continue
            if dry_run:
                print(f"  [dry-run] {title}: 同步成线上 r{revid}")
                continue
            await wiki.edit(
                title,
                content,
                f"同步线上 r{revid}（沙箱演练用）",
                baserevid=None if dst.missing else dst.revid,
                nocreate=False,
            )
            print(f"  ✔ {title}: 同步成线上 r{revid}")
        print(f"  同步检查了 {len(wanted)} 页")


async def rollback(wiki: Wiki, dry_run: bool) -> None:
    by_title = {title: (src, base) for title, src, base, _ in PAGES}
    todo = []
    for title in ROLLBACK:
        src, base = by_title[title]
        page = await wiki.read(title)
        if page.missing:
            raise SystemExit(f"{title} 不存在")
        if page.revid == base:
            print(f"  = {title}: 已是底稿 r{base}，跳过")
            continue
        if page.content != src.read_text(encoding="utf-8").rstrip("\n"):
            raise SystemExit(
                f"{title} 现在是 r{page.revid}，不是本脚本写入的内容，人工看一下"
            )
        data = await wiki.get(
            action="query",
            prop="revisions",
            revids=str(base),
            rvprop="content",
            rvslots="main",
            formatversion="2",
        )
        old = data["query"]["pages"][0]["revisions"][0]["slots"]["main"]["content"]
        todo.append((page, old, base))
    for page, old, base in todo:
        if dry_run:
            print(f"  [dry-run] {page.title}: r{page.revid} → 恢复 r{base}")
            continue
        await wiki.edit(
            page.title,
            old,
            f"回滚到 r{base}：敌人页新版先撤下，Arknights 皮肤照旧看原来的卡片。见 {DOC}",
            baserevid=page.revid,
            nocreate=True,
        )
        print(f"  ✔ {page.title}: r{page.revid} → 恢复 r{base}")
    if todo and not dry_run:
        purged = await wiki.purge(SAMPLES, forcelinkupdate=False)
        print(f"  ✔ 已清 {purged} / {len(SAMPLES)} 个样本页的解析缓存")


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml"
    )
    ap.add_argument(
        "--sync-live",
        action="store_true",
        help="沙箱：先把目标页、依赖页、样本页同步成线上正文（隐含 --any-base）",
    )
    ap.add_argument(
        "--sync-only",
        action="store_true",
        help="配合 --sync-live：只同步、不写目标页（量「改前」用）",
    )
    ap.add_argument(
        "--any-base",
        action="store_true",
        help="不核对底稿版本（沙箱的修订号和线上对不上）",
    )
    ap.add_argument(
        "--rollback",
        action="store_true",
        help="恢复到 PAGES 里的底稿修订；只在线上仍是本脚本写入的内容时才改",
    )
    ns = ap.parse_args()

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    if ns.sync_live and cfg.api_url == LIVE_API:
        raise SystemExit("--sync-live 只用于沙箱：目标站点已经是线上")
    async with Wiki(
        cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run
    ) as wiki:
        await wiki.login(*get_settings().require_credentials())
        if ns.sync_live:
            await sync_live(wiki, cfg, ns.dry_run)
            if ns.sync_only:
                return
        if ns.rollback:
            await rollback(wiki, ns.dry_run)
            return
        any_base = ns.any_base or ns.sync_live
        todo = []
        for title, src, base, summary in PAGES:
            page = await wiki.read(title)
            new = src.read_text(encoding="utf-8").rstrip("\n")
            if not page.missing and page.content == new:
                print(f"  = {title}: 已是目标内容，跳过")
                continue
            if base is None and not page.missing and not any_base:
                raise SystemExit(
                    f"{title} 应该是新建的，但已经存在（r{page.revid}），人工看一下"
                )
            if base is not None and page.missing:
                raise SystemExit(f"{title} 不存在")
            if base is not None and page.revid != base and not any_base:
                raise SystemExit(
                    f"{title} 现在是 r{page.revid}，不是盘点时的 r{base}，人工看一下"
                )
            todo.append((title, page, new, summary))
        for title, page, new, summary in todo:
            old = "" if page.missing else page.content
            diff = difflib.unified_diff(
                old.split("\n"),
                new.split("\n"),
                f"{title} (old)",
                f"{title} (new)",
                lineterm="",
                n=2,
            )
            print("\n".join(diff))
            if ns.dry_run:
                print(
                    f"  [dry-run] {title}（{'新建' if page.missing else f'r{page.revid}'}）"
                )
                continue
            await wiki.edit(
                title,
                new,
                summary,
                baserevid=None if page.missing else page.revid,
                nocreate=not page.missing,
            )
            print(
                f"  ✔ {title} 已写入（{'新建' if page.missing else f'原 r{page.revid}'}）"
            )
        if todo and not ns.dry_run:
            purged = await wiki.purge(SAMPLES, forcelinkupdate=False)
            print(f"  ✔ 已清 {purged} / {len(SAMPLES)} 个样本页的解析缓存")


if __name__ == "__main__":
    asyncio.run(main())
