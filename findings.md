# Findings — the PyPI package landscape

**Source:** 71 project pages scraped from pypi.org with requests +
BeautifulSoup on 24 August 2026.
**Scope:** a seeded list of widely-used packages across web, data, ML, scraping,
infrastructure and tooling. PyPI's robots.txt disallows `/search`, so the list is
seeded rather than crawled — see the README for why that matters.

---

## 1. MIT has won the licensing argument

| Licence | Packages | Share |
|---|---|---|
| MIT | 33 | 46% |
| BSD-3-Clause | 15 | 21% |
| Apache-2.0 | 12 | 17% |
| BSD | 6 | 8% |
| PSF | 1 | 1% |
| BSD-2-Clause | 1 | 1% |
| MIT-CMU | 1 | 1% |
| LGPL | 1 | 1% |

MIT accounts for 46% of the packages
scraped, and the top three licences together cover
85%. Permissive licensing is effectively the
default in this part of the ecosystem; copyleft licences barely appear.

**See:** `01_license_distribution.png`

## 2. Python 3.10 is the new floor

39 of 70 packages with a declared minimum now require **Python 3.10 or
newer**, and only 2 still claim Python 2 support.
For anyone starting a project today, targeting anything below 3.10 means fighting
the ecosystem rather than using it.

**See:** `02_minimum_python_version.png`

## 3. Support for the newest Python arrives slowly

| Version | Packages declaring support |
|---|---|
| Python 2.4 | 1 |
| Python 2.5 | 1 |
| Python 2.6 | 1 |
| Python 2.7 | 3 |
| Python 3.1 | 1 |
| Python 3.2 | 1 |
| Python 3.3 | 2 |
| Python 3.4 | 2 |
| Python 3.5 | 4 |
| Python 3.6 | 6 |
| Python 3.7 | 8 |
| Python 3.8 | 14 |
| Python 3.9 | 26 |
| Python 3.10 | 54 |
| Python 3.11 | 58 |
| Python 3.12 | 61 |
| Python 3.13 | 57 |
| Python 3.14 | 48 |
| Python 3.15 | 12 |

Declared support peaks a release or two behind the newest Python and falls away
sharply at the leading edge. This is the practical reason upgrading to a
brand-new Python version is painful: the runtime ships long before the
dependency tree catches up.

**Caveat worth stating:** these are *declared* classifiers, not tested support. A
package that never updates its classifiers looks unsupported when it may work
fine, and the reverse is also possible.

**See:** `03_python_version_support.png`

## 4. Most of these packages are actively maintained

The median package last released **32 days ago**. 47 of
71 shipped within the last three months, while 9 have gone more than
a year without a release.

The oldest releases in the sample:

| Package | Version | Days since release |
|---|---|---|
| html5lib | 1.1 | 2253 |
| seaborn | 0.13.2 | 942 |
| python-dateutil | 2.9.0.post0 | 906 |

A long gap is not automatically a problem — a small, finished utility may simply
be done — but it is where a dependency audit should start looking.

**See:** `04_release_freshness.png`, `05_days_since_release.png`

## 5. Team size does not predict release cadence

The correlation between maintainer count and days since last release is
**-0.17** — weak. Bigger teams do not obviously ship more often in this
sample, which argues against using maintainer count on its own as a health
signal when choosing dependencies.

**See:** `06_maintainers_vs_freshness.png`

---

## Limits of this dataset

Worth stating plainly, because a scraped dataset always has edges:

1. **The sample is seeded, not representative.** These 71 packages were
   chosen by hand as widely-used ones. Conclusions describe the popular end of
   PyPI, not the several hundred thousand projects published on it.
2. **Classifiers are self-declared.** Development status and Python support are
   whatever the maintainer typed, and they go stale.
3. **GitHub statistics were not collected.** That panel renders client-side, so
   it is absent from the static HTML `requests` returns. It is recorded as
   missing rather than as zero — scraping it would need Selenium or the GitHub
   API.
4. **Collection was not complete.** **1 of 72 seeded packages could not be scraped** (coverage). PyPI's bot-protection layer served a challenge page for them even after retries with exponential backoff. They are absent from the dataset rather than filled with guesses.
