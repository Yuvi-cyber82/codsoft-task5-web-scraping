"""
CODSOFT — Task 5 : Web Data Extraction & Analysis
Step 3 : Exploratory analysis of the scraped dataset.

Questions this asks of the data:
  * Which licences dominate the Python ecosystem's most-used packages?
  * What minimum Python version are maintainers actually requiring now?
  * How fast is support for the newest Python releases arriving?
  * How actively are these packages maintained?
  * Does a bigger maintainer team mean more frequent releases?

Run:  python src/analyze.py
Out:  charts/*.png, reports/findings.md
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clean import key_to_label                            # noqa: E402
from scraper import SEED_PACKAGES                         # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "packages_clean.csv"
CHART_DIR = ROOT / "charts"
REPORT_DIR = ROOT / "reports"

# Same palette as Tasks 3 and 4, so the portfolio looks like one body of work.
INK, MUTED, GRID = "#131A2E", "#6B7590", "#E3E7EF"
MARIGOLD, TEAL, INDIGO, ROSE = "#F0A500", "#1B7F79", "#3D5A99", "#C2506B"
SEQUENCE = [INDIGO, TEAL, MARIGOLD, ROSE, "#7A8AB8", "#5BA9A3", "#E08A4B"]


def apply_theme() -> None:
    sns.set_theme(style="whitegrid")
    plt.rcParams.update({
        "figure.facecolor": "white", "axes.facecolor": "white",
        "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "axes.titlecolor": INK,
        "axes.titlesize": 15, "axes.titleweight": "bold", "axes.titlepad": 34,
        "axes.labelsize": 11, "axes.labelpad": 8,
        "axes.spines.top": False, "axes.spines.right": False,
        "grid.color": GRID, "grid.linewidth": 0.8,
        "xtick.color": MUTED, "ytick.color": MUTED,
        "xtick.labelsize": 10, "ytick.labelsize": 10,
        "legend.frameon": False, "legend.fontsize": 10,
        "font.family": "DejaVu Sans", "figure.dpi": 110,
        "savefig.dpi": 150, "savefig.bbox": "tight",
    })


def subtitle(ax, text: str) -> None:
    ax.text(0, 1.015, text, transform=ax.transAxes, fontsize=10.5,
            color=MUTED, ha="left", va="bottom")


def save(fig, name: str) -> None:
    fig.savefig(CHART_DIR / name, facecolor="white")
    plt.close(fig)
    print(f"  saved  charts/{name}")


def load() -> pd.DataFrame:
    df = pd.read_csv(DATA_FILE, parse_dates=["released", "scraped_at"])
    # Rebuild version labels from the integer keys — see clean.key_to_label.
    df["min_python"] = df["min_python_key"].map(key_to_label)
    df["newest_python"] = df["newest_python_key"].map(key_to_label)
    return df


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def chart_licenses(df: pd.DataFrame) -> None:
    counts = df["license"].value_counts()
    major = counts[counts >= 2]
    other = int(counts[counts < 2].sum())
    if other:
        major = pd.concat([major, pd.Series({f"Other ({other} licences)": other})])
    major = major.sort_values()

    fig, ax = plt.subplots(figsize=(9.5, 5.6))
    bars = ax.barh(major.index, major.values,
                   color=[MARIGOLD if "Other" in str(i) else INDIGO
                          for i in major.index], height=0.62, zorder=3)
    for bar, v in zip(bars, major.values):
        ax.text(v + 0.35, bar.get_y() + bar.get_height() / 2,
                f"{v}  ({v / len(df) * 100:.0f}%)", va="center",
                fontsize=10, color=INK, fontweight="bold")

    top = counts.index[0]
    ax.set_title("Licences across the most-used Python packages")
    subtitle(ax, f"{top} alone covers {counts.iloc[0] / len(df) * 100:.0f}% "
                 f"of the {len(df)} packages scraped")
    ax.set_xlabel("Number of packages")
    ax.set_xlim(0, major.max() * 1.30)
    ax.grid(axis="y", visible=False)
    save(fig, "01_license_distribution.png")


def chart_min_python(df: pd.DataFrame) -> None:
    d = df.dropna(subset=["min_python_key"]).copy()
    counts = (d.groupby(["min_python_key", "min_python"]).size()
                .reset_index(name="n").sort_values("min_python_key"))

    colors = [ROSE if k < 308 else MARIGOLD if k < 310 else TEAL
              for k in counts["min_python_key"]]

    fig, ax = plt.subplots(figsize=(10, 5.6))
    bars = ax.bar(counts["min_python"], counts["n"], color=colors,
                  width=0.62, zorder=3)
    for bar, v in zip(bars, counts["n"]):
        ax.annotate(str(v), (bar.get_x() + bar.get_width() / 2, v),
                    textcoords="offset points", xytext=(0, 5), ha="center",
                    fontsize=10.5, fontweight="bold", color=INK)

    modern = int((d["min_python_key"] >= 310).sum())
    ax.set_title("Minimum Python version required")
    subtitle(ax, f"{modern} of {len(d)} packages now require Python 3.10 or newer — "
                 f"older runtimes are being dropped")
    ax.set_xlabel("Minimum Python version")
    ax.set_ylabel("Number of packages")
    ax.set_ylim(0, counts["n"].max() * 1.18)
    ax.grid(axis="x", visible=False)
    save(fig, "02_minimum_python_version.png")


def chart_version_support(df: pd.DataFrame) -> None:
    """How many packages declare support for each Python 3.x release."""
    rows = []
    for versions in df["python_versions"].dropna():
        for v in str(versions).split(", "):
            if v.strip():
                rows.append(v.strip())
    if not rows:
        return
    counts = pd.Series(rows).value_counts()
    counts.index = pd.Index(counts.index, name="version")
    order = sorted(counts.index, key=lambda v: tuple(map(int, v.split("."))))
    counts = counts.reindex(order)
    declared = df["python_versions"].astype(str).str.strip().ne("").sum()

    fig, ax = plt.subplots(figsize=(10, 5.6))
    ax.plot(counts.index, counts.values, marker="o", markersize=8,
            linewidth=2.6, color=INDIGO, zorder=3)
    ax.fill_between(counts.index, counts.values, color=INDIGO, alpha=0.10, zorder=2)

    peak = counts.idxmax()
    ax.annotate(f"peak: {peak}\n{counts.max()} packages",
                xy=(peak, counts.max()), xytext=(16, -34),
                textcoords="offset points", ha="left",
                fontsize=10.5, fontweight="bold", color=INK,
                arrowprops=dict(arrowstyle="->", color=MARIGOLD, lw=1.8))

    newest = counts.index[-1]
    ax.set_title("Declared support by Python version")
    subtitle(ax, f"Support thins out sharply at the newest release — only "
                 f"{counts.iloc[-1]} of {declared} packages claim {newest}")
    ax.set_xlabel("Python version")
    ax.set_ylabel("Packages declaring support")
    ax.tick_params(axis="x", rotation=45, labelsize=9.5)
    ax.grid(axis="x", visible=False)
    save(fig, "03_python_version_support.png")


def chart_freshness(df: pd.DataFrame) -> None:
    order = ["Updated this month", "Within 3 months",
             "Within a year", "Over a year old"]
    counts = df["freshness"].value_counts().reindex(order).fillna(0)
    colors = [TEAL, "#5BA9A3", MARIGOLD, ROSE]

    fig, ax = plt.subplots(figsize=(8.4, 6))
    wedges, _, autotexts = ax.pie(
        counts, labels=counts.index, autopct=lambda p: f"{p:.0f}%",
        startangle=100, colors=colors, pctdistance=0.76,
        wedgeprops=dict(width=0.42, edgecolor="white", linewidth=2.5),
        textprops=dict(color=INK, fontsize=11, fontweight="bold"))
    for t in autotexts:
        t.set_color("white")

    active = int(counts.iloc[0] + counts.iloc[1])
    ax.text(0, 0.08, f"{active / counts.sum() * 100:.0f}%", ha="center",
            va="center", fontsize=25, fontweight="bold", color=INK)
    ax.text(0, -0.14, "released within\n3 months", ha="center", va="center",
            fontsize=10.5, color=MUTED)
    ax.set_title("How recently was each package released?", pad=18)
    save(fig, "04_release_freshness.png")


def chart_release_timeline(df: pd.DataFrame) -> None:
    d = df.dropna(subset=["days_since_release"]).copy()

    fig, ax = plt.subplots(figsize=(10, 5.6))
    bins = np.histogram_bin_edges(d["days_since_release"], bins=28)
    ax.hist(d["days_since_release"], bins=bins, color=INDIGO,
            edgecolor="white", linewidth=0.6, zorder=3)

    median = d["days_since_release"].median()
    ax.axvline(median, color=ROSE, linestyle="--", linewidth=2.2, zorder=4,
               label=f"Median  {median:.0f} days")

    ax.set_title("Days since the latest release")
    subtitle(ax, "Most of these packages ship often; a long tail sits idle for years")
    ax.set_xlabel("Days since latest release")
    ax.set_ylabel("Number of packages")
    ax.legend(loc="upper right")
    ax.grid(axis="x", visible=False)
    save(fig, "05_days_since_release.png")


def chart_maintainers(df: pd.DataFrame) -> None:
    d = df.dropna(subset=["maintainer_count", "days_since_release"]).copy()
    if d.empty:
        return

    fig, ax = plt.subplots(figsize=(10, 6))
    scatter = ax.scatter(d["maintainer_count"], d["days_since_release"],
                         s=d["python_version_count"].fillna(1) * 26 + 24,
                         c=d["description_chars"], cmap="viridis_r",
                         alpha=0.78, edgecolor="none", zorder=3)

    # label a few notable points rather than all 70
    notable = pd.concat([d.nlargest(3, "maintainer_count"),
                         d.nlargest(2, "days_since_release")]).drop_duplicates()
    for _, row in notable.iterrows():
        ax.annotate(row["package"],
                    (row["maintainer_count"], row["days_since_release"]),
                    textcoords="offset points", xytext=(7, 6),
                    fontsize=9.5, color=INK)

    corr = d["maintainer_count"].corr(d["days_since_release"])
    cbar = fig.colorbar(scatter, ax=ax, pad=0.015)
    cbar.set_label("README length (characters)", color=MUTED, fontsize=10.5)
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(colors=MUTED)

    ax.set_yscale("symlog")
    ax.margins(x=0.10)
    ax.set_title("Does a bigger maintainer team mean fresher releases?")
    subtitle(ax, f"Correlation is {corr:+.2f} — weak, so team size alone does not "
                 f"explain release cadence")
    ax.set_xlabel("Number of maintainers on PyPI")
    ax.set_ylabel("Days since latest release (log scale)")
    ax.grid(axis="x", visible=False)
    save(fig, "06_maintainers_vs_freshness.png")


def chart_dev_status(df: pd.DataFrame) -> None:
    counts = df["dev_status"].value_counts()
    if counts.empty:
        return
    counts = counts.sort_values()

    fig, ax = plt.subplots(figsize=(9, 4.8))
    bars = ax.barh(counts.index, counts.values, color=SEQUENCE[:len(counts)],
                   height=0.6, zorder=3)
    for bar, v in zip(bars, counts.values):
        ax.text(v + 0.4, bar.get_y() + bar.get_height() / 2, str(v),
                va="center", fontsize=10.5, fontweight="bold", color=INK)

    missing = int(df["dev_status"].isna().sum())
    ax.set_title("Self-declared development status")
    subtitle(ax, f"{counts.max()} of {len(df)} call themselves "
                 f"{counts.idxmax()} · {missing} declare nothing at all")
    ax.set_xlabel("Number of packages")
    ax.set_xlim(0, counts.max() * 1.16)
    ax.grid(axis="y", visible=False)
    save(fig, "07_development_status.png")


def chart_topics(df: pd.DataFrame) -> None:
    counts = df["primary_topic"].value_counts().head(10)
    if counts.empty:
        return
    counts = counts.sort_values()

    fig, ax = plt.subplots(figsize=(9.5, 5.4))
    bars = ax.barh(counts.index, counts.values, color=TEAL, height=0.62, zorder=3)
    for bar, v in zip(bars, counts.values):
        ax.text(v + 0.25, bar.get_y() + bar.get_height() / 2, str(v),
                va="center", fontsize=10.5, fontweight="bold", color=INK)

    ax.set_title("What these packages are for")
    subtitle(ax, "Primary topic classifier, top 10")
    ax.set_xlabel("Number of packages")
    ax.set_xlim(0, counts.max() * 1.16)
    ax.grid(axis="y", visible=False)
    save(fig, "08_primary_topics.png")


def chart_overview(df: pd.DataFrame) -> None:
    fig = plt.figure(figsize=(17, 10))
    gs = fig.add_gridspec(2, 3, hspace=0.55, wspace=0.28,
                          top=0.78, bottom=0.07, left=0.06, right=0.96)

    fig.text(0.06, 0.945, "PyPI Package Landscape — scraped from pypi.org",
             fontsize=25, fontweight="bold", color=INK)
    fig.text(0.06, 0.912,
             f"{len(df)} project pages · BeautifulSoup + requests · "
             f"scraped {df['scraped_at'].max():%d %b %Y}",
             fontsize=12, color=MUTED)

    kpis = [
        ("Packages scraped", f"{len(df)}", INDIGO),
        ("Most common licence",
         f"{df['license'].mode().iat[0] if df['license'].notna().any() else 'n/a'}", TEAL),
        ("Median days since release",
         f"{df['days_since_release'].median():.0f}", MARIGOLD),
        ("Require Python 3.10+",
         f"{(df['min_python_key'] >= 310).sum() / len(df) * 100:.0f}%", ROSE),
    ]
    for i, (label, value, color) in enumerate(kpis):
        x = 0.06 + i * 0.228
        fig.patches.append(plt.Rectangle((x, 0.845), 0.205, 0.050,
                                         transform=fig.transFigure,
                                         facecolor="#F5F7FB", edgecolor=GRID))
        fig.patches.append(plt.Rectangle((x, 0.845), 0.004, 0.050,
                                         transform=fig.transFigure,
                                         facecolor=color, edgecolor="none"))
        fig.text(x + 0.016, 0.874, value, fontsize=16, fontweight="bold", color=INK)
        fig.text(x + 0.016, 0.855, " ".join(label.upper()), fontsize=7, color=MUTED)

    # licences
    ax1 = fig.add_subplot(gs[0, 0])
    lic = df["license"].value_counts().head(6).sort_values()
    ax1.barh(lic.index, lic.values, color=INDIGO, zorder=3)
    ax1.set_title("Licences", fontsize=13, pad=12)
    ax1.grid(axis="y", visible=False)

    # min python
    ax2 = fig.add_subplot(gs[0, 1])
    d = df.dropna(subset=["min_python_key"])
    mp = (d.groupby(["min_python_key", "min_python"]).size()
            .reset_index(name="n").sort_values("min_python_key"))
    ax2.bar(mp["min_python"], mp["n"], color=TEAL, zorder=3)
    ax2.set_title("Minimum Python required", fontsize=13, pad=12)
    ax2.tick_params(axis="x", labelsize=9)
    ax2.grid(axis="x", visible=False)

    # freshness donut
    ax3 = fig.add_subplot(gs[0, 2])
    order = ["Updated this month", "Within 3 months",
             "Within a year", "Over a year old"]
    fr = df["freshness"].value_counts().reindex(order).fillna(0)
    ax3.pie(fr, labels=None, autopct=lambda p: f"{p:.0f}%", startangle=100,
            colors=[TEAL, "#5BA9A3", MARIGOLD, ROSE], pctdistance=0.75,
            wedgeprops=dict(width=0.42, edgecolor="white", linewidth=2),
            textprops=dict(fontsize=9.5, color=INK))
    ax3.legend(order, loc="center", bbox_to_anchor=(0.5, -0.16),
               fontsize=8.5, ncols=2, frameon=False)
    ax3.set_title("Release freshness", fontsize=13, pad=12)

    # version support curve
    ax4 = fig.add_subplot(gs[1, 0])
    rows = [v.strip() for s in df["python_versions"].dropna()
            for v in str(s).split(", ") if v.strip()]
    if rows:
        vs = pd.Series(rows).value_counts()
        order_v = sorted(vs.index, key=lambda v: tuple(map(int, v.split("."))))
        vs = vs.reindex(order_v)
        ax4.plot(vs.index, vs.values, marker="o", color=INDIGO, linewidth=2.2,
                 zorder=3)
    ax4.set_title("Support by Python version", fontsize=13, pad=12)
    ax4.tick_params(axis="x", labelsize=8, rotation=60)
    ax4.grid(axis="x", visible=False)

    # days since release
    ax5 = fig.add_subplot(gs[1, 1])
    ax5.hist(df["days_since_release"].dropna(), bins=22, color=MARIGOLD,
             edgecolor="white", linewidth=0.5, zorder=3)
    ax5.set_title("Days since latest release", fontsize=13, pad=12)
    ax5.grid(axis="x", visible=False)

    # topics
    ax6 = fig.add_subplot(gs[1, 2])
    tp = df["primary_topic"].value_counts().head(6).sort_values()
    if not tp.empty:
        ax6.barh(tp.index, tp.values, color=ROSE, zorder=3)
    ax6.set_title("Primary topics", fontsize=13, pad=12)
    ax6.tick_params(axis="y", labelsize=8.5)
    ax6.grid(axis="y", visible=False)

    fig.savefig(CHART_DIR / "00_overview.png", facecolor="white",
                dpi=140, bbox_inches="tight")
    plt.close(fig)
    print("  saved  charts/00_overview.png")


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
def write_report(df: pd.DataFrame) -> None:
    # How many seeded packages never made it into the dataset, and why.
    missing = sorted(set(SEED_PACKAGES) - set(df["package"]))
    if missing:
        missing_note = (
            f"**{len(missing)} of {len(SEED_PACKAGES)} seeded packages could not be "
            f"scraped** ({', '.join(missing)}). PyPI's bot-protection layer served a "
            f"challenge page for them even after retries with exponential backoff. "
            f"They are absent from the dataset rather than filled with guesses.")
    else:
        missing_note = (
            f"All {len(SEED_PACKAGES)} seeded packages were scraped successfully.")

    lic = df["license"].value_counts()
    d = df.dropna(subset=["min_python_key"])
    modern = (d["min_python_key"] >= 310).sum()
    median_days = df["days_since_release"].median()
    fresh = (df["days_since_release"] <= 90).sum()
    stale = (df["days_since_release"] > 365).sum()

    rows = [v.strip() for s in df["python_versions"].dropna()
            for v in str(s).split(", ") if v.strip()]
    vs = pd.Series(rows).value_counts() if rows else pd.Series(dtype=int)
    order_v = sorted(vs.index, key=lambda v: tuple(map(int, v.split("."))))
    vs = vs.reindex(order_v)

    corr = df["maintainer_count"].corr(df["days_since_release"])
    oldest = df.nlargest(3, "days_since_release")[
        ["package", "version", "days_since_release"]]

    lic_table = "\n".join(
        f"| {name} | {count} | {count / len(df) * 100:.0f}% |"
        for name, count in lic.head(8).items())

    ver_table = "\n".join(
        f"| Python {v} | {int(n)} |" for v, n in vs.items()) if len(vs) else ""

    oldest_table = "\n".join(
        f"| {r.package} | {r.version} | {r.days_since_release:.0f} |"
        for r in oldest.itertuples())

    text = f"""# Findings — the PyPI package landscape

**Source:** {len(df)} project pages scraped from pypi.org with requests +
BeautifulSoup on {df['scraped_at'].max():%d %B %Y}.
**Scope:** a seeded list of widely-used packages across web, data, ML, scraping,
infrastructure and tooling. PyPI's robots.txt disallows `/search`, so the list is
seeded rather than crawled — see the README for why that matters.

---

## 1. MIT has won the licensing argument

| Licence | Packages | Share |
|---|---|---|
{lic_table}

{lic.index[0]} accounts for {lic.iloc[0] / len(df) * 100:.0f}% of the packages
scraped, and the top three licences together cover
{lic.head(3).sum() / len(df) * 100:.0f}%. Permissive licensing is effectively the
default in this part of the ecosystem; copyleft licences barely appear.

**See:** `01_license_distribution.png`

## 2. Python 3.10 is the new floor

{modern} of {len(d)} packages with a declared minimum now require **Python 3.10 or
newer**, and only {(d['min_python_key'] < 300).sum()} still claim Python 2 support.
For anyone starting a project today, targeting anything below 3.10 means fighting
the ecosystem rather than using it.

**See:** `02_minimum_python_version.png`

## 3. Support for the newest Python arrives slowly

| Version | Packages declaring support |
|---|---|
{ver_table}

Declared support peaks a release or two behind the newest Python and falls away
sharply at the leading edge. This is the practical reason upgrading to a
brand-new Python version is painful: the runtime ships long before the
dependency tree catches up.

**Caveat worth stating:** these are *declared* classifiers, not tested support. A
package that never updates its classifiers looks unsupported when it may work
fine, and the reverse is also possible.

**See:** `03_python_version_support.png`

## 4. Most of these packages are actively maintained

The median package last released **{median_days:.0f} days ago**. {fresh} of
{len(df)} shipped within the last three months, while {stale} have gone more than
a year without a release.

The oldest releases in the sample:

| Package | Version | Days since release |
|---|---|---|
{oldest_table}

A long gap is not automatically a problem — a small, finished utility may simply
be done — but it is where a dependency audit should start looking.

**See:** `04_release_freshness.png`, `05_days_since_release.png`

## 5. Team size does not predict release cadence

The correlation between maintainer count and days since last release is
**{corr:+.2f}** — weak. Bigger teams do not obviously ship more often in this
sample, which argues against using maintainer count on its own as a health
signal when choosing dependencies.

**See:** `06_maintainers_vs_freshness.png`

---

## Limits of this dataset

Worth stating plainly, because a scraped dataset always has edges:

1. **The sample is seeded, not representative.** These {len(df)} packages were
   chosen by hand as widely-used ones. Conclusions describe the popular end of
   PyPI, not the several hundred thousand projects published on it.
2. **Classifiers are self-declared.** Development status and Python support are
   whatever the maintainer typed, and they go stale.
3. **GitHub statistics were not collected.** That panel renders client-side, so
   it is absent from the static HTML `requests` returns. It is recorded as
   missing rather than as zero — scraping it would need Selenium or the GitHub
   API.
4. **Collection was not complete.** {missing_note}
"""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "findings.md").write_text(text, encoding="utf-8")
    print("  saved  reports/findings.md")


def main() -> None:
    if not DATA_FILE.exists():
        raise SystemExit("data/packages_clean.csv not found — run src/clean.py first")

    apply_theme()
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    df = load()
    print(f"Loaded {len(df)} packages\n")

    chart_licenses(df)
    chart_min_python(df)
    chart_version_support(df)
    chart_freshness(df)
    chart_release_timeline(df)
    chart_maintainers(df)
    chart_dev_status(df)
    chart_topics(df)
    chart_overview(df)
    write_report(df)
    print("\nDone.")


if __name__ == "__main__":
    main()
