"""
title: DokuWiki Search
description: Search pages in a DokuWiki instance via the standard HTML search action and return matching page URLs.
"""

import html as html_mod
import os
import re
from urllib.parse import urljoin, urlsplit, urlunsplit
import requests
from pydantic import Field

# Hard-coded DokuWiki base URL (no trailing slash).
DOKUWIKI_URL = "https://wiki.tuerantuer.org"


_RESULT_BLOCK = re.compile(
    r'<div\b[^>]*\bclass="[^"]*\bsearch_fullpage_result\b[^"]*"[^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_WIKILINK1 = re.compile(
    r'<a\b[^>]*\bhref="([^"]+)"[^>]*\bclass="[^"]*\bwikilink1\b[^"]*"[^>]*>(.*?)</a>',
    re.DOTALL | re.IGNORECASE,
)
_TITLE_ATTR = re.compile(r'\btitle="([^"]+)"', re.IGNORECASE)
_SNIPPET = re.compile(
    r'<dd\b[^>]*\bclass="[^"]*\bsnippet\b[^"]*"[^>]*>(.*?)</dd>',
    re.DOTALL | re.IGNORECASE,
)
_TAG = re.compile(r"<[^>]+>")


def _clean_text(raw: str) -> str:
    text = _TAG.sub(" ", raw)
    text = html_mod.unescape(text)
    return " ".join(text.split())


def _strip_highlight(url: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


class Tools:
    def __init__(self):
        pass

    def search_dokuwiki(
        self,
        query: str = Field(
            ..., description="Full-text search query to run against the DokuWiki."
        ),
    ) -> str:
        """
        Search the configured DokuWiki for the given query and return a list of
        matching pages (page ID, URL, and a short snippet) parsed from the
        standard HTML search results page.
        """
        base = DOKUWIKI_URL.rstrip("/") + "/"
        params = {"do": "search", "q": query}

        auth = None
        user = os.getenv("DOKUWIKI_USER")
        password = os.getenv("DOKUWIKI_PASSWORD")
        if user and password:
            auth = (user, password)

        try:
            resp = requests.get(base, params=params, auth=auth, timeout=15)
            resp.raise_for_status()
        except requests.RequestException as e:
            return f"Error contacting DokuWiki: {e}"

        html = resp.text

        results = []
        seen_urls = set()

        for block in _RESULT_BLOCK.findall(html):
            link = _WIKILINK1.search(block)
            if not link:
                continue
            href, label = link.group(1), link.group(2)
            href = html_mod.unescape(href)
            url = _strip_highlight(urljoin(base, href))
            if url in seen_urls:
                continue
            seen_urls.add(url)

            title_match = _TITLE_ATTR.search(link.group(0))
            page_id = title_match.group(1) if title_match else _clean_text(label)

            snippet_match = _SNIPPET.search(block)
            snippet = _clean_text(snippet_match.group(1)) if snippet_match else ""
            if len(snippet) > 280:
                snippet = snippet[:277].rstrip() + "..."

            results.append((page_id, url, snippet))

        if not results:
            return f"No results found for: {query}"

        lines = [f"Found {len(results)} result(s) for '{query}':", ""]
        for page_id, url, snippet in results:
            lines.append(f"- {page_id}: {url}")
            if snippet:
                lines.append(f"  {snippet}")
        return "\n".join(lines)
