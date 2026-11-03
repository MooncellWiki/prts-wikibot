"""把干员的精零 / 精二立绘、半身像、头像换成 torappu.prts.wiki 上的游戏内现行版本。

起因是讨论区反馈「明椒、白面鸮的精零、精二立绘异常模糊」：站内这两人的立绘是 1024² 的旧图，
放大看有压缩糊块；torappu 上同一张是现行客户端解出来的（明椒 2048²，白面鸮 1316² / 1524²），构图一致。
半身像、头像尺寸不变，但站内版本有色块和色带，也一并换掉。

每个干员 6 个文件，按游戏内 ID 到 torappu 取（`/assets/<目录>/<文件>.png` 即其 `raw/` 下的文件）：

    立绘_<名>_1 / _2      char_arts/<id>_1 / _2
    半身像_<名>_1 / _2    char_portrait/<id>_1 / _2
    头像_<名> / _2        char_avatar/<id> / <id>_2

不传的情况（打印原因跳过，不猜）：torappu 取不到或不是 PNG；立绘不是正方形或比站内现版本小；
半身像 / 头像尺寸与站内现版本不同；内容与站内现版本完全相同（sha1 一致）。
皮肤（_skin1 …）不在这里：两人的皮肤立绘与 torappu 一致。

    uv run python scripts/char_art_reupload_apply.py 明椒 白面鸮 --dry-run   # 只比对、不上传
    uv run python scripts/char_art_reupload_apply.py 明椒 白面鸮             # 线上落地

回滚：文件页「文件历史」里把上一版恢复回来即可。
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wikibot.config import get_settings, load_config  # noqa: E402
from wikibot.wiki import Wiki  # noqa: E402

SCRIPT = "prts-skin-migration/scripts/char_art_reupload_apply.py"
TORAPPU = "https://torappu.prts.wiki/assets/"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


@dataclass
class Asset:
    filename: str  # 站内文件名，不带「文件:」
    torappu: str  # torappu assets/ 下的路径
    kind: str  # 立绘 / 半身像 / 头像


def assets_for(name: str, char_id: str) -> list[Asset]:
    return [
        Asset(f"立绘_{name}_1.png", f"char_arts/{char_id}_1.png", "立绘"),
        Asset(f"立绘_{name}_2.png", f"char_arts/{char_id}_2.png", "立绘"),
        Asset(f"半身像_{name}_1.png", f"char_portrait/{char_id}_1.png", "半身像"),
        Asset(f"半身像_{name}_2.png", f"char_portrait/{char_id}_2.png", "半身像"),
        Asset(f"头像_{name}.png", f"char_avatar/{char_id}.png", "头像"),
        Asset(f"头像_{name}_2.png", f"char_avatar/{char_id}_2.png", "头像"),
    ]


def png_size(data: bytes) -> tuple[int, int] | None:
    if not data.startswith(PNG_MAGIC) or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


async def char_ids(wiki: Wiki, names: list[str]) -> dict[str, str]:
    quoted = ",".join("'" + n.replace("'", "\\'") + "'" for n in names)
    data = await wiki.get(
        action="cargoquery",
        tables="chara",
        fields="cn,charId",
        where=f"cn IN ({quoted})",
        limit=len(names),
    )
    return {row["title"]["cn"]: row["title"]["charId"] for row in data["cargoquery"]}


async def imageinfo(wiki: Wiki, filenames: list[str]) -> dict[str, dict]:
    data = await wiki.get(
        action="query",
        titles="|".join(f"文件:{f}" for f in filenames),
        prop="imageinfo",
        iiprop="size|sha1|timestamp|user",
    )
    out: dict[str, dict] = {}
    for page in data["query"]["pages"]:
        info = page.get("imageinfo")
        # API 把标题里的下划线规范化成空格，换回来对上传入的文件名
        title = page["title"].removeprefix("文件:").replace(" ", "_")
        out[title] = info[0] if info else {}
    return out


def check(asset: Asset, new: bytes, cur: dict) -> str | None:
    """返回不传的原因；可以传时返回 None。"""
    size = png_size(new)
    if size is None:
        return "torappu 返回的不是 PNG"
    w, h = size
    if not cur:
        return "站内没有这个文件（只覆盖已有文件，不新建）"
    if hashlib.sha1(new).hexdigest() == cur["sha1"]:
        return "与站内现版本完全相同"
    cw, ch = cur["width"], cur["height"]
    if asset.kind == "立绘":
        if w != h:
            return f"torappu 立绘不是正方形（{w}×{h}）"
        if w < cw:
            return f"torappu 立绘 {w}² 比站内 {cw}×{ch} 还小"
    elif (w, h) != (cw, ch):
        return f"尺寸 {w}×{h} 与站内 {cw}×{ch} 不同，可能取错了图"
    return None


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="+", help="干员中文名，如 明椒 白面鸮")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("-c", "--config", type=Path)
    ns = ap.parse_args()

    cfg = load_config(ns.config)
    print(f"目标站点：{cfg.api_url}")
    settings = get_settings()
    async with (
        Wiki(cfg.api_url, cfg.user_agent, cfg.client, dry_run=ns.dry_run) as wiki,
        httpx.AsyncClient(
            headers={"User-Agent": cfg.user_agent}, timeout=60, follow_redirects=True
        ) as http,
    ):
        username, password = settings.require_credentials()
        await wiki.login(username, password)

        ids = await char_ids(wiki, ns.names)
        if missing := [n for n in ns.names if n not in ids]:
            raise SystemExit(f"✘ chara 表里查不到：{'、'.join(missing)}")

        uploaded = 0
        for name in ns.names:
            char_id = ids[name]
            print(f"\n=== {name}（{char_id}）")
            assets = assets_for(name, char_id)
            infos = await imageinfo(wiki, [a.filename for a in assets])
            for asset in assets:
                res = await http.get(TORAPPU + asset.torappu.replace("#", "%23"))
                if res.status_code != 200:
                    code = res.status_code
                    print(f"  - {asset.filename}: torappu 返回 {code}，跳过")
                    continue
                new, cur = res.content, infos.get(asset.filename, {})
                if reason := check(asset, new, cur):
                    print(f"  - {asset.filename}: {reason}，跳过")
                    continue
                w, h = png_size(new)  # type: ignore[misc]
                cw, ch = cur["width"], cur["height"]
                comment = (
                    f"换成游戏内现行版本（torappu {asset.torappu}，{w}×{h}；"
                    f"原 {cw}×{ch} 压缩模糊）。见 {SCRIPT}"
                )
                await wiki.upload(asset.filename, new, comment)
                uploaded += 1
                mark = "[dry-run]" if ns.dry_run else "✔"
                print(
                    f"  {mark} {asset.filename}: {cw}×{ch} {cur['size']:,}B"
                    f" → {w}×{h} {len(new):,}B"
                )

        if uploaded and not ns.dry_run:
            purged = await wiki.purge(ns.names)
            print(f"\n已清缓存 {purged} 页（{'、'.join(ns.names)}）")
        print(f"\n共上传 {uploaded} 个文件")


if __name__ == "__main__":
    asyncio.run(main())
