"""
title: DokuWiki Fetch
description: Fetch the raw wiki source of a DokuWiki page by ID or URL.
"""

import os
import re
from urllib.parse import urlsplit, unquote
import requests
from pydantic import Field

# Hard-coded DokuWiki base URL (no trailing slash).
DOKUWIKI_URL = "https://wiki.tuerantuer.org"


def _resolve_page_id(page: str) -> str:
    """
    Accept either a page ID (e.g. 'technischeteams:cms:skripte') or a full
    DokuWiki URL and return a normalized colon-separated page ID.
    """
    page = page.strip()
    if not page:
        return ""

    if "://" in page:
        path = urlsplit(page).path
    else:
        path = page

    path = unquote(path).strip()
    path = path.lstrip("/")
    # Strip optional DokuWiki entry script.
    path = re.sub(r"^(doku\.php/?|lib/exe/[^/]+/?)", "", path)
    # DokuWiki uses ':' as namespace separator; URLs use '/'.
    page_id = path.replace("/", ":").strip(":")
    return page_id


class Tools:
    def __init__(self):
        pass

    def fetch_dokuwiki_page(
        self,
        page: str = Field(
            ...,
            description=(
                "DokuWiki page to fetch. Accepts either a colon-separated page ID "
                "(e.g. 'technischeteams:cms:skripte') or a full page URL."
            ),
        ),
    ) -> str:
        """
        Fetch the raw wiki source of the given DokuWiki page and return it as
        plain text.
        """
        page_id = _resolve_page_id(page)
        if not page_id:
            return "Error: no page id or URL provided."

        url = DOKUWIKI_URL.rstrip("/") + "/" + page_id.replace(":", "/")
        params = {"do": "export_raw"}

        auth = None
        user = os.getenv("DOKUWIKI_USER")
        password = os.getenv("DOKUWIKI_PASSWORD")
        if user and password:
            auth = (user, password)

        try:
            resp = requests.get(url, params=params, auth=auth, timeout=15)
        except requests.RequestException as e:
            return f"Error contacting DokuWiki: {e}"

        if resp.status_code == 404:
            return f"Page not found: {page_id}"
        if resp.status_code == 401 or resp.status_code == 403:
            return f"Access denied for page: {page_id}"
        if not resp.ok:
            return f"Error fetching page {page_id}: HTTP {resp.status_code}"

        content = resp.text
        if not content.strip():
            return f"Page {page_id} is empty."

        return f"# {page_id}\nSource: {resp.url}\n\n{content}"
