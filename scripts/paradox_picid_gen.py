"""从游戏数据生成 模板:悖论模拟/picId 的源文件（migration/paradox/模板_悖论模拟_picId.wiki）：
悖论模拟标题 → 关卡载入图 id（handbook_info_table.json 的 handbookStageData[*].loadingPicId，
加上 story_ 前缀，与 模板:悖论模拟 的 picId 参数、文件:悖论模拟_story_*.png 的命名一致）。

干员页的 picId 参数都留空，模板按标题来这里查；游戏出了新的悖论模拟就重跑一次，再跑 paradox_apply.py。
见 migration/paradox/README.md。

    uv run python scripts/paradox_picid_gen.py path/to/handbook_info_table.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

OUT = (
    Path(__file__).resolve().parents[1]
    / "migration"
    / "paradox"
    / "模板_悖论模拟_picId.wiki"
)
HEAD = "<includeonly>{{#switch:{{{1|}}}\n"
TAIL = (
    "}}</includeonly><noinclude>"
    "[[模板:悖论模拟]] 的关卡入口底图：悖论模拟标题 → 关卡载入图 id（[[:文件:悖论模拟_story_loading4.png|文件:悖论模拟_<id>.png]]）。"
    "干员页没填 <code>picId</code> 时模板按 <code>name</code> 来这里查；查不到或文件还没上传时入口是纯深灰底。\n\n"
    "数据取自游戏 <code>handbook_info_table.json</code> 的 <code>loadingPicId</code>（加 <code>story_</code> 前缀），"
    "由 prts-skin-migration <code>scripts/paradox_picid_gen.py</code> 生成，新增悖论模拟时在对应的一行里加上标题即可。"
    "</noinclude>\n"
)


def main() -> None:
    stages = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))[
        "handbookStageData"
    ]
    groups: dict[str, list[tuple[int, str]]] = {}
    seen: set[str] = set()
    for stage in stages.values():
        name = stage["name"].strip()
        if name in seen or any(c in name for c in "|={}"):
            raise SystemExit(f"标题重复或带 #switch 写不了的字符：{name!r}")
        seen.add(name)
        groups.setdefault(stage["loadingPicId"], []).append(
            (stage["stageGetTime"], name)
        )
    lines = [
        "|" + "|".join(name for _, name in sorted(names)) + f"=story_{pic}\n"
        for pic, names in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]
    OUT.write_text(HEAD + "".join(lines) + TAIL, encoding="utf-8")
    print(f"{len(seen)} 个标题、{len(groups)} 张载入图 → {OUT}")


if __name__ == "__main__":
    main()
