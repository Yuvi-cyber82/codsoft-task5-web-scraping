"""
CODSOFT — Task 5 : Web Data Extraction & Analysis
Step 2 : Clean the scraped JSON into a structured dataset.

Scraped HTML is messy by nature. This stage does the unglamorous work:

  * "MIT View SPDX License List" -> "MIT"  (strip the UI text the page adds)
  * "Python >=3.10" -> 3.10               (parse a version out of free text)
  * the classifier tree -> flat columns    (dev status, audiences, topics,
                                            supported Python versions)
  * timestamps -> timezone-aware datetimes and a days-since-release number
  * missing values kept as missing, never invented

Every rule is deliberately visible rather than buried in a one-line regex, so
the assumptions can be checked.

Run:  python src/clean.py
Out:  data/packages_clean.csv
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_FILE = ROOT / "data" / "raw_packages.json"
OUT_FILE = ROOT / "data" / "packages_clean.csv"

# Licence strings on PyPI arrive in several shapes for the same licence.
LICENSE_PATTERNS = [
    (r"\bMIT-CMU\b", "MIT-CMU"),
    (r"\bMIT\b", "MIT"),
    (r"\bBSD[- ]?3[- ]?Clause\b", "BSD-3-Clause"),
    (r"\bBSD[- ]?2[- ]?Clause\b", "BSD-2-Clause"),
    (r"\bBSD\b", "BSD"),
    # "Apache-2.0", "Apache 2.0 License", "Apache License 2.0" and
    # "Apache Software License (...)" all name the same licence.
    (r"\bApache\b", "Apache-2.0"),
    (r"\bLGPL", "LGPL"),
    (r"\bGPL", "GPL"),
    (r"\bMPL|Mozilla", "MPL-2.0"),
    (r"\bISC\b", "ISC"),
    (r"\bPSF\b|Python Software Foundation", "PSF"),
    (r"\bUnlicense\b", "Unlicense"),
]

# Text PyPI renders inside the licence block that is not part of the licence.
LICENSE_NOISE = [
    "View SPDX License List",
    "OSI Approved ::",
    "License ::",
]


def normalise_license(raw: str | None) -> str | None:
    if not raw or not str(raw).strip():
        return None
    text = str(raw)
    for noise in LICENSE_NOISE:
        text = text.replace(noise, " ")
    text = re.sub(r"\s+", " ", text).strip()
    for pattern, label in LICENSE_PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            return label
    return text[:40] or None


def version_key(version: str | None) -> int | None:
    """'3.10' -> 310, so versions sort correctly.

    Storing Python versions as floats is a trap: float('3.10') is 3.1, which
    makes Python 3.1 and Python 3.10 the same number. Everything numeric here
    uses this integer key instead, and the human-readable version stays a string.
    """
    if not version:
        return None
    match = re.fullmatch(r"(\d+)\.(\d+)", str(version).strip())
    if not match:
        return None
    return int(match.group(1)) * 100 + int(match.group(2))


def key_to_label(key) -> str | None:
    """310 -> '3.10'. Use this rather than trusting the string column.

    CSV has no types: '3.10' written to disk is read back by pandas as the
    float 3.1, which silently recreates the very collision version_key exists
    to prevent. The integer key always survives the round trip, so rebuild the
    label from it whenever you need to display a version.
    """
    if key is None or pd.isna(key):
        return None
    key = int(key)
    return f"{key // 100}.{key % 100}"


def parse_min_python(raw: str | None) -> str | None:
    """'Python >=3.10' -> '3.10' ; '>=2.7, !=3.0.*' -> '2.7' ; else None.

    Returned as a string on purpose — see version_key above.
    """
    if not raw:
        return None
    match = re.search(r">=\s*(\d+)\.(\d+)", str(raw))
    if not match:
        match = re.search(r"(\d+)\.(\d+)", str(raw))
    if not match:
        return None
    return f"{int(match.group(1))}.{int(match.group(2))}"


def python_versions(classifiers: dict) -> list[str]:
    """Pull '3.10', '3.11' ... out of the Programming Language classifiers."""
    versions = []
    for value in classifiers.get("Programming Language", []):
        match = re.fullmatch(r"Python :: (\d+\.\d+)", value.strip())
        if match:
            versions.append(match.group(1))
    return sorted(set(versions), key=lambda v: tuple(map(int, v.split("."))))


def first_classifier(classifiers: dict, group: str) -> str | None:
    values = classifiers.get(group, [])
    return values[0] if values else None


def clean_dev_status(value: str | None) -> str | None:
    """'5 - Production/Stable' -> 'Production/Stable'."""
    if not value:
        return None
    return re.sub(r"^\d+\s*-\s*", "", value).strip()


def build_dataframe(records: list[dict]) -> pd.DataFrame:
    rows = []
    for record in records:
        classifiers = record.get("classifiers") or {}
        links = record.get("project_links") or {}
        versions = python_versions(classifiers)
        topics = classifiers.get("Topic", [])

        rows.append({
            "package": record.get("package"),
            "name": record.get("name"),
            "version": record.get("version"),
            "summary": record.get("summary"),
            "author": record.get("author"),
            "maintainer_count": record.get("maintainer_count"),
            "released": record.get("released"),
            "license": normalise_license(record.get("license_raw")),
            "license_raw": record.get("license_raw"),
            "requires_python_raw": record.get("requires_raw"),
            "min_python": parse_min_python(record.get("requires_raw")),
            "min_python_key": version_key(parse_min_python(record.get("requires_raw"))),
            "newest_python": (versions[-1] if versions else None),
            "newest_python_key": version_key(versions[-1] if versions else None),
            "dev_status": clean_dev_status(
                first_classifier(classifiers, "Development Status")),
            "intended_audience": first_classifier(classifiers, "Intended Audience"),
            "primary_topic": (topics[0].split(" :: ")[0] if topics else None),
            "topic_count": len(topics),
            "python_versions": ", ".join(versions),
            "python_version_count": len(versions),
            "supports_py3_only": "Python :: 3 :: Only" in classifiers.get(
                "Programming Language", []),
            "os_support": first_classifier(classifiers, "Operating System"),
            "has_source_link": any(k.lower() in ("source", "homepage", "repository")
                                   for k in links),
            "has_docs_link": any("doc" in k.lower() for k in links),
            "link_count": len(links),
            "description_chars": record.get("description_chars", 0),
            "scraped_at": record.get("scraped_at"),
        })

    df = pd.DataFrame(rows)

    # ---- types ------------------------------------------------------------
    df["released"] = pd.to_datetime(df["released"], format="mixed", utc=True,
                                    errors="coerce")
    df["scraped_at"] = pd.to_datetime(df["scraped_at"], format="mixed", utc=True,
                                      errors="coerce")
    snapshot = df["scraped_at"].max()
    df["days_since_release"] = (snapshot - df["released"]).dt.days
    df["release_year"] = df["released"].dt.year
    df["maintainer_count"] = pd.to_numeric(df["maintainer_count"],
                                           errors="coerce").astype("Int64")

    # ---- derived groupings ------------------------------------------------
    df["freshness"] = pd.cut(
        df["days_since_release"],
        bins=[-1, 30, 90, 365, 100000],
        labels=["Updated this month", "Within 3 months",
                "Within a year", "Over a year old"])

    for col in ("min_python_key", "newest_python_key"):
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    # ---- integrity checks -------------------------------------------------
    before = len(df)
    df = df.drop_duplicates(subset="package", keep="first")
    dropped = before - len(df)
    if dropped:
        print(f"  removed {dropped} duplicate package rows")

    return df.sort_values("package").reset_index(drop=True)


def report_quality(df: pd.DataFrame) -> None:
    print("\nData quality")
    print(f"  rows                     {len(df)}")
    print(f"  columns                  {len(df.columns)}")
    key_fields = ["version", "released", "license", "min_python",
                  "dev_status", "maintainer_count", "author"]
    for field in key_fields:
        missing = df[field].isna().sum()
        pct = missing / len(df) * 100
        flag = "  <-- worth noting" if pct > 20 else ""
        print(f"  {field:<24} {missing:>3} missing ({pct:4.1f}%){flag}")


def main() -> None:
    if not RAW_FILE.exists():
        raise SystemExit("data/raw_packages.json not found — run src/scraper.py first")

    records = json.loads(RAW_FILE.read_text(encoding="utf-8"))
    print(f"Loaded {len(records)} raw records")

    df = build_dataframe(records)
    report_quality(df)

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_FILE, index=False)
    print(f"\nSaved -> data/packages_clean.csv ({len(df)} rows, {len(df.columns)} columns)")


if __name__ == "__main__":
    main()
