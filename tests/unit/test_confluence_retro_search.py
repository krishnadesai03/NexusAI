from enterprise_ai.integrations.atlassian.confluence_client import filter_retro_pages, retro_search_cql

PAGES = [
    {"id": "1", "title": "Sprint 1 Retro (2026-02-05 to 2026-02-18)"},
    {"id": "10", "title": "Sprint 10 Retro (2026-06-11 to 2026-06-24)"},
    {"id": "21", "title": "Sprint 21 Retro (2026-11-12 to 2026-11-25)"},
    {"id": "t", "title": "Retrospective template"},
]


def test_sprint_filter_keeps_only_the_exact_sprint() -> None:
    assert [p["id"] for p in filter_retro_pages(PAGES, 1)] == ["1"]
    assert [p["id"] for p in filter_retro_pages(PAGES, 21)] == ["21"]


def test_unfiltered_search_keeps_every_retro_but_not_templates() -> None:
    assert [p["id"] for p in filter_retro_pages(PAGES, None)] == ["1", "10", "21"]


def test_cql_is_restricted_to_retro_pages() -> None:
    assert 'title~"Retro"' in retro_search_cql("AP", None)
    assert 'title~"Sprint 6 Retro"' in retro_search_cql("AP", 6)
