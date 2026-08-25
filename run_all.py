"""Run the whole Task 5 pipeline in one command:  python run_all.py

Pass --refresh to bypass the HTML cache and fetch live pages:
    python run_all.py --refresh
"""
import subprocess, sys
from pathlib import Path

refresh = "--refresh" in sys.argv
STEPS = [
    ("Scraping PyPI project pages", ["src/scraper.py"] + (["--refresh"] if refresh else [])),
    ("Cleaning into a structured dataset", ["src/clean.py"]),
    ("Exploratory analysis and charts", ["src/analyze.py"]),
    ("Exporting to CSV and Excel", ["src/export.py"]),
]
root = Path(__file__).resolve().parent
for i, (label, args) in enumerate(STEPS, 1):
    print(f"\n[{i}/{len(STEPS)}] {label}\n" + "-" * 52)
    cmd = [sys.executable, str(root / args[0])] + args[1:]
    if subprocess.run(cmd).returncode:
        sys.exit(f"Failed at: {args[0]}")
print("\nAll done. See charts/, reports/findings.md and data/exports/.")
