"""敌人页每级数据按皮肤二选一：比对 enemy_level_table_measure.mjs 改前改后的测量，另存沙箱渲染结果供 Minerva 模拟。

    uv run python scripts/enemy_level_table_diff.py parse <标签>           # 沙箱样本页的 parse 结果 -> reports/enemy-level-table/parsed/<标签>/
    uv run python scripts/enemy_level_table_diff.py diff <改前标签> <改后标签>

比对按「页面 | 皮肤 | 宽度 | 主题」逐组：页高、每一级是表格还是卡片、块的宽高，再按顺序对齐每个单元格（表格）/ 元素（卡片），
列出位置、尺寸、颜色、字号有变化的。表格单元格里的评级字母、图标、问号等子元素一并比。见 migration/enemy-level-table/README.md。
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import load_config
from wikibot.wiki import Wiki

OUT = Path(__file__).resolve().parents[1] / "reports" / "enemy-level-table"
PAGES = ["源石虫", "蔓德拉", "杜卡雷，“君主之红”", "圣徒瓦列里奥", "阵地击球手"]
# 表格单元格：[表, 标签, 文字, x, y, w, h, 底色, 背景图, 字色, 字号, 字重, 边框色, 描边, 滤镜, 子元素]
CELL_FIELDS = [
    "表",
    "标签",
    "文字",
    "x",
    "y",
    "w",
    "h",
    "底色",
    "背景图",
    "字色",
    "字号",
    "字重",
    "边框色",
    "描边",
    "滤镜",
]
# 卡片元素：[标签, 类, x, y, w, h, 底色, 背景图, 字色, 字号, 字重, 边框色, 描边, 滤镜]
CARD_FIELDS = [
    "标签",
    "类",
    "x",
    "y",
    "w",
    "h",
    "底色",
    "背景图",
    "字色",
    "字号",
    "字重",
    "边框色",
    "描边",
    "滤镜",
]
SUB_FIELDS = [
    "类",
    "x",
    "y",
    "w",
    "h",
    "底色",
    "背景图",
    "字色",
    "字号",
    "字重",
    "边框色",
    "描边",
    "滤镜",
]


async def parse(label: str) -> None:
    cfg = load_config(Path(__file__).resolve().parents[1] / "config.sandbox.toml")
    out = OUT / "parsed" / label
    out.mkdir(parents=True, exist_ok=True)
    async with Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=True) as wiki:
        for title in PAGES:
            data = await wiki.get(action="parse", page=title, prop="text")
            html = data["parse"]["text"]
            (out / f"{title}.html").write_text(html, encoding="utf-8")
            print(f"  {title}: {len(html)} 字节")


def fmt(fields: list[str], a: list, b: list) -> list[str]:
    return [
        f"{name} {x!r}→{y!r}"
        for name, x, y in zip(fields, a, b, strict=False)
        if x != y
    ]


def diff(before: str, after: str) -> None:
    a = json.loads((OUT / f"measure-{before}.json").read_text())
    b = json.loads((OUT / f"measure-{after}.json").read_text())
    tally: Counter[str] = Counter()
    for key in sorted(a.keys() & b.keys()):
        x, y = a[key], b[key]
        lines = []
        if x["pageHeight"] != y["pageHeight"]:
            lines.append(
                f"页高 {x['pageHeight']}→{y['pageHeight']}（{y['pageHeight'] - x['pageHeight']:+d}）"
            )
        if x["pageWidth"] != y["pageWidth"]:
            lines.append(f"页宽 {x['pageWidth']}→{y['pageWidth']}")
        kinds = ([k["kind"] for k in x["blocks"]], [k["kind"] for k in y["blocks"]])
        if kinds[0] != kinds[1]:
            lines.append(f"看得见的块 {kinds[0]}→{kinds[1]}")
        for i, (bx, by) in enumerate(zip(x["blocks"], y["blocks"], strict=False)):
            if (bx["w"], bx["h"]) != (by["w"], by["h"]):
                lines.append(
                    f"第 {i} 级 {bx['kind']} 宽高 {bx['w']}×{bx['h']}→{by['w']}×{by['h']}"
                )
            if len(bx["items"]) != len(by["items"]):
                lines.append(f"第 {i} 级 元素数 {len(bx['items'])}→{len(by['items'])}")
            if bx["kind"] != by["kind"]:
                continue
            fields = CELL_FIELDS if bx["kind"] == "table" else CARD_FIELDS
            for j, (ix, iy) in enumerate(zip(bx["items"], by["items"], strict=False)):
                main = fmt(fields, ix[: len(fields)], iy[: len(fields)])
                subs = []
                if bx["kind"] == "table":
                    sx, sy = ix[len(fields)], iy[len(fields)]
                    if len(sx) != len(sy):
                        subs.append(f"子元素 {[s[0] for s in sx]}→{[s[0] for s in sy]}")
                    else:
                        for s0, s1 in zip(sx, sy, strict=True):
                            if changed := fmt(SUB_FIELDS, s0, s1):
                                subs.append(f"{s0[0]}：{'，'.join(changed)}")
                if main or subs:
                    name = ix[2] if bx["kind"] == "table" else f"{ix[0]}.{ix[1]}"
                    lines.append(f"第 {i} 级 #{j} {name!r}：{'，'.join(main + subs)}")
                    for item in main:
                        tally[item.split(" ")[0]] += 1
        print(f"## {key}：{'无差异' if not lines else f'{len(lines)} 处'}")
        for line in lines[:40]:
            print(f"  {line}")
        if len(lines) > 40:
            print(f"  …另有 {len(lines) - 40} 处")
    only = a.keys() ^ b.keys()
    if only:
        print(f"\n只在一边的组：{sorted(only)}")
    if tally:
        print(f"\n按字段：{dict(tally.most_common())}")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("parse")
    p.add_argument("label")
    d = sub.add_parser("diff")
    d.add_argument("before")
    d.add_argument("after")
    ns = ap.parse_args()
    if ns.cmd == "parse":
        asyncio.run(parse(ns.label))
    else:
        diff(ns.before, ns.after)


if __name__ == "__main__":
    main()
