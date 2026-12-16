"""Tools layer — real side effects the agents may call.

- web_search: find job-market sources (Tavily)
- scrape_url: pull readable article text (trafilatura → readability → BeautifulSoup)
"""

from __future__ import annotations

import os
import re

import requests
import trafilatura
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from langchain.tools import tool
from readability import Document
from tavily import TavilyClient

load_dotenv()

_tavily: TavilyClient | None = None


def _client() -> TavilyClient:
    global _tavily
    if _tavily is None:
        key = os.getenv("TAVILY_API_KEY")
        if not key:
            raise ValueError("Set TAVILY_API_KEY in .env")
        _tavily = TavilyClient(api_key=key)
    return _tavily


@tool
def web_search(query: str) -> str:
    """Search the web for recent job-market information. Returns titles, URLs, snippets."""
    results = _client().search(query=query, max_results=5)
    chunks: list[str] = []
    for r in results.get("results", []):
        chunks.append(
            f"Title: {r.get('title', '')}\n"
            f"URL: {r.get('url', '')}\n"
            f"Snippet: {(r.get('content') or '')[:300]}\n"
        )
    return "\n----\n".join(chunks) if chunks else "No search results found."


@tool
def scrape_url(url: str) -> str:
    """Scrape and extract clean readable content from a URL (up to ~5000 chars)."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }
    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        html = response.text

        extracted = trafilatura.extract(
            html, include_comments=False, include_tables=False
        )
        if extracted and len(extracted.strip()) > 200:
            return re.sub(r"\s+", " ", extracted).strip()[:5000]

        doc = Document(html)
        soup = BeautifulSoup(doc.summary(), "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form"]):
            tag.decompose()
        text = soup.get_text(separator=" ", strip=True)
        if text and len(text.strip()) > 200:
            return re.sub(r"\s+", " ", text).strip()[:5000]

        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form"]):
            tag.decompose()
        cleaned = re.sub(r"\s+", " ", soup.get_text(separator=" ", strip=True)).strip()
        return cleaned[:5000] if cleaned else "Could not extract meaningful content."

    except requests.Timeout:
        return "Request timed out while scraping the URL."
    except requests.HTTPError as exc:
        return f"HTTP error occurred: {exc}"
    except Exception as exc:  # noqa: BLE001
        return f"Could not scrape URL: {exc}"
