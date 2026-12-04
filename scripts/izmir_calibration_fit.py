#!/usr/bin/env python3
"""Fit the Izmir Konak vehicle mass and auxiliary power to operator data.

Reads the calibration grid (scripts/izmir-calibration-grid.mjs: no-storage,
full service day, empty mass x auxiliary power) and the operator target
(scripts/izmir_energy_target.py), and reports:

- a least-squares surface E(m, a) = b0 + b1*m + b2*a + b3*m*a + b4*a^2
  through the grid (Wh per vehicle-km against empty mass in t and auxiliary power in kW),
  with its largest residual;
- for each empty mass, the auxiliary power that reproduces the target mean,
  and the auxiliary powers that keep the result inside the observed monthly
  range. Mass and auxiliary power are confounded: one energy figure cannot
  separate them, so the result is a line, not a point;
- the point estimate at the chosen empty mass (default 42.5 t, the middle of
  the 35-50 t plausibility range) and its residual against the monthly data;
- the summer check: the extra auxiliary power (air conditioning) that would
  raise the non-summer mean to the summer mean, at the fitted point.

Usage:
    python3 scripts/izmir_calibration_fit.py [--grid outputs/calibration/grid/grid.csv]
        [--mass-t 42.5] [--json data/izmir/konak-calibration-fit.json]

Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "data/izmir/konak-energy-target.json"


def solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting (small dense systems)."""
    n = len(vector)
    a = [row[:] + [vector[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        a[col], a[pivot] = a[pivot], a[col]
        for r in range(col + 1, n):
            f = a[r][col] / a[col][col]
            for c in range(col, n + 1):
                a[r][c] -= f * a[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (a[r][n] - sum(a[r][c] * x[c] for c in range(r + 1, n))) / a[r][r]
    return x


def least_squares(features: list[list[float]], values: list[float]) -> list[float]:
    k = len(features[0])
    ata = [[sum(f[i] * f[j] for f in features) for j in range(k)] for i in range(k)]
    atb = [sum(f[i] * v for f, v in zip(features, values)) for i in range(k)]
    return solve(ata, atb)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--grid", type=Path, default=ROOT / "outputs/calibration/grid/grid.csv")
    parser.add_argument("--mass-t", type=float, default=42.5, help="empty mass for the point estimate")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()

    target = json.loads(TARGET.read_text(encoding="utf-8"))
    fit = target["nonSummerFit"]
    mean_wh, low_wh, high_wh = fit["mean"] * 1000, fit["min"] * 1000, fit["max"] * 1000
    summer_wh = target["summer"]["mean"] * 1000
    monthly = [value * 1000 for key, value in target["monthly"].items()
               if int(key[5:]) not in (6, 7, 8, 9) and key not in target["excluded"]]

    with args.grid.open(encoding="utf-8") as handle:
        rows = [row for row in csv.DictReader(handle) if row["strategy"] == "none"]
    if len(rows) < 4:
        raise SystemExit("Need at least 4 grid cases")
    points = []
    for row in rows:
        mass_t = float(row["vehicle_mass_kg"]) / 1000
        aux_kw = float(row["aux_kw"])
        points.append((mass_t, aux_kw, float(row["grid_wh_per_vkm"]), float(row["vehicle_km"]), row["git_commit"]))
    commits = sorted({p[4] for p in points})
    # The a^2 term: more auxiliary load is slightly convex (it changes how much
    # braking energy other trams in the section can take).
    features = [[1.0, m, a, m * a, a * a] for m, a, _, _, _ in points]
    b0, b1, b2, b3, b4 = least_squares(features, [p[2] for p in points])
    model = lambda m, a: b0 + b1 * m + b2 * a + b3 * m * a + b4 * a * a  # noqa: E731
    residuals = [p[2] - model(p[0], p[1]) for p in points]

    def aux_for(m: float, e: float) -> float:
        """Auxiliary power (kW, the root >= 0 side) giving energy e at mass m."""
        linear, constant = b2 + b3 * m, b0 + b1 * m - e
        if abs(b4) < 1e-12:
            return -constant / linear
        return (-linear + (linear * linear - 4 * b4 * constant) ** 0.5) / (2 * b4)

    print(f"Grid: {len(points)} cases, commits {', '.join(commits)}")
    print(f"  {'mass t':>7s} {'aux kW':>7s} {'Wh/vkm':>9s} {'surface':>9s} {'resid':>7s} {'vkm':>8s}")
    for (m, a, e, vkm, _), r in sorted(zip(points, residuals)):
        print(f"  {m:7.1f} {a:7.1f} {e:9.1f} {model(m, a):9.1f} {r:+7.2f} {vkm:8.1f}")
    print(f"Surface: E = {b0:.2f} + {b1:.3f}·m + {b2:.3f}·a + {b3:.4f}·m·a + {b4:.4f}·a²  (m in t, a in kW); "
          f"largest residual {max(abs(r) for r in residuals):.2f} Wh/vkm")

    # Aux power per vkm: dE/da = hours of aux per km.
    print(f"\nTarget: non-summer mean {mean_wh:.0f} Wh/vkm, observed range {low_wh:.0f}-{high_wh:.0f}")
    print(f"  {'mass t':>7s} {'aux @ mean':>11s} {'aux @ min':>10s} {'aux @ max':>10s}")
    band = []
    mass = 35.0
    while mass <= 50.0 + 1e-9:
        row = {"emptyMassT": mass, "auxAtMeanKw": aux_for(mass, mean_wh),
               "auxAtMinKw": aux_for(mass, low_wh), "auxAtMaxKw": aux_for(mass, high_wh)}
        band.append(row)
        if abs(mass * 2 - round(mass * 2)) < 1e-9 and (mass * 2) % 5 == 0:
            print(f"  {mass:7.1f} {row['auxAtMeanKw']:11.1f} {row['auxAtMinKw']:10.1f} {row['auxAtMaxKw']:10.1f}")
        mass += 0.5

    m0 = args.mass_t
    a0 = aux_for(m0, mean_wh)
    hours_per_km_kw = b2 + b3 * m0 + 2 * b4 * a0  # Wh/vkm per kW of auxiliary power at the fit
    rms = (sum((value - mean_wh) ** 2 for value in monthly) / len(monthly)) ** 0.5
    ac_kw = aux_for(m0, summer_wh) - a0
    print(f"\nPoint estimate at {m0:.1f} t empty: auxiliary {a0:.1f} kW "
          f"-> {model(m0, a0):.1f} Wh/vkm (target {mean_wh:.0f})")
    print(f"  Residual against the {len(monthly)} monthly values: mean 0 by construction, "
          f"RMS {rms:.0f} Wh/vkm (= their spread; the model has no seasonal term)")
    print(f"  1 kW of auxiliary power adds {hours_per_km_kw:.1f} Wh/vkm")
    print(f"Summer check: +{summer_wh - mean_wh:.0f} Wh/vkm needs +{ac_kw:.1f} kW auxiliary "
          f"(total {a0 + ac_kw:.1f} kW) at {m0:.1f} t")

    if args.json:
        args.json.write_text(json.dumps({
            "grid": {"cases": len(points), "commits": commits,
                     "window": "service day 06:00-24:20 after 10 min warm-up, no storage, default fleet"},
            "surface": {"b0": b0, "b1PerT": b1, "b2PerKw": b2, "b3PerTKw": b3, "b4PerKw2": b4,
                        "maxResidualWhPerVkm": max(abs(r) for r in residuals)},
            "targetWhPerVkm": {"mean": mean_wh, "min": low_wh, "max": high_wh, "summerMean": summer_wh},
            "band": band,
            "pointEstimate": {"emptyMassKg": round(m0 * 1000), "auxiliaryPowerKw": round(a0, 1),
                              "whPerVkm": round(model(m0, a0), 1), "monthlyRmsWhPerVkm": round(rms, 1),
                              "whPerVkmPerAuxKw": round(hours_per_km_kw, 2)},
            "summerCheck": {"extraAuxKw": round(ac_kw, 1), "totalAuxKw": round(a0 + ac_kw, 1)},
        }, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
