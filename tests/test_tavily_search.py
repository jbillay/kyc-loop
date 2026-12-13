import requests

from tools.tavily_search import web_search
import pytest

class FakeError:
    def __init__(self, status_code):
        self.status_code = status_code

    def json(self):
        return {"detail": {"error": "boom"}}

class FakeResponse:
    status_code = 200

    def json(self):
        return {"results": [
            {"id": "1", "title": "Alpha fined", "url": "https://example.org/a",
             "content": "Alpha was fined.", "score": 0.9,
             "published_date": "2026-01-15"},
            {"id": "2", "title": "Beta fined", "url": "https://example.org/b",
             "content": "Beta was fined.", "score": 0.8},

        ]}

def test_web_search_returns_articles(monkeypatch):
    sent = {}

    def fake_post(url, **kwargs):
        sent.update(kwargs)
        return FakeResponse()

    monkeypatch.setattr("tools.tavily_search.requests.post", fake_post)

    result = web_search("Alpha")

    assert sent["json"]["query"] == "Alpha"
    assert "timeout" in sent
    assert sent["json"]["include_published_date"] is True
    assert "data" not in sent
    assert result.status == "completed"
    assert result.query == "Alpha"
    assert len(result.articles) == 2
    assert result.articles[0].title == "Alpha fined"
    assert result.articles[0].url == "https://example.org/a"
    assert result.articles[0].published_date == "2026-01-15"
    assert result.articles[1].title == "Beta fined"
    assert result.articles[1].url == "https://example.org/b"
    assert result.articles[1].published_date is None

@pytest.mark.parametrize("status", [401, 429, 432, 500])
def test_web_search_raises_on_error(monkeypatch, status):
    def fake_post(url, **kwargs):
        return FakeError(status)

    monkeypatch.setattr("tools.tavily_search.requests.post", fake_post)

    result = web_search("Alpha")
    assert result.status == "failed"
    assert result.query == "Alpha"
    assert len(result.articles) == 0

def test_web_search_network_error_is_failed(monkeypatch):
    def fake_post(url, **kwargs):
        raise requests.ConnectionError("network down")

    monkeypatch.setattr("tools.tavily_search.requests.post", fake_post)

    result = web_search("Alpha")

    assert result.status == "failed"
    assert result.articles == []
    assert "network down" in result.error