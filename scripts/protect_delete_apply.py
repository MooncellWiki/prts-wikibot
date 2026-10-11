"""干员页、敌人页及其 /spine 子页只允许管理员删除（delete=sysop）。

Ptilopsis_Bot#31 让机器人新建这三类页面时保护串多带一个 ``delete=sysop``，只管以后新建的；
这里给存量页面补上。页面集合与机器人判断「已建页」用的一致：分类:干员、分类:敌人 的成员，
敌人再加各自的 /spine 子页（没建 /spine 的跳过）。

保护统一补到机器人新建时的 ``edit=autoconfirmed|move=sysop|delete=sysop``：少数存量页面缺 edit / move
保护，一并补上；已有更高级别的不降。action=protect 会把没列出的动作的保护撤掉，所以现有的都原样带上。
``Wiki.protect`` 只写 infinite，碰到带期限的保护就停下，免得把期限抹掉。站点要先在
``$wgRestrictionTypes`` 里加 ``delete`` 才认这个动作，开跑前自检。

幂等：已达标的跳过；中途失败直接重跑。一共几千页，按 edit_delay 间隔要跑几个小时，
可用 ``--delay`` 临时调。

    uv run python scripts/protect_delete_apply.py --dry-run               # 只列要改的页面
    uv run python scripts/protect_delete_apply.py -c config.sandbox.toml  # 沙箱演练
    uv run python scripts/protect_delete_apply.py                         # 线上落地
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config
from wikibot.wiki import Wiki, WikiError

SCRIPT = "prts-skin-migration/scripts/protect_delete_apply.py"
REASON = "干员 / 敌人页只允许管理员删除，保护与 Ptilopsis_Bot 新建页面一致。见 " + SCRIPT

OPERATORS = "分类:干员"
ENEMIES = "分类:敌人"
# 机器人新建页面时的保护（Ptilopsis_Bot#31），存量页面至少补到这一级
TARGET = {"edit": "autoconfirmed", "move": "sysop", "delete": "sysop"}
RANK = {"": 0, "autoconfirmed": 1, "sysop": 2}


async def collect_titles(wiki: Wiki) -> list[str]:
    titles: list[str] = []
    for category in (OPERATORS, ENEMIES):
        pages = [m.title async for m in wiki.iter_categorymembers(category) if m.ns == 0]
        print(f"{category}：{len(pages)} 页")
        titles += pages
        if category == ENEMIES:
            titles += [f"{t}/spine" for t in pages]
    return list(dict.fromkeys(titles))


async def current_protection(wiki: Wiki, titles: list[str]) -> dict[str, dict[str, str] | None]:
    """各页面自身的保护 ``{标题: {"edit": "autoconfirmed", ...}}``，页面不存在是 None。

    ``Wiki.protection`` 分不出「不存在」和「没保护」，也不给期限，这里自己查。
    """
    out: dict[str, dict[str, str] | None] = {}
    for i in range(0, len(titles), 50):
        data = await wiki.get(
            action="query", titles="|".join(titles[i : i + 50]), prop="info", inprop="protection"
        )
        for item in data["query"]["pages"]:
            if item.get("missing"):
                out[item["title"]] = None
                continue
            own = [p for p in item.get("protection", []) if "source" not in p]
            if timed := [p for p in own if p["expiry"] != "infinity"]:
                raise SystemExit(f"{item['title']}：保护带期限 {timed}，先人工处理")
            out[item["title"]] = {p["type"]: p["level"] for p in own}
    return out


def raise_to_target(have: dict[str, str]) -> dict[str, str]:
    """逐项取现有与 TARGET 的较高级别，TARGET 之外的动作原样保留。"""
    want = dict(have)
    for action, level in TARGET.items():
        if RANK[level] > RANK.get(have.get(action, ""), 0):
            want[action] = level
    return want


def describe(levels: dict[str, str]) -> str:
    return "|".join(f"{k}={v}" for k, v in sorted(levels.items())) or "无保护"


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("-c", "--config", type=Path, help="换配置文件，如 config.sandbox.toml")
    ap.add_argument("--delay", type=float, help="覆盖配置里的 edit_delay（秒）")
    ns = ap.parse_args()

    cfg = load_config(ns.config)
    if ns.delay is not None:
        cfg.client.edit_delay = ns.delay
    print(f"目标站点：{cfg.api_url}")
    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run) as wiki:
        await wiki.login(*get_settings().require_credentials())
        types = (await wiki.siteinfo("restrictions"))["restrictions"]["types"]
        if "delete" not in types:
            raise SystemExit(f"站点 $wgRestrictionTypes 没有 delete（现有 {types}），先改站点配置")

        titles = await collect_titles(wiki)
        current = await current_protection(wiki, titles)
        missing: list[str] = []
        done = 0
        todo: list[tuple[str, dict[str, str], dict[str, str]]] = []
        for title in titles:
            have = current[title]
            if have is None:
                missing.append(title)
            elif (want := raise_to_target(have)) == have:
                done += 1
            else:
                todo.append((title, have, want))

        print(f"  不存在，跳过 {len(missing)} 页：{'、'.join(missing)}")
        print(f"  已达标，跳过 {done} 页")
        print(f"  要改 {len(todo)} 页：")
        changes = Counter(f"{describe(have)} → {describe(want)}" for _, have, want in todo)
        for change, n in changes.most_common():
            print(f"    {n:5d}  {change}")
        if ns.dry_run:
            print(f"  [dry-run] 未写入；按 edit_delay={cfg.client.edit_delay}s 约 "
                  f"{len(todo) * cfg.client.edit_delay / 60:.0f} 分钟")
            return

        failed: list[str] = []
        for i, (title, have, want) in enumerate(todo, 1):
            try:
                await wiki.protect(title, want, REASON)
            except WikiError as e:
                print(f"  ✘ [{i}/{len(todo)}] {title}：{e}")
                failed.append(title)
                continue
            print(f"  ✔ [{i}/{len(todo)}] {title}：{describe(have)} → {describe(want)}")
        if failed:
            raise SystemExit(f"{len(failed)} 页失败，重跑即可补上：{'、'.join(failed)}")


if __name__ == "__main__":
    asyncio.run(main())
