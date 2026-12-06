#!/usr/bin/env python3
"""Calibration target for the Izmir Konak tram from the operator's open data.

Reads the monthly traction energy per km (km_basina_cer_tuk.csv, Izmir Metro
A.S., Izmir Acik Veri Portali) and prints the Konak line's monthly series,
the non-summer mean and range used as the calibration target, and the summer
mean used only as a sanity check of the auxiliary model.

Usage:
    python3 scripts/izmir_energy_target.py [--csv PATH] [--json OUT]

Standard library only. The defaults reproduce the target in docs/CALIBRATION.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSV = ROOT / "data/izmir/raw-2026-12-05/km_basina_cer_tuk.csv"

WINDOW = ((2024, 10), (2026, 9))  # 24 months, two full non-summer seasons
SUMMER_MONTHS = (6, 7, 8, 9)
# 1.38 kWh/km is the lowest value in the line's history (next lowest 2.09)
# and 3.5 standard deviations below its non-summer mean; treated as a data
# error, excluded from the fit and reported.
EXCLUDED = {(2025, 1): "outlier (1.38 kWh/km, likely data error)"}


def read_konak(path: Path) -> dict[tuple[int, int], float]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle, delimiter=";")
        series = {}
        for row in rows:
            value = row["KONAK_TRAMVAYI"].strip()
            if value in ("", "-"):
                continue
            series[(int(row["YIL"]), int(row["AY"]))] = float(value.replace(",", "."))
    return series


def describe(values: list[float]) -> dict[str, float]:
    return {
        "n": len(values),
        "mean": round(statistics.mean(values), 4),
        "sd": round(statistics.stdev(values), 4),
        "min": min(values),
        "max": max(values),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--json", type=Path, help="write the summary as JSON")
    args = parser.parse_args()

    series = read_konak(args.csv)
    window = {k: v for k, v in sorted(series.items()) if WINDOW[0] <= k <= WINDOW[1]}
    non_summer = {k: v for k, v in window.items() if k[1] not in SUMMER_MONTHS}
    fit = {k: v for k, v in non_summer.items() if k not in EXCLUDED}
    summer = {k: v for k, v in window.items() if k[1] in SUMMER_MONTHS}

    print(f"Konak tram traction energy (kWh/km), {WINDOW[0][0]}-{WINDOW[0][1]:02d} to "
          f"{WINDOW[1][0]}-{WINDOW[1][1]:02d}")
    for (year, month), value in window.items():
        tag = "summer (check only)" if month in SUMMER_MONTHS else "fit"
        if (year, month) in EXCLUDED:
            tag = "EXCLUDED: " + EXCLUDED[(year, month)]
        print(f"  {year}-{month:02d}  {value:5.2f}  {tag}")

    target = describe(list(fit.values()))
    with_outlier = describe(list(non_summer.values()))
    summer_stats = describe(list(summer.values()))
    ratio = summer_stats["mean"] / target["mean"]
    print(f"\nNon-summer, fit set:      mean {target['mean']:.3f}  sd {target['sd']:.3f}  "
          f"range {target['min']:.2f}-{target['max']:.2f}  (n={target['n']})")
    print(f"Non-summer, incl. outlier: mean {with_outlier['mean']:.3f}  (n={with_outlier['n']})")
    print(f"Summer (Jun-Sep):          mean {summer_stats['mean']:.3f}  "
          f"range {summer_stats['min']:.2f}-{summer_stats['max']:.2f}  (n={summer_stats['n']}), "
          f"{(ratio - 1) * 100:+.1f}% against the fit mean")

    if args.json:
        summary = {
            "source": "Izmir Metro A.S., km_basina_cer_tuk.csv, column KONAK_TRAMVAYI",
            "unit": "kWh/km",
            "window": [f"{WINDOW[0][0]}-{WINDOW[0][1]:02d}", f"{WINDOW[1][0]}-{WINDOW[1][1]:02d}"],
            "excluded": {f"{y}-{m:02d}": reason for (y, m), reason in EXCLUDED.items()},
            "monthly": {f"{y}-{m:02d}": v for (y, m), v in window.items()},
            "nonSummerFit": target,
            "nonSummerIncludingExcluded": with_outlier,
            "summer": summer_stats,
            "summerToNonSummerRatio": round(ratio, 4),
        }
        args.json.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
