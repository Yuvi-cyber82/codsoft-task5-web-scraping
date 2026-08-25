"""
CODSOFT — Task 5 : Web Data Extraction & Analysis
Step 1 : Scrape package pages from PyPI with BeautifulSoup.

Target: https://pypi.org/project/<name>/ — public project pages.

Why PyPI, and why these pages specifically
------------------------------------------
PyPI's robots.txt disallows /search, /simple/, /packages/ and the /pypi/*/json
API, but permits /project/ pages. This scraper reads robots.txt at startup and
checks every URL against it before fetching, so it stays inside what the site
actually allows. Because /search is off limits, the package list comes from a
seed list rather than by crawling search results.

Being a good citizen (all of this is deliberate, not decoration):
  * robots.txt parsed and enforced per URL
  * one request per second, single-threaded
  * a real User-Agent that identifies the project and its purpose
  * retries with exponential backoff on 5xx and connection errors
  * every page cached to disk, so re-running costs the site nothing

Run:  python src/scraper.py            # scrape the seed list
      python src/scraper.py --limit 10 # quick test run
      python src/scraper.py --refresh  # ignore the cache
Out:  data/raw_packages.json, data/cache/*.html
"""

from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
OUT_FILE = DATA_DIR / "raw_packages.json"

BASE = "https://pypi.org"
USER_AGENT = ("CodSoftInternshipScraper/1.0 (educational project; "
              "contact: github.com/Yuvi-cyber82) python-requests")
DELAY_SECONDS = 1.5
TIMEOUT = 20
MAX_RETRIES = 3

# /search is disallowed by robots.txt, so the package list is seeded rather
# than crawled. A spread across domains keeps the analysis interesting.
SEED_PACKAGES = [
    # web
    "requests", "urllib3", "flask", "django", "fastapi", "starlette",
    "httpx", "aiohttp", "werkzeug", "jinja2", "gunicorn", "uvicorn",
    # data / science
    "numpy", "pandas", "scipy", "matplotlib", "seaborn", "plotly",
    "scikit-learn", "statsmodels", "sympy", "polars", "pyarrow", "dask",
    # machine learning
    "torch", "tensorflow", "keras", "transformers", "xgboost", "lightgbm",
    "opencv-python", "pillow", "nltk", "spacy",
    # scraping and parsing
    "beautifulsoup4", "lxml", "scrapy", "selenium", "html5lib", "parsel",
    # databases and infrastructure
    "sqlalchemy", "psycopg2-binary", "pymongo", "redis", "boto3", "celery",
    "alembic", "elasticsearch",
    # tooling and testing
    "pytest", "black", "flake8", "mypy", "ruff", "tox", "coverage", "pre-commit",
    # utilities
    "click", "rich", "typer", "pydantic", "python-dateutil", "pytz",
    "pyyaml", "attrs", "packaging", "setuptools", "wheel", "virtualenv",
    "tqdm", "loguru", "openpyxl", "cryptography",
]


CHALLENGE_MARKERS = (
    "client challenge",
    "just a moment",
    "attention required",
    "checking your browser",
    "enable javascript and cookies to continue",
)


def _looks_like_challenge(html: str) -> bool:
    """A 200 status does not mean you got the page you asked for.

    Bot-protection layers commonly return an interstitial with a 200. These
    pages are short and carry a recognisable title, so check both rather than
    trusting the status code alone.
    """
    if len(html) < 8000:
        head = html[:4000].lower()
        if any(marker in head for marker in CHALLENGE_MARKERS):
            return True
    return False


# ---------------------------------------------------------------------------
# Fetching
# ---------------------------------------------------------------------------
class PolitePyPIScraper:
    def __init__(self, delay: float = DELAY_SECONDS, use_cache: bool = True):
        self.delay = delay
        self.use_cache = use_cache
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-US,en;q=0.9",
        })
        self.last_request = 0.0
        self.stats = {"fetched": 0, "cached": 0, "failed": 0, "blocked": 0}
        self.robots = self._load_robots()

    def _load_robots(self) -> RobotFileParser:
        rp = RobotFileParser()
        rp.set_url(urljoin(BASE, "/robots.txt"))
        try:
            rp.read()
            print(f"robots.txt loaded from {BASE}/robots.txt")
        except Exception as exc:                       # noqa: BLE001
            print(f"could not read robots.txt ({exc}) — refusing to scrape")
            raise SystemExit(1)
        return rp

    def allowed(self, url: str) -> bool:
        return self.robots.can_fetch(USER_AGENT, url)

    def _cache_path(self, url: str) -> Path:
        slug = re.sub(r"[^a-z0-9._-]+", "_", url.replace(BASE, "").strip("/").lower())
        return CACHE_DIR / f"{slug or 'index'}.html"

    def _wait(self) -> None:
        elapsed = time.time() - self.last_request
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self.last_request = time.time()

    def get(self, url: str) -> str | None:
        """Fetch a URL, honouring robots.txt, the cache and the rate limit."""
        if not self.allowed(url):
            print(f"  blocked by robots.txt: {url}")
            self.stats["blocked"] += 1
            return None

        cache_file = self._cache_path(url)
        if self.use_cache and cache_file.exists():
            cached = cache_file.read_text(encoding="utf-8")
            if _looks_like_challenge(cached):
                # A challenge page cached by an earlier run: drop it and refetch.
                cache_file.unlink()
            else:
                self.stats["cached"] += 1
                return cached

        for attempt in range(1, MAX_RETRIES + 1):
            self._wait()
            try:
                response = self.session.get(url, timeout=TIMEOUT)
            except requests.RequestException as exc:
                wait = 2 ** attempt
                print(f"  {type(exc).__name__} on {url} — retry {attempt} in {wait}s")
                time.sleep(wait)
                continue

            if response.status_code == 200:
                if _looks_like_challenge(response.text):
                    # PyPI sits behind a bot-protection layer that sometimes
                    # answers with an interstitial challenge page *and* a 200
                    # status. Caching that would silently poison the dataset,
                    # so treat it as a soft failure and back off harder.
                    wait = 5 * attempt
                    print(f"  bot challenge served for {url} — "
                          f"retry {attempt} in {wait}s")
                    time.sleep(wait)
                    continue
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_text(response.text, encoding="utf-8")
                self.stats["fetched"] += 1
                return response.text

            if response.status_code == 404:
                print(f"  404 not found: {url}")
                self.stats["failed"] += 1
                return None

            if response.status_code == 429:
                wait = int(response.headers.get("Retry-After", 2 ** attempt))
                print(f"  429 rate limited — sleeping {wait}s")
                time.sleep(wait)
                continue

            if 500 <= response.status_code < 600:
                wait = 2 ** attempt
                print(f"  {response.status_code} server error — retry {attempt} in {wait}s")
                time.sleep(wait)
                continue

            print(f"  unexpected {response.status_code}: {url}")
            self.stats["failed"] += 1
            return None

        self.stats["failed"] += 1
        return None


# ---------------------------------------------------------------------------
# Parsing — a pure function of the HTML, so it can be unit tested offline
# ---------------------------------------------------------------------------
def _sidebar_section(soup: BeautifulSoup, title_contains: str):
    for heading in soup.select("h2.sidebar-section__title"):
        if title_contains.lower() in heading.get_text(" ", strip=True).lower():
            return heading.find_parent(class_="sidebar-section") or heading.parent
    return None


def _section_text(soup: BeautifulSoup, title_contains: str) -> str | None:
    section = _sidebar_section(soup, title_contains)
    if section is None:
        return None
    heading = section.find("h2")
    text = section.get_text(" ", strip=True)
    if heading:
        text = text.replace(heading.get_text(" ", strip=True), "", 1)
    # PyPI appends provenance notes to some sidebar blocks; strip them out.
    for noise in ("PyPI data Data sourced directly from PyPI's database.",
                  "Data provided by the project maintainers, verified at the "
                  "time the release was uploaded to PyPI."):
        text = text.replace(noise, " ")
    text = re.sub(r"Data verified by PyPI on \w+ \d+, \d{4}", " ", text)
    return re.sub(r"\s+", " ", text).strip() or None


def parse_project_page(html: str, package: str) -> dict:
    """Turn one PyPI project page into a flat record."""
    soup = BeautifulSoup(html, "lxml")
    record: dict = {"package": package, "scraped_at": datetime.now(timezone.utc).isoformat()}

    # header: "requests 2.34.2"
    header = soup.select_one("h1.project-header__name")
    if header:
        parts = header.get_text(" ", strip=True).split()
        record["name"] = parts[0] if parts else package
        record["version"] = parts[1] if len(parts) > 1 else None
    else:
        record["name"] = package
        record["version"] = None

    summary = soup.select_one(".project-header__summary")
    record["summary"] = summary.get_text(" ", strip=True) if summary else None

    # release date — the <time> tag carries a machine-readable datetime
    key_dates = _sidebar_section(soup, "Key dates")
    released = None
    if key_dates:
        tag = key_dates.find("time")
        if tag and tag.get("datetime"):
            released = tag["datetime"]
    record["released"] = released

    # maintainers: the heading itself reads "3 maintainers"
    maintainers_section = _sidebar_section(soup, "maintainer")
    count = None
    if maintainers_section:
        heading = maintainers_section.find("h2")
        if heading:
            match = re.search(r"(\d+)", heading.get_text())
            count = int(match.group(1)) if match else None
    record["maintainer_count"] = count

    record["license_raw"] = _section_text(soup, "License")
    record["requires_raw"] = _section_text(soup, "Requires")

    credits = _section_text(soup, "Credits") or ""
    author = re.search(r"Author:\s*(.*?)(?:\s*Maintainer:|$)", credits)
    record["author"] = author.group(1).strip() if author else None

    # project links (Homepage, Source, Documentation ...)
    links = {}
    links_section = _sidebar_section(soup, "Project links")
    if links_section:
        for anchor in links_section.find_all("a", href=True):
            label = anchor.get_text(" ", strip=True)
            if label and anchor["href"].startswith("http"):
                links[label] = anchor["href"]
    record["project_links"] = links

    # classifiers: each top-level <li> has a label text node then a nested <ul>
    classifiers: dict[str, list[str]] = {}
    classifier_list = soup.select_one("ul.sidebar-section__classifiers")
    if classifier_list:
        for item in classifier_list.find_all("li", recursive=False):
            label = "".join(
                str(c) for c in item.contents if isinstance(c, str)
            ).strip()
            values = [a.get_text(" ", strip=True) for a in item.find_all("a")]
            if label and values:
                classifiers[label] = values
    record["classifiers"] = classifiers

    # description length is a rough proxy for documentation effort
    description = soup.select_one("#description")
    record["description_chars"] = len(description.get_text(" ", strip=True)) if description else 0

    # NOTE: the GitHub Statistics panel (stars, forks, issues) renders
    # client-side, so it is empty in the static HTML that requests returns.
    # Scraping it would need Selenium or the GitHub API — recognising that a
    # value is JS-rendered rather than scraping an empty string is part of
    # the job, so it is recorded as missing rather than as zero.
    record["github_stars"] = None

    return record


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------
def scrape(packages: list[str], use_cache: bool = True,
           delay: float = DELAY_SECONDS) -> list[dict]:
    scraper = PolitePyPIScraper(delay=delay, use_cache=use_cache)
    records = []

    print(f"\nScraping {len(packages)} project pages "
          f"({'cache enabled' if use_cache else 'cache bypassed'}, "
          f"{delay}s between requests)\n")

    for i, package in enumerate(packages, 1):
        url = f"{BASE}/project/{package}/"
        print(f"[{i:>3}/{len(packages)}] {package}")
        html = scraper.get(url)
        if html is None:
            continue
        try:
            records.append(parse_project_page(html, package))
        except Exception as exc:                       # noqa: BLE001
            print(f"  parse failed for {package}: {type(exc).__name__}: {exc}")
            scraper.stats["failed"] += 1

    print(f"\nfetched {scraper.stats['fetched']} · "
          f"from cache {scraper.stats['cached']} · "
          f"failed {scraper.stats['failed']} · "
          f"blocked by robots {scraper.stats['blocked']}")
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Scrape PyPI project pages.")
    parser.add_argument("--limit", type=int, help="only scrape the first N packages")
    parser.add_argument("--refresh", action="store_true", help="ignore the disk cache")
    parser.add_argument("--delay", type=float, default=DELAY_SECONDS,
                        help="seconds between requests (default 1.0)")
    args = parser.parse_args()

    packages = SEED_PACKAGES[:args.limit] if args.limit else SEED_PACKAGES
    records = scrape(packages, use_cache=not args.refresh, delay=args.delay)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"\nSaved {len(records)} records -> data/raw_packages.json")


if __name__ == "__main__":
    main()
