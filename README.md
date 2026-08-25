# CODSOFT — Task 5: Web Data Extraction & Analysis

**Yuvraj Naktode** · B.Tech CSE · [GitHub](https://github.com/Yuvi-cyber82) · [LinkedIn](https://linkedin.com/in/yuvraj-naktode-47100b278)

A scraper that collects package metadata from **pypi.org** with requests +
BeautifulSoup, cleans it into a structured dataset, analyses it, and exports the
results to CSV and Excel — with the whole pipeline automated on a schedule.

---

## What the task asked for, and where it is

| Requirement | Delivered in |
|---|---|
| Collect data from public websites using BeautifulSoup or Scrapy | `src/scraper.py` — requests + BeautifulSoup, 71 live pages |
| Extract structured information (product details, prices, ratings, news) | package name, version, licence, author, maintainers, release date, classifiers, links |
| Clean and organise into a structured dataset | `src/clean.py` → `data/packages_clean.csv` (30 columns) |
| Exploratory analysis to identify trends and patterns | `src/analyze.py` → 9 charts + `reports/findings.md` |
| **Bonus: automate the scraping and export to CSV/Excel** | `.github/workflows/scrape.yml` (weekly) + `src/export.py` |

---

## Quick start

```bash
pip install -r requirements.txt
python run_all.py            # uses the cached HTML — fast, and costs PyPI nothing
python run_all.py --refresh  # fetch live pages instead
```

Individual stages:

```bash
python src/scraper.py --limit 10   # quick test on 10 packages
python src/clean.py
python src/analyze.py
python src/export.py
```

---

## Scraping responsibly

This is the part of the task most worth getting right, so it is not an
afterthought:

- **robots.txt is parsed and enforced per URL** with `urllib.robotparser`. If
  the file cannot be read, the scraper exits rather than guessing.
- **PyPI disallows `/search`, `/simple/`, `/packages/` and the `/pypi/*/json`
  API.** It permits `/project/` pages, which is what this scrapes. Because
  `/search` is off limits, the package list is a **seeded list in the source**
  rather than crawled search results — a real constraint that shaped the design.
- **1.5 seconds between requests**, single-threaded. No concurrency.
- **A User-Agent that identifies the project** and its purpose, rather than
  pretending to be a browser.
- **Every page is cached to disk**, so re-running the analysis costs the site
  nothing. `--refresh` bypasses the cache when fresh data is actually needed.
- **Retries with exponential backoff** on connection errors, 5xx and 429
  (honouring `Retry-After`).

### One trap worth knowing about

PyPI sits behind a bot-protection layer that sometimes returns an **interstitial
challenge page with an HTTP 200 status**. A scraper that trusts the status code
caches that page and silently poisons the dataset — which is exactly what
happened on the first run here, producing four packages with every field empty.

The fix is in `_looks_like_challenge()`: short responses are checked for
challenge markers, treated as a soft failure, retried with a longer backoff, and
never cached. Cached pages are re-validated on read too, so a poisoned cache from
an earlier run repairs itself.

One package (`coverage`) still could not be fetched after retries. It is absent
from the dataset rather than filled with guesses.

---

## Project structure

```
codsoft-task5/
├── .github/workflows/scrape.yml   weekly automated scrape
├── data/
│   ├── cache/                     raw HTML, one file per page (gitignored)
│   ├── raw_packages.json          scraper output, before cleaning
│   ├── packages_clean.csv         the tidy dataset — 71 rows × 30 columns
│   └── exports/
│       ├── packages.csv           readable copy for sharing
│       ├── summary_*.csv          one file per breakdown
│       └── pypi_packages.xlsx     5-sheet formatted workbook
├── src/
│   ├── scraper.py                 polite scraper + HTML parser
│   ├── clean.py                   parsing, normalisation, type coercion
│   ├── analyze.py                 EDA, charts, findings report
│   └── export.py                  CSV + Excel export
├── charts/                        9 PNG charts at 150 dpi
├── reports/findings.md            the write-up
├── requirements.txt
└── run_all.py
```

---

## Two data-cleaning problems worth reading the code for

**1. Python versions must not be floats.** `float("3.10")` is `3.1`, so Python
3.1 and Python 3.10 become the same number — and since CSV has no types,
writing the string `"3.10"` and reading it back gives the same float again. The
dataset therefore stores an integer key (`310`), and `clean.key_to_label()`
rebuilds `"3.10"` from it wherever a version needs displaying.

**2. The same licence arrives in many shapes.** `Apache-2.0`,
`Apache 2.0 License`, `Apache License 2.0`, and
`Apache Software License (Apache-2.0)` are one licence written four ways, and
PyPI appends UI text like `View SPDX License List` into the same block.
`normalise_license()` strips the noise and maps the rest onto SPDX-style labels.

---

## What the analysis found

1. **MIT has won the licensing argument** — 46% of packages, with the top three
   permissive licences covering 85%. Copyleft barely appears.
2. **Python 3.10 is the new floor** — 39 of 70 packages with a declared minimum
   require 3.10 or newer.
3. **Support for the newest Python arrives late.** Declared support peaks a
   release or two behind the current version and falls off sharply at the
   leading edge — the practical reason upgrading Python early is painful.
4. **Most of these packages are actively maintained** — a median of 32 days
   since the last release, though a long tail sits idle for years.
5. **Team size does not predict release cadence** — the correlation between
   maintainer count and release recency is only −0.18.

Full write-up with caveats: `reports/findings.md`.

---

## The Excel workbook

`data/exports/pypi_packages.xlsx` has five sheets:

| Sheet | Contents |
|---|---|
| Packages | the full dataset, frozen header row, auto-filter |
| Summary | counts driven by live `COUNTIF` / `MEDIAN` formulas over the Packages sheet |
| Licences | licence breakdown with a share column |
| Python | minimum-version breakdown |
| Notes | provenance, method and every limitation, stated in the file itself |

The Summary sheet uses **real formulas, not pasted numbers**, so the totals
follow if anyone edits or extends the data. Excel and LibreOffice recalculate
them on open.

---

## Automation (bonus)

`.github/workflows/scrape.yml` runs the full pipeline every Monday at 09:00 IST,
commits the refreshed dataset, charts and exports back to the repo, and uploads
the dataset as a downloadable artifact. It is also runnable on demand from the
Actions tab. The scheduled run uses a 2-second delay — politer than the local
default, since nobody is waiting on it.

Locally, the same effect is a cron entry:

```cron
30 3 * * 1  cd /path/to/codsoft-task5 && python run_all.py --refresh
```

---

## Adapting this to a different site

`parse_project_page()` is a pure function from HTML to a record, which makes it
the only piece that needs rewriting for a new target. The fetching layer
(robots, caching, rate limiting, retries, challenge detection) is site-agnostic.

If you point this at a different site, re-read that site's robots.txt and terms
first — permission is specific to a site, not a general property of scrapers.

---

## Submission checklist

- [ ] Push to GitHub (add as `Task-5` inside your existing `CODSOFT` repo)
- [ ] Record a demo showing the scraper running and the Excel output
- [ ] Post on LinkedIn, tag **@CodSoft**, use **#codsoft**
- [ ] Submit the repo link in the CodSoft form
