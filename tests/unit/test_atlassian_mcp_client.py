from types import SimpleNamespace

import pytest

from enterprise_ai.integrations.atlassian.mcp_client import AtlassianMCPError, AtlassianMCPSession


class FakeSession:
    def __init__(self, result):
        self.result = result
        self.calls = []

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        return self.result


def _result(*, text: str, is_error: bool = False, structured_content=None):
    return SimpleNamespace(
        content=[SimpleNamespace(text=text)],
        is_error=is_error,
        structured_content=structured_content,
    )


async def test_call_reports_plain_text_mcp_errors() -> None:
    session = FakeSession(_result(text="Failed to fetch accessible products: 401", is_error=True))
    client = AtlassianMCPSession(session, "cloud-1", SimpleNamespace())

    with pytest.raises(AtlassianMCPError, match="401"):
        await client.call("searchJiraIssuesUsingJql", {"jql": 'project = "KAN"'})


async def test_call_accepts_legacy_text_data_envelope() -> None:
    session = FakeSession(_result(text='{"data": {"issues": []}}'))
    client = AtlassianMCPSession(session, "cloud-1", SimpleNamespace())

    result = await client.call("searchJiraIssuesUsingJql", {"jql": 'project = "KAN"'})

    assert result == {"issues": []}
    assert session.calls[0][1]["cloudId"] == "cloud-1"


async def test_call_accepts_v2_structured_content() -> None:
    session = FakeSession(_result(text="", structured_content={"issues": []}))
    client = AtlassianMCPSession(session, "cloud-1", SimpleNamespace())

    assert await client.call("searchJiraIssuesUsingJql", {}) == {"issues": []}


class FakeMCPSession:
    def __init__(self, data):
        self.data = data
        self.calls = []

    async def call(self, tool_name, arguments):
        self.calls.append((tool_name, arguments))
        return self.data


async def test_confluence_search_reads_v2_and_legacy_result_shapes() -> None:
    from enterprise_ai.integrations.atlassian.mcp_client import ConfluenceMCPClient

    session = FakeMCPSession(
        {
            "results": [
                {"id": "1", "title": "Sprint 1 Retro (2026-02-05 to 2026-02-18)"},
                {"content": {"id": "10"}, "title": "Sprint 10 Retro (2026-06-11 to 2026-06-24)"},
            ]
        }
    )
    client = ConfluenceMCPClient(session)

    assert await client.search_pages(sprint_index=1) == [{"id": "1", "title": "Sprint 1 Retro (2026-02-05 to 2026-02-18)"}]
    assert [p["id"] for p in await client.search_pages()] == ["1", "10"]
    assert session.calls[0][1]["limit"] == 50
