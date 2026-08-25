"""
CODSOFT — Task 5 : Web Data Extraction & Analysis
Step 4 (bonus) : Export the results to CSV and Excel.

Produces:
  data/packages_clean.csv        the full tidy dataset (written by clean.py)
  data/exports/packages.csv      a readable, reordered copy for sharing
  data/exports/summary_*.csv     one file per breakdown
  data/exports/pypi_packages.xlsx  a formatted workbook:
      Packages   — the full dataset, frozen header, auto-filter
      Summary    — counts driven by live COUNTIF/COUNTA formulas
      Licences   — licence breakdown with a share column
      Python     — minimum-version breakdown
      Notes      — provenance, method and limitations

The Summary sheet uses real formulas rather than pasted numbers, so if someone
edits or extends the Packages sheet the totals follow.

Run:  python src/export.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clean import key_to_label                            # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "packages_clean.csv"
EXPORT_DIR = ROOT / "data" / "exports"
XLSX_FILE = EXPORT_DIR / "pypi_packages.xlsx"

FONT = "Arial"
INK = "131A2E"
HEADER_FILL = PatternFill("solid", fgColor="131A2E")
ACCENT_FILL = PatternFill("solid", fgColor="F5F7FB")
THIN = Side(style="thin", color="D8DEE9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

SHARE_COLUMNS = [
    "package", "version", "summary", "license", "min_python", "python_versions",
    "python_version_count", "dev_status", "maintainer_count", "author",
    "released", "days_since_release", "freshness", "primary_topic",
    "intended_audience", "os_support", "has_docs_link", "has_source_link",
    "description_chars", "requires_python_raw", "scraped_at",
]


def load() -> pd.DataFrame:
    df = pd.read_csv(DATA_FILE, parse_dates=["released", "scraped_at"])
    # Rebuild version labels from integer keys — CSV would give back floats.
    df["min_python"] = df["min_python_key"].map(key_to_label)
    df["newest_python"] = df["newest_python_key"].map(key_to_label)
    return df


def style_header(ws, ncols: int) -> None:
    for col in range(1, ncols + 1):
        cell = ws.cell(row=1, column=col)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF", size=11)
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(vertical="center", horizontal="left")
        cell.border = BORDER
    ws.row_dimensions[1].height = 22
    ws.freeze_panes = "A2"


def autosize(ws, max_width: int = 46) -> None:
    for col in ws.columns:
        letter = get_column_letter(col[0].column)
        longest = max((len(str(c.value)) for c in col if c.value is not None),
                      default=8)
        ws.column_dimensions[letter].width = min(max(longest + 2, 10), max_width)


def write_table(ws, df: pd.DataFrame, number_formats: dict | None = None) -> None:
    ws.append(list(df.columns))
    for row in df.itertuples(index=False):
        ws.append([None if pd.isna(v) else v for v in row])

    style_header(ws, len(df.columns))
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=len(df.columns)):
        for cell in row:
            cell.font = Font(name=FONT, size=10.5)
            cell.border = BORDER
            cell.alignment = Alignment(vertical="center")

    if number_formats:
        for name, fmt in number_formats.items():
            if name in df.columns:
                idx = list(df.columns).index(name) + 1
                for row in range(2, ws.max_row + 1):
                    ws.cell(row=row, column=idx).number_format = fmt
    autosize(ws)


def build_workbook(df: pd.DataFrame) -> Workbook:
    wb = Workbook()

    # ---- Packages ---------------------------------------------------------
    packages = df[[c for c in SHARE_COLUMNS if c in df.columns]].copy()
    packages["released"] = packages["released"].dt.tz_localize(None)
    packages["scraped_at"] = packages["scraped_at"].dt.tz_localize(None)

    ws = wb.active
    ws.title = "Packages"
    write_table(ws, packages, {
        "released": "yyyy-mm-dd",
        "scraped_at": "yyyy-mm-dd hh:mm",
        "days_since_release": "#,##0",
        "description_chars": "#,##0",
    })
    ws.auto_filter.ref = f"A1:{get_column_letter(len(packages.columns))}{ws.max_row}"

    last = ws.max_row
    col = {name: get_column_letter(i + 1) for i, name in enumerate(packages.columns)}

    # ---- Summary (live formulas against the Packages sheet) ---------------
    s = wb.create_sheet("Summary")
    s["A1"] = "PyPI scrape — summary"
    s["A1"].font = Font(name=FONT, bold=True, size=15, color=INK)
    s["A2"] = ("Every figure below is a formula over the Packages sheet, "
               "so it updates if that sheet changes.")
    s["A2"].font = Font(name=FONT, size=10, italic=True, color="6B7590")

    rows = [
        ("Packages scraped", f'=COUNTA(Packages!{col["package"]}2:'
                             f'{col["package"]}{last})'),
        ("MIT licensed", f'=COUNTIF(Packages!{col["license"]}2:'
                         f'{col["license"]}{last},"MIT")'),
        ("BSD-3-Clause licensed", f'=COUNTIF(Packages!{col["license"]}2:'
                                  f'{col["license"]}{last},"BSD-3-Clause")'),
        ("Apache-2.0 licensed", f'=COUNTIF(Packages!{col["license"]}2:'
                                f'{col["license"]}{last},"Apache-2.0")'),
        ("Released in the last 30 days",
         f'=COUNTIF(Packages!{col["days_since_release"]}2:'
         f'{col["days_since_release"]}{last},"<=30")'),
        ("Not released in over a year",
         f'=COUNTIF(Packages!{col["days_since_release"]}2:'
         f'{col["days_since_release"]}{last},">365")'),
        ("Median days since release",
         f'=MEDIAN(Packages!{col["days_since_release"]}2:'
         f'{col["days_since_release"]}{last})'),
        ("Average maintainers",
         f'=ROUND(AVERAGE(Packages!{col["maintainer_count"]}2:'
         f'{col["maintainer_count"]}{last}),2)'),
        ("Production/Stable",
         f'=COUNTIF(Packages!{col["dev_status"]}2:'
         f'{col["dev_status"]}{last},"Production/Stable")'),
        ("Documentation link present",
         f'=COUNTIF(Packages!{col["has_docs_link"]}2:'
         f'{col["has_docs_link"]}{last},TRUE)'),
    ]

    s["A4"], s["B4"] = "Metric", "Value"
    for cell in ("A4", "B4"):
        s[cell].font = Font(name=FONT, bold=True, color="FFFFFF", size=11)
        s[cell].fill = HEADER_FILL
        s[cell].border = BORDER

    for i, (label, formula) in enumerate(rows, start=5):
        s[f"A{i}"] = label
        s[f"B{i}"] = formula
        s[f"A{i}"].font = Font(name=FONT, size=10.5)
        s[f"B{i}"].font = Font(name=FONT, size=10.5, bold=True)
        s[f"B{i}"].number_format = "#,##0.00"
        for c in (f"A{i}", f"B{i}"):
            s[c].border = BORDER
            if i % 2:
                s[c].fill = ACCENT_FILL
    s.column_dimensions["A"].width = 34
    s.column_dimensions["B"].width = 16

    # ---- Licences ---------------------------------------------------------
    lic = (df["license"].value_counts(dropna=False).rename_axis("licence")
             .reset_index(name="packages"))
    lic["licence"] = lic["licence"].fillna("(not declared)")
    lic["share"] = lic["packages"] / len(df)
    ws_lic = wb.create_sheet("Licences")
    write_table(ws_lic, lic, {"share": "0.0%"})

    # ---- Python versions --------------------------------------------------
    pyv = (df.dropna(subset=["min_python_key"])
             .groupby(["min_python_key", "min_python"])
             .size().reset_index(name="packages")
             .sort_values("min_python_key"))
    pyv = pyv.rename(columns={"min_python": "minimum_python"})
    pyv["share"] = pyv["packages"] / len(df)
    ws_py = wb.create_sheet("Python")
    write_table(ws_py, pyv[["minimum_python", "packages", "share"]],
                {"share": "0.0%"})

    # ---- Notes ------------------------------------------------------------
    n = wb.create_sheet("Notes")
    notes = [
        ("Source", "https://pypi.org/project/<package>/ — public project pages"),
        ("Collected with", "Python requests + BeautifulSoup (see src/scraper.py)"),
        ("Scraped on", str(df["scraped_at"].max())),
        ("Rows", str(len(df))),
        ("", ""),
        ("Method", "robots.txt is parsed and enforced per URL. PyPI disallows "
                   "/search, /simple/, /packages/ and the JSON API, so the "
                   "package list is seeded by hand rather than crawled."),
        ("Rate limit", "1.5 seconds between requests, single threaded, "
                       "every page cached to disk."),
        ("", ""),
        ("Limitation 1", "The sample is a hand-picked seed list of widely-used "
                         "packages. It describes the popular end of PyPI, not "
                         "PyPI as a whole."),
        ("Limitation 2", "Classifiers such as development status and Python "
                         "support are self-declared by maintainers and can be "
                         "stale."),
        ("Limitation 3", "GitHub statistics render client-side and are absent "
                         "from the static HTML, so they are recorded as missing "
                         "rather than zero."),
        ("Limitation 4", "A small number of pages returned a bot-challenge "
                         "interstitial and are absent rather than guessed."),
    ]
    n["A1"] = "Provenance and limitations"
    n["A1"].font = Font(name=FONT, bold=True, size=15, color=INK)
    for i, (label, value) in enumerate(notes, start=3):
        n[f"A{i}"] = label
        n[f"B{i}"] = value
        n[f"A{i}"].font = Font(name=FONT, bold=True, size=10.5)
        n[f"B{i}"].font = Font(name=FONT, size=10.5)
        n[f"B{i}"].alignment = Alignment(wrap_text=True, vertical="top")
    n.column_dimensions["A"].width = 16
    n.column_dimensions["B"].width = 88

    return wb


def main() -> None:
    if not DATA_FILE.exists():
        raise SystemExit("data/packages_clean.csv not found — run src/clean.py first")

    df = load()
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)

    # ---- CSV exports ------------------------------------------------------
    share = df[[c for c in SHARE_COLUMNS if c in df.columns]]
    share.to_csv(EXPORT_DIR / "packages.csv", index=False)
    print(f"  saved  data/exports/packages.csv ({len(share)} rows)")

    (df["license"].value_counts(dropna=False)
       .rename_axis("licence").reset_index(name="packages")
       .to_csv(EXPORT_DIR / "summary_licences.csv", index=False))
    print("  saved  data/exports/summary_licences.csv")

    (df.dropna(subset=["min_python_key"])
       .groupby(["min_python_key", "min_python"]).size()
       .reset_index(name="packages").sort_values("min_python_key")
       .rename(columns={"min_python": "minimum_python"})
       [["minimum_python", "packages"]]
       .to_csv(EXPORT_DIR / "summary_python_versions.csv", index=False))
    print("  saved  data/exports/summary_python_versions.csv")

    (df["freshness"].value_counts().rename_axis("freshness")
       .reset_index(name="packages")
       .to_csv(EXPORT_DIR / "summary_freshness.csv", index=False))
    print("  saved  data/exports/summary_freshness.csv")

    # ---- Excel workbook ---------------------------------------------------
    wb = build_workbook(df)
    wb.save(XLSX_FILE)
    print(f"  saved  data/exports/pypi_packages.xlsx "
          f"({len(wb.sheetnames)} sheets: {', '.join(wb.sheetnames)})")
    print("\nDone.")


if __name__ == "__main__":
    main()
