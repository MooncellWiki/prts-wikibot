"""比对 widget_style_measure.mjs 的两次快照：逐元素看计算样式、尺寸、位置有没有变。

    uv run python scripts/widget_style_diff.py before after   # reports/widget-style/measure-{before,after}.json

元素按「标签#id.类」序列对齐（difflib），对上的逐个比；位置只报「从哪个元素起整体挪了多少」。
"""

from __future__ import annotations

import collections
import difflib
import json
import sys
from pathlib import Path

DIR = Path("reports/widget-style")


def load(label: str) -> dict:
    return json.loads((DIR / f"measure-{label}.json").read_text())


def compare(a: dict, b: dict, props: list[str]) -> list[str]:
    out: list[str] = []
    if a.get("error") or b.get("error"):
        return [f"  出错：{a.get('error')} / {b.get('error')}"]
    ka, kb = [e[0] for e in a["els"]], [e[0] for e in b["els"]]
    sm = difflib.SequenceMatcher(a=ka, b=kb, autojunk=False)
    unmatched = [op for op in sm.get_opcodes() if op[0] != "equal"]
    for tag, i1, i2, j1, j2 in unmatched[:5]:
        out.append(f"  元素对不上（{tag}）：前 {ka[i1:i2][:4]} → 后 {kb[j1:j2][:4]}")
    style_diff: collections.Counter = collections.Counter()
    size_diff: collections.Counter = collections.Counter()
    shifts: list[tuple[int, int, str]] = []
    last = (0, 0)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            continue
        for i, j in zip(range(i1, i2), range(j1, j2)):
            ea, eb = a["els"][i], b["els"][j]
            sa, sb = a["styles"][ea[5]], b["styles"][eb[5]]
            for p, va, vb in zip(props, sa, sb):
                if va != vb:
                    style_diff[(ea[0], p, va, vb)] += 1
            if (ea[3], ea[4]) != (eb[3], eb[4]):
                size_diff[(ea[0], f"{ea[3]}×{ea[4]} → {eb[3]}×{eb[4]}")] += 1
            d = (eb[1] - ea[1], eb[2] - ea[2])
            if d != last:
                shifts.append((d[0], d[1], ea[0]))
                last = d
    for (el, p, va, vb), n in style_diff.most_common(12):
        out.append(f"  样式 {el} {p}: {va} → {vb}（{n} 个）")
    if len(style_diff) > 12:
        out.append(f"  …样式差异共 {len(style_diff)} 种")
    for (el, s), n in size_diff.most_common(8):
        out.append(f"  尺寸 {el}: {s}（{n} 个）")
    if len(size_diff) > 8:
        out.append(f"  …尺寸差异共 {len(size_diff)} 种")
    for dx, dy, el in shifts[:8]:
        out.append(f"  从 {el} 起整体挪 ({dx:+d}, {dy:+d})")
    if len(shifts) > 8:
        out.append(f"  …位移变化共 {len(shifts)} 段")
    return out


def main() -> None:
    la, lb = sys.argv[1], sys.argv[2]
    a, b = load(la), load(lb)
    props = a["props"]
    assert props == b["props"], "两次量的属性列表不同"
    clean = 0
    keys = [k for k in a["pages"] if k in b["pages"]]  # 只量了部分页面时只比两边都有的
    for key in keys:
        sa, sb = a["pages"][key], b["pages"][key]
        head = (
            f"{key}: 元素 {len(sa.get('els', []))}→{len(sb.get('els', []))}，"
            f"WidgetStyle {sa.get('widgetStyles')}→{sb.get('widgetStyles')}，"
            f"TemplateStyles {sa.get('templateStyles')}→{sb.get('templateStyles')}，"
            f"页高 {sa.get('pageH')}→{sb.get('pageH')}，页宽 {sa.get('pageW')}→{sb.get('pageW')}"
        )
        body = compare(sa, sb, props)
        if (
            not body
            and sa.get("pageH") == sb.get("pageH")
            and sa.get("pageW") == sb.get("pageW")
        ):
            clean += 1
            print(head + "  ✔ 无差异")
        else:
            print(head)
            print("\n".join(body))
    print(f"\n{clean}/{len(keys)} 组完全一致")


if __name__ == "__main__":
    main()
