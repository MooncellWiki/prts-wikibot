"""时装回廊迁移：模板边界、幂等、预览与发布前检查，全部离线。"""

import re
import sys
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from skin_gallery_apply import (
    expand_slider,
    migrate,
    replace_carousel,
    replace_home,
    require_published_assets,
)

from wikibot.config import ClientConfig
from wikibot.models import Page
from wikibot.wiki import Wiki, WikiError


def test_expand_slider_preserves_order_hidden_slots_and_original() -> None:
    def slot(key: str) -> str:
        return (
            f'<div class="swiper-slide" style="<!--{{$imgdis_{key}|x}}-->">'
            f'<img src="<!--{{$sliderimg_{key}|x}}-->"></div>'
        )

    old = "\n".join(slot(key) for key in [*map(str, range(10, 0, -1)), "default"])
    new = expand_slider(old)
    assert re.findall(r"\$sliderimg_(\d+|default)\|", new) == [
        *map(str, range(20, 0, -1)),
        "default",
    ]
    assert "$imgdis_20|" in new
    assert old in new
    assert expand_slider(new) == new
    with pytest.raises(ValueError, match="槽位结构已变化"):
        expand_slider("unknown format")


def test_carousel_keeps_nested_template_boundaries_and_operating_table() -> None:
    source = (
        "__NOTOC__\n{{时装回廊/轮播\n|图1={{filepath:宣传图.png|nowiki}}\n"
        "|名称=时代\n}}\n==时装==\n{{干员时装|价格=18}}"
    )
    new = replace_carousel(source, "epoque")
    assert new == (
        "__NOTOC__\n{{#Widget:SkinGalleryV2|mode=carousel|brand=epoque}}\n"
        "==时装==\n{{干员时装|价格=18}}"
    )
    assert replace_carousel(new, "epoque") == new
    with pytest.raises(ValueError, match="括号不匹配"):
        replace_carousel("{{时装回廊/轮播", "epoque")
    with pytest.raises(ValueError, match="恰有一个"):
        replace_carousel("{{时装回廊/轮播}}{{时装回廊/轮播}}", "epoque")


def test_home_is_idempotent_and_rejects_ambiguous_source() -> None:
    new = replace_home("{{Ads}}\n{{时装回廊}}")
    assert new == "{{Ads}}\n{{#Widget:SkinGalleryV2}}"
    assert replace_home(new) == new
    with pytest.raises(ValueError, match="恰有一个"):
        replace_home("{{时装回廊}}{{时装回廊}}")


async def test_preview_backs_up_without_editing_or_purging(tmp_path) -> None:
    wiki = AsyncMock(spec=Wiki)
    wiki.dry_run = True
    wiki.read.return_value = Page(title="时装回廊", revid=42, content="{{时装回廊}}")
    await migrate(wiki, "home", tmp_path)
    assert (tmp_path / "时装回廊.42.before.wiki").read_text() == "{{时装回廊}}"
    assert (
        tmp_path / "时装回廊.42.after.wiki"
    ).read_text() == "{{#Widget:SkinGalleryV2}}"
    wiki.edit.assert_not_awaited()
    wiki.purge.assert_not_awaited()


async def test_unpublished_widget_blocks_writes(tmp_path) -> None:
    wiki = AsyncMock(spec=Wiki)
    wiki.dry_run = False
    wiki.read.return_value = Page(title="Widget:SkinGalleryV2", missing=True)
    with pytest.raises(RuntimeError, match="请先发布"):
        await migrate(wiki, "home", tmp_path)
    wiki.edit.assert_not_awaited()
    wiki.purge.assert_not_awaited()


async def test_html_instead_of_kv_image_blocks_migration() -> None:
    wiki = AsyncMock(spec=Wiki)
    wiki.read.return_value = Page(
        title="Widget:SkinGalleryV2",
        content='<div class="prts-skin-gallery-v2"></div>'
        '<script src="https://static.prts.wiki/widgets/production/main.js"></script>',
    )
    requested = []

    def handler(request):
        requested.append(str(request.url))
        if request.url.path.endswith("skin_table.json"):
            return httpx.Response(
                200,
                json={
                    "brandList": {
                        "a": {"brandId": "ambienceSynesthesia", "kvImgIdList": []}
                    }
                },
            )
        return httpx.Response(200, headers={"content-type": "text/html"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        wiki.http = client
        with pytest.raises(RuntimeError, match="default_kv_ambienceSynesthesia"):
            await require_published_assets(wiki, "home")
    assert requested[-1].endswith("/default_kv_ambienceSynesthesia.png")


async def test_existing_dev_page_conflict_is_not_overwritten(tmp_path) -> None:
    wiki = AsyncMock(spec=Wiki)
    wiki.dry_run = False
    wiki.read.return_value = Page(
        title="Widget:SkinGalleryV2/dev",
        revid=42,
        content='<div class="prts-skin-gallery-v2">old</div>',
    )
    wiki.edit.side_effect = WikiError("editconflict", "页面已被修改")
    with pytest.raises(WikiError, match="editconflict"):
        await migrate(wiki, "dev", tmp_path)
    assert wiki.edit.call_args.kwargs == {
        "baserevid": 42,
        "nocreate": True,
        "createonly": False,
    }
    wiki.purge.assert_not_awaited()


async def test_new_page_creation_uses_createonly() -> None:
    sent = {}

    def handler(request):
        params = dict(httpx.QueryParams(request.content.decode()))
        if request.method == "GET":
            return httpx.Response(200, json={"query": {"tokens": {"csrftoken": "T"}}})
        sent.update(params)
        return httpx.Response(200, json={"edit": {"result": "Success", "newrevid": 7}})

    async with Wiki(
        "https://wiki.invalid/api.php",
        "test",
        ClientConfig(edit_delay=0),
        transport=httpx.MockTransport(handler),
    ) as wiki:
        await wiki.edit("Widget:X/dev", "new", "test", nocreate=False, createonly=True)
        with pytest.raises(ValueError, match="不能同时启用"):
            await wiki.edit("Widget:X/dev", "new", "test", createonly=True)
    assert sent["createonly"] == "1"
    assert "nocreate" not in sent
