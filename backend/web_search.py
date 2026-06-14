"""
web_search.py — Ferramenta local de pesquisa na internet para o DigitalMind.

Não usa chave de API: consulta o HTML do DuckDuckGo e devolve resultados com
título, link e resumo. O chat chama esta ferramenta automaticamente quando a
pergunta pedir informação atual/externa.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import unescape
import re
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

import httpx

from settings import WEB_SEARCH_ENABLED, WEB_SEARCH_MAX_RESULTS, WEB_SEARCH_TIMEOUT


WEB_TRIGGER_TERMS = {
    "pesquise",
    "pesquisar",
    "procure",
    "buscar",
    "busque",
    "internet",
    "google",
    "notícia",
    "noticias",
    "notícias",
    "atual",
    "atualmente",
    "hoje",
    "agora",
    "último",
    "ultima",
    "última",
    "latest",
    "preço",
    "cotação",
    "versão",
    "lançamento",
    "lei",
    "jurisprudência",
    "site oficial",
    "fonte",
    "link",
}


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str


def should_search_web(query: str) -> bool:
    if not WEB_SEARCH_ENABLED:
        return False
    lower = query.lower()
    return any(term in lower for term in WEB_TRIGGER_TERMS)


def strip_tags(html: str) -> str:
    text = re.sub(r"<script.*?</script>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_duckduckgo_url(url: str) -> str:
    url = unescape(url)
    parsed = urlparse(url)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        query = parse_qs(parsed.query)
        if "uddg" in query and query["uddg"]:
            return unquote(query["uddg"][0])
    return url


def parse_results(html: str, max_results: int) -> list[SearchResult]:
    result_pattern = re.compile(
        r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
        re.IGNORECASE | re.DOTALL,
    )
    snippet_pattern = re.compile(
        r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>|'
        r'<div[^>]+class="result__snippet"[^>]*>(.*?)</div>',
        re.IGNORECASE | re.DOTALL,
    )

    snippets = [strip_tags("".join(group for group in match.groups() if group)) for match in snippet_pattern.finditer(html)]
    results: list[SearchResult] = []

    for index, match in enumerate(result_pattern.finditer(html)):
        raw_url, raw_title = match.groups()
        title = strip_tags(raw_title)
        url = normalize_duckduckgo_url(raw_url)
        snippet = snippets[index] if index < len(snippets) else ""
        if title and url and not any(existing.url == url for existing in results):
            results.append(SearchResult(title=title, url=url, snippet=snippet))
        if len(results) >= max_results:
            break

    return results


async def search_web(query: str, max_results: int = WEB_SEARCH_MAX_RESULTS) -> list[SearchResult]:
    if not WEB_SEARCH_ENABLED:
        return []

    encoded = quote_plus(query)
    urls = [
        f"https://duckduckgo.com/html/?q={encoded}",
        f"https://html.duckduckgo.com/html/?q={encoded}",
    ]
    headers = {
        "User-Agent": "Mozilla/5.0 DigitalMind/1.0",
        "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.7,en;q=0.6",
    }

    async with httpx.AsyncClient(timeout=WEB_SEARCH_TIMEOUT, headers=headers, follow_redirects=True) as client:
        last_error: Exception | None = None
        for url in urls:
            try:
                response = await client.get(url)
                response.raise_for_status()
                results = parse_results(response.text, max_results)
                if results:
                    return results
            except Exception as exc:
                last_error = exc
                continue
        if last_error:
            raise last_error
    return []


def format_web_results(results: list[SearchResult]) -> str:
    if not results:
        return ""
    lines = []
    for index, result in enumerate(results, start=1):
        lines.append(
            f"[Web {index}] {result.title}\nURL: {result.url}\nResumo: {result.snippet or 'Sem resumo disponível.'}"
        )
    return "\n\n".join(lines)


async def maybe_search_web(query: str) -> tuple[bool, list[SearchResult], str]:
    if not should_search_web(query):
        return False, [], ""
    results = await search_web(query)
    return True, results, format_web_results(results)
