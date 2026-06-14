"""
SearXNG and DuckDuckGo search clients — DDGS-backed for reliability
"""
import asyncio
import aiohttp
from typing import List, Dict, Optional
from dataclasses import dataclass

from backend.core.config import settings


@dataclass
class SearchResult:
    title: str
    url: str
    content: str
    engine: str = "duckduckgo"
    score: float = 0.0
    published_date: str = ""


class SearxngClient:
    """Self-hosted meta-search client"""

    def __init__(self, base_url: str = None):
        self.base_url = (base_url or settings.SEARXNG_URL).rstrip('/')
        self.search_endpoint = f"{self.base_url}/search"

    async def search(self, query: str, categories: Optional[List[str]] = None,
                     engines: Optional[List[str]] = None, pages: int = 1) -> List[SearchResult]:
        results = []
        async with aiohttp.ClientSession() as session:
            for page in range(1, pages + 1):
                params = {'q': query, 'format': 'json', 'pageno': page, 'safesearch': '0'}
                if categories:
                    params['categories'] = ','.join(categories)
                if engines:
                    params['engines'] = ','.join(engines)
                try:
                    async with session.get(self.search_endpoint, params=params,
                                           timeout=aiohttp.ClientTimeout(total=30)) as response:
                        if response.status == 200:
                            data = await response.json()
                            for r in data.get('results', []):
                                results.append(SearchResult(
                                    title=r.get('title', ''),
                                    url=r.get('url', ''),
                                    content=r.get('content', ''),
                                    engine=r.get('engine', 'searxng'),
                                    score=r.get('score', 0.0),
                                    published_date=r.get('publishedDate', '')
                                ))
                except Exception as e:
                    print(f"SearXNG search error on page {page}: {e}")
        return results

    async def search_persona(self, **kwargs) -> Dict[str, List[SearchResult]]:
        return await _build_persona_queries(self.search, **kwargs)


class DuckDuckGoClient:
    """
    Search client using the duckduckgo-search library (DDGS v7+).
    Uses TLS impersonation — reliable, no HTML scraping, no anti-bot issues.
    """

    def _ddgs_search_sync(self, query: str, max_results: int, retries: int = 2) -> list:
        """Synchronous DDGS call with retry on rate limit."""
        try:
            from duckduckgo_search import DDGS
            from duckduckgo_search.exceptions import DuckDuckGoSearchException
            import time

            for attempt in range(retries + 1):
                try:
                    with DDGS() as ddgs:
                        return list(ddgs.text(query, max_results=max_results))
                except DuckDuckGoSearchException as e:
                    if ('202' in str(e) or 'Ratelimit' in str(e)) and attempt < retries:
                        wait = 2 ** attempt
                        print(f"[DDGS] Rate limited on '{query[:50]}', retrying in {wait}s...")
                        time.sleep(wait)
                        continue
                    print(f"[DDGS] search error for '{query[:60]}': {e}")
                    return []
                except Exception as e:
                    print(f"[DDGS] search error for '{query[:60]}': {e}")
                    return []
        except ImportError:
            print("[DDGS] duckduckgo-search not installed.")
            return []
        return []

    async def search(self, query: str, max_results: int = 20) -> List[SearchResult]:
        try:
            loop = asyncio.get_running_loop()
            raw = await loop.run_in_executor(None, self._ddgs_search_sync, query, max_results)
            return [
                SearchResult(
                    title=r.get('title', ''),
                    url=r.get('href', r.get('url', '')),
                    content=r.get('body', r.get('content', '')),
                    engine='duckduckgo',
                    published_date=r.get('published', '')
                )
                for r in raw
                if r.get('href') or r.get('url')
            ]
        except Exception as e:
            print(f"[DDGS] async search error: {e}")
            return []

    async def search_persona(self, **kwargs) -> Dict[str, List[SearchResult]]:
        return await _build_persona_queries(self.search, **kwargs)


async def _build_persona_queries(search_fn, **kwargs) -> Dict[str, List[SearchResult]]:
    """
    Shared persona search logic for both SearXNG and DDGS clients.
    Builds targeted, context-aware OSINT queries for individual profiling.
    """
    # Resolve primary target identifier
    target = (
        kwargs.get('name') or kwargs.get('full_name') or
        kwargs.get('username') or kwargs.get('email') or
        kwargs.get('phone') or kwargs.get('domain') or
        kwargs.get('ip') or ''
    )
    if not target:
        return {}

    # Optional context that narrows results to a specific individual
    institution = kwargs.get('institution', '').strip()
    location = kwargs.get('location', '').strip()

    # Build context suffix for queries that benefit from narrowing
    ctx = ''
    if institution:
        ctx += f' "{institution}"'
    if location:
        ctx += f' "{location}"'

    # Quoted name for exact-match queries (critical for common names)
    q = f'"{target}"'

    queries = {
        # Social profiles — avoid site: operator (rate-limited); use platform name as keyword
        'social':       f'{q} instagram bio OR twitter profile OR facebook',
        # LinkedIn specifically — snippet often has name + headline + location
        'professional': f'{q} linkedin profile{ctx}',
        # GitHub, GitLab, Stack Overflow
        'dev':          f'{q} github OR gitlab OR stackoverflow',
        # News, blogs, interviews — use context to disambiguate common names
        'news_context': f'{q}{ctx} news OR interview OR article OR blog',
        # Breach/leak databases
        'breaches':     f'{q} breach OR leak OR pastebin OR "data exposed"',
        # PDFs from official sources — admission lists, results, directories
        'documents':    f'{q}{ctx} filetype:pdf OR admission OR enrollment OR result OR directory',
        # Academic profile pages, college websites
        'academic':     f'{q}{ctx} college OR university OR student OR department OR graduation',
        # Contact/identity info
        'identity':     f'{q}{ctx} phone OR email OR contact OR address OR whatsapp',
        # Government/official records
        'government':   f'{q} site:gov.in OR site:nic.in OR site:ac.in',
    }

    # If institution given, add a direct institution-site search
    if institution:
        # Derive domain hint from institution name (e.g. "Marian Engineering" -> "marian")
        inst_slug = institution.lower().split()[0]
        queries['institution_site'] = f'"{target}" site:{inst_slug}.ac.in OR "{target}" "{institution}"'

    sem = asyncio.Semaphore(2)

    async def throttled_search(key, query):
        async with sem:
            try:
                res = await search_fn(query, max_results=10)
                await asyncio.sleep(1.0)
                return key, res
            except Exception as e:
                print(f"[DDGS] Error on '{key}' search: {e}")
                return key, []

    tasks = [throttled_search(k, v) for k, v in queries.items()]
    completed = await asyncio.gather(*tasks)
    return {key: res for key, res in completed if res}