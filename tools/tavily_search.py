import config
import requests
from models import WebSearchResult, WebArticle

def web_search(query: str) -> WebSearchResult:
    """
    Perform a web search using the Tavily API.

    Args:
        query (str): The search query.
        max_results (int): The maximum number of results to return.

    Returns:
        WebSearchResult: A list of search results, each represented as a dictionary.
    """

    headers = {
        "Authorization": f"Bearer {config.TAVILY_KEY}",
        "Content-Type": "application/json"
    }
    params = {
        "query": query,
        "max_results": config.TAVILY_MAX_RESULTS,
        "include_published_date": True
    }

    try:
        response = requests.post(config.TAVILY_URL, headers=headers, json=params, timeout=config.TAVILY_TIMEOUT)
        if response.status_code != 200:
            return WebSearchResult(query=query, status="failed", articles=[], error=f"HTTP {response.status_code}: {response.json().get('detail', {}).get('error', 'Unknown error')}")
        results = response.json().get("results", [])
        articles = [WebArticle(title=article["title"], url=article["url"], 
                               content=article.get("content"), score=article.get("score"), 
                               published_date=article.get("published_date")) for article in results]
        return WebSearchResult(query=query, status="completed", articles=articles)
    except requests.RequestException as e:
        return WebSearchResult(query=query, status="failed", articles=[], error=str(e))