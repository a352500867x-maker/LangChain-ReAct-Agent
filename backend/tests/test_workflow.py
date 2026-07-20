import pytest
from app.ai.workflow import classify_intent


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("怎样清理滚刷", "knowledge"),
        ("机器人无法回充，显示异常", "troubleshoot"),
        ("生成我的本月使用报告", "report"),
        ("我要联系售后创建工单", "ticket"),
    ],
)
def test_intent_routing(query: str, expected: str):
    assert classify_intent(query) == expected
