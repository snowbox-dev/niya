import pytest

from niya import tools


# 模型說要用 web_search，run_tool 要把關鍵字交給 web_search，並把它的結果傳回來
def test_run_tool_calls_web_search(monkeypatch):
    searched = []

    def fake_web_search(query):
        searched.append(query)
        return "假的搜尋結果"

    monkeypatch.setattr(tools, "web_search", fake_web_search)

    result = tools.run_tool("web_search", {"query": "python"})

    assert searched == ["python"]
    assert result == "假的搜尋結果"


# 模型要求菜單上沒有的工具：要丟出錯誤，不能默默回傳空的結果
def test_run_tool_rejects_unknown_tool():
    with pytest.raises(ValueError):
        tools.run_tool("不存在的工具", {})


# 菜單上的每個工具，都要有模型需要的三樣東西
def test_every_tool_has_name_description_and_schema():
    for tool in tools.TOOLS:
        assert tool["name"]
        assert tool["description"]
        assert tool["input_schema"]["type"] == "object"
