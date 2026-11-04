"""剿灭关卡页补回标题前换行（scripts/annihilation_heading_newline_apply.py）的单测。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from annihilation_heading_newline_apply import rewrite

CALL = "{{剿灭作战进度奖励\n|100={{材料消耗|资质凭证|5}} {{材料消耗|龙门币|5000}}\n|400={{材料消耗|合成玉|600}}\n}}"


def test_glued_heading_gets_its_line_back() -> None:
    text = f"x\n\n{CALL}==注释与链接==\n<references/>\n{{{{关卡导航}}}}"
    assert (
        rewrite(text) == f"x\n\n{CALL}\n==注释与链接==\n<references/>\n{{{{关卡导航}}}}"
    )


def test_other_headings_and_page_end() -> None:
    assert (
        rewrite(f"{CALL}==环境调控装置==\n{{{{关卡装置}}}}")
        == f"{CALL}\n==环境调控装置==\n{{{{关卡装置}}}}"
    )
    assert rewrite(f"{CALL}===小节===") == f"{CALL}\n===小节==="


def test_already_fine_is_untouched() -> None:
    text = f"{CALL}\n==注释与链接==\n"
    assert rewrite(text) == text
    assert rewrite(rewrite(f"{CALL}==注释与链接==")) == f"{CALL}\n==注释与链接=="


def test_non_heading_after_call_is_untouched() -> None:
    for tail in ("<references/>", "{{关卡导航}}", "==未闭合", " 注释=="):
        assert rewrite(CALL + tail) == CALL + tail
