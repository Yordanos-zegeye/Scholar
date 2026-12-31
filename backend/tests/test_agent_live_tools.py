import pytest

from app.agent.tools import AGENT_TOOLS, is_safe_public_url


def test_agent_tools_include_live_fallback_tools():
    names = {t["function"]["name"] for t in AGENT_TOOLS}
    assert "search_live_web" in names
    assert "fetch_and_ingest_url" in names
    assert "request_recrawl" in names


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://localhost:8000/api/health",
        "http://127.0.0.1:5432/",
        "http://host.docker.internal:11434/api/tags",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/admin",
        "http://192.168.1.1/",
        "file:///etc/passwd",
        "ftp://example.com/file.pdf",
    ],
)
def test_is_safe_public_url_blocks_internal_and_non_http(bad_url):
    assert is_safe_public_url(bad_url) is False


def test_is_safe_public_url_allows_public_https():
    assert is_safe_public_url("https://www.chevening.org/scholarships/") is True
    assert is_safe_public_url("https://www.ox.ac.uk/clarendon") is True
