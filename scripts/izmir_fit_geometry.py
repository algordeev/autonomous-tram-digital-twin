#!/usr/bin/env python3
"""Fit the Izmir Konak track lengths to the official inter-stop distances.

The official distances (Izmir Metro A.S., "Konak Tramvayi Durak Mesafeleri",
sol = towards Fahrettin Altay, sag = towards Halkapinar) give the distance
from each stop to the next along each direction. The network config keeps its
topology and drawn geometry; only physical positions change:

One official distance is corrected (see CORRECTIONS below).

1. Station platforms, in cycle order from Halkapinar, are the knots. A
   station reader's platform (where trams stop) is at `displayAt`; `at` is
   its approach detector. Each platform keeps its order and moves so that
   every stop-to-stop distance equals the official one.
2. Every other position on the cycle (segment ends, signals, traffic
   detectors, start positions, depot portals) is moved by linear
   interpolation between the two neighbouring platforms, so it keeps its
   relative place between those stops. A stop's approach detector keeps its
   distance in metres before its platform (160 m in the network config).
3. Segment lengthMeters and every segment fraction (at, displayAt, clearAt,
   progress, portalAt, exitProgress) are rewritten from the moved positions.

Running it again on a fitted config changes nothing beyond 1 mm of rounding.

Usage:
    python3 scripts/izmir_fit_geometry.py [--check]

--check only prints the comparison and exits 1 if any leg differs by more
than 0.5 m.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "src/config/networks/izmir-konak.json"
RAW = ROOT / "data/izmir/raw-2026-12-05"
DIRECTIONS = (
    ("tramvay-konak-durak-mesafeleri-sol.csv", "towards Fahrettin Altay"),
    ("tramvay-konak-durak-mesafeleri-sag.csv", "towards Halkapinar"),
)
# Official stop names -> station reader labels in the network config.
NAMES = {
    "Halkapınar": "Halkapınar",
    "Havagazı": "Havagazı",
    "Alsancak Gar": "Alsancak Gar",
    "ASS": "Atatürk Kapalı Spor Salonu",
    "Hocazade Cami": "Hocazade Camii",
    "Kültürpark": "Kültürpark",
    "Gazi Bulvarı": "Gazi Bulvarı",
    "Konak İskele": "Konak İskele",
    "Karataş": "Karataş",
    "Karantina": "Karantina",
    "Köprü": "Köprü",
    "Sadıkbey": "Sadıkbey",
    "Göztepe": "Göztepe",
    "Güzelyalı": "Güzelyalı",
    "AASSM": "Ahmet Adnan Saygun S.M.",
    "Üçkuyular": "Üçkuyular",
    "Fahrettin Altay": "Fahrettin Altay",
    "Üniversite": "Üniversite",
    "Alsancak Stadyumu": "Alsancak Stadyumu",
}
TOLERANCE_M = 0.5
# Corrections to the official distances, (file, from, to) -> metres. The
# towards-Halkapinar file gives Ataturk Spor Salonu -> Alsancak Gar as 374 m,
# but the two stops are 552 m apart in a straight line (official stop
# positions) and the OpenStreetMap track between them is 576 m. The operator's
# own figure for the same pair of stops in the other direction, 557 m, is used.
CORRECTIONS = {
    ("tramvay-konak-durak-mesafeleri-sag.csv", "Atatürk Kapalı Spor Salonu", "Alsancak Gar"): 557.0,
}


def official_legs() -> list[tuple[str, str, float]]:
    """Official legs around the cycle, starting and ending at Halkapinar."""
    legs = []
    for name, _ in DIRECTIONS:
        with (RAW / name).open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter=";"))
        stops = [NAMES[row["ISTASYON_ADI"].strip()] for row in rows]
        for index in range(1, len(rows)):
            official = float(rows[index]["MESAFE"])
            legs.append((stops[index - 1], stops[index],
                         CORRECTIONS.get((name, stops[index - 1], stops[index]), official)))
    return legs


class Cycle:
    def __init__(self, network: dict):
        self.segments = {item["id"]: item for item in network["segments"]}
        self.order = network["routes"][0]["segmentIds"]
        self.start = {}
        position = 0.0
        for segment_id in self.order:
            self.start[segment_id] = position
            position += self.segments[segment_id]["lengthMeters"]
        self.length = position

    def position(self, segment_id: str, fraction: float) -> float:
        return self.start[segment_id] + fraction * self.segments[segment_id]["lengthMeters"]


def platform_at(reader: dict) -> float:
    """Where trams stop for this reader (the engine's platform point)."""
    return reader.get("displayAt", reader["at"])


def station_knots(network: dict, cycle: Cycle) -> list[tuple[float, str]]:
    stations = sorted(
        (cycle.position(reader["segmentId"], platform_at(reader)), reader["label"])
        for reader in network["readers"]
        if reader["kind"] == "station"
    )
    first = next(index for index, (_, label) in enumerate(stations) if label == "Halkapınar")
    ordered = stations[first:] + [(x + cycle.length, label) for x, label in stations[:first]]
    return ordered


def compare(network: dict) -> float:
    cycle = Cycle(network)
    knots = station_knots(network, cycle)
    knots = knots + [(knots[0][0] + cycle.length, knots[0][1])]
    legs = official_legs()
    worst = 0.0
    model_names = [label for _, label in knots]
    official_names = [legs[0][0]] + [leg[1] for leg in legs]
    if model_names != official_names:
        raise SystemExit(f"Stop order differs:\n  model    {model_names}\n  official {official_names}")
    for index, (origin, destination, official) in enumerate(legs):
        model = knots[index + 1][0] - knots[index][0]
        worst = max(worst, abs(model - official))
        print(f"  {origin:>26s} -> {destination:<26s} official {official:6.0f}  model {model:8.1f}  "
              f"{(model - official) / official * 100:+6.1f}%")
    print(f"  cycle {cycle.length:.1f} m, official sum {sum(leg[2] for leg in legs):.0f} m, "
          f"worst leg difference {worst:.2f} m")
    return worst


def fit(network: dict) -> None:
    cycle = Cycle(network)
    knots = station_knots(network, cycle)
    origin = knots[0][0]  # Halkapinar platform
    # Old knot positions measured from the origin, closing the cycle at its length.
    old = [x - origin for x, _ in knots] + [cycle.length]
    new = [0.0]
    for _, _, distance in official_legs():
        new.append(new[-1] + distance)
    new_cycle = new[-1]

    def rotated(x: float) -> float:
        return (x - origin) % cycle.length

    def remap(u: float) -> float:
        """Old distance from the origin -> new one; periodic beyond one cycle."""
        laps, u = divmod(u, cycle.length)
        for index in range(1, len(old)):
            if u <= old[index]:
                share = (u - old[index - 1]) / (old[index] - old[index - 1])
                return laps * new_cycle + new[index - 1] + share * (new[index] - new[index - 1])
        raise ValueError(f"position {u} outside the cycle")

    # Segment start (old, rotated) and new start and length. The segment that
    # contains the origin runs past the end of the cycle; remap is periodic.
    old_start, new_start, new_length = {}, {}, {}
    for segment_id in cycle.order:
        u0 = rotated(cycle.start[segment_id])
        u1 = u0 + cycle.segments[segment_id]["lengthMeters"]
        old_start[segment_id] = u0
        new_start[segment_id] = remap(u0)
        new_length[segment_id] = remap(u1) - new_start[segment_id]
        if not new_length[segment_id] > 0:
            raise ValueError(f"{segment_id} would get a non-positive length")

    def fraction(segment_id: str, value: float) -> float:
        u = rotated(cycle.position(segment_id, value))
        if u < old_start[segment_id] - 1e-9:
            u += cycle.length  # on the part of the origin segment past the wrap
        share = (remap(u) - new_start[segment_id]) / new_length[segment_id]
        return round(min(1.0, max(0.0, share)), 6)

    lengths = {segment["id"]: segment["lengthMeters"] for segment in network["segments"]}
    for reader in network["readers"]:
        if "displayAt" in reader:
            # Approach detector: same metres before the platform as before.
            offset = (reader["displayAt"] - reader["at"]) * lengths[reader["segmentId"]]
            reader["displayAt"] = fraction(reader["segmentId"], reader["displayAt"])
            at = reader["displayAt"] - offset / new_length[reader["segmentId"]]
            if not 0 <= at < reader["displayAt"]:
                raise ValueError(f"{reader['id']}: detector would leave its segment")
            reader["at"] = round(at, 6)
        else:
            reader["at"] = fraction(reader["segmentId"], reader["at"])
    for signal in network["signals"]:
        signal["at"] = fraction(signal["segmentId"], signal["at"])
        if "clearAt" in signal:
            signal["clearAt"] = fraction(signal["segmentId"], signal["clearAt"])
    for start in network.get("starts", []):
        start["progress"] = fraction(start["segmentId"], start["progress"])
    for group in network.get("fleetGroups", []):
        for start in group.get("starts", []):
            start["progress"] = fraction(start["segmentId"], start["progress"])
    for depot in network.get("depots", []):
        for portal in depot.get("portals", []):
            portal["portalAt"] = fraction(portal["portalSegmentId"], portal["portalAt"])
            portal["exitProgress"] = fraction(portal["exitSegmentId"], portal["exitProgress"])
    for segment in network["segments"]:
        segment["lengthMeters"] = round(new_length[segment["id"]], 3)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare only; exit 1 on a mismatch")
    args = parser.parse_args()
    network = json.loads(CONFIG.read_text(encoding="utf-8"))
    print("Before:" if not args.check else "Current:")
    worst = compare(network)
    if args.check:
        sys.exit(0 if worst <= TOLERANCE_M else 1)
    fit(network)
    print("\nAfter:")
    worst = compare(network)
    if worst > TOLERANCE_M:
        raise SystemExit(f"Fit failed: worst leg differs by {worst:.2f} m")
    CONFIG.write_text(json.dumps(network, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nWrote {CONFIG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
