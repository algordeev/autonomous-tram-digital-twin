#!/usr/bin/env python3
"""Redraw the Izmir Konak track from OpenStreetMap.

Physical positions do not change: segment lengthMeters and every fraction
along a segment (readers, signals, starts, depot portals) stay exactly as
fitted by scripts/izmir_fit_geometry.py. Only the drawn polylines change:

1. Each direction follows its own OSM route relation: T2 Halkapinar ->
   Fahrettin Altay (IZK-O segments) and T2 Fahrettin Altay -> Halkapinar
   (IZK-I segments). In Alsancak the two directions run on different streets,
   and from Karantina to Uckuyular on opposite sides of the road.
2. The drawn cycle is the outbound relation followed by the inbound one. Each
   group of segments up to and including one station platform maps physical
   metres to drawn metres linearly, with the scale chosen so that the platform
   is drawn exactly at its OSM stop node. Drawn and physical fractions along
   a segment are therefore the same, as the renderer assumes. The model's run
   past each terminal platform (it is a loop; the real terminals are stubs) is
   drawn along the return track, where a reversing tram goes.
3. Telemetry checkpoints on a street their direction does not use are
   removed (they only log a pass), and the Alsancak waypoints get their own
   node names, so the two directions share no node where they are apart.
4. Substation markers placed at segment ends follow the redrawn segments.
   The Halkapınar depot is drawn as in OSM: its stabling tracks lie beside
   the terminus, reached past the platform ends over the yard loop. Each
   depot lead (drawing and depot animation only; where trams enter and leave
   service does not change) runs from its portal along the drawn track to
   the platform end, then over the yard loop to the depot marker. Each
   terminal reader records how far its scissors crossover lies before the
   stop, so the renderer can draw the trams changing track there.
5. The three signalised crossings move to their real intersections: the stop
   line 10 m before the first OSM centreline of the crossing road, the
   clearance point 10 m after the last (an assumption; OSM has no stop lines).
   Each approach detector keeps its design distance before the stop line,
   but no earlier than 10 m past the preceding platform. OSM shows
   no signalised road on the inbound track at Uckuyular, so that approach is
   removed.

The canvas projection is the one the config already uses (an equirectangular
fit to the operator's stop coordinates, about 13.0 m per unit).

Usage:
    python3 scripts/izmir_osm_geometry.py [--check]

--check reports how far each drawn platform is from its OSM stop and exits 1
if any is further than 2 m. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "src/config/networks/izmir-konak.json"
OSM = ROOT / "data/izmir/osm-2026-12-06/t2-tracks-overpass.json"
ROADS = ROOT / "data/izmir/osm-2026-12-06/t2-crossing-roads-overpass.json"
YARD = ROOT / "data/izmir/osm-2026-12-06/halkapinar-yard-overpass.json"
# Halkapınar yard loop: from the end of the arrival platform track around to
# the stabling tracks (OSM way 725156137, then the start of way 542983101).
YARD_LOOP = [(725156137, None), (542983101, 2)]
# Depot leads as runs along drawn segments (segment, from, to fraction); "tip"
# is the Halkapınar platform end (the terminal reader's displayAt).
DEPOT_LEADS = {
    "D-HALKAPINAR-IN": [("IZK-I18", "portal", "tip")],
    "D-HALKAPINAR-OUT": [("IZK-O01", "portal", 0.0), ("IZK-I18", 1.0, "tip")],
}
TERMINAL_READER = "IZK-RI18"
CROSSOVER_SEARCH_M = 250  # scissors crossover switches within this distance of a terminal stop
DEPOT_MARKER_ABOVE_YARD = 7.0  # canvas units north of the northernmost stabling track
OUTBOUND, INBOUND = 12342706, 12342705  # T2 relations, -> Fahrettin Altay / -> Halkapinar

# Canvas projection already used by the config (fitted to its stop points).
AX, BX = 6701.546986051794, -181253.65398649868
AY, BY = -8553.455895735287, 328933.2142470279
LAT0 = 38.42

# Config station label -> OSM stop name.
OSM_NAMES = {
    "Atatürk Kapalı Spor Salonu": "Atatürk Spor Salonu",
    "Kültürpark": "Kültürpark-Atatürk Lisesi",
    "Ahmet Adnan Saygun S.M.": "Ahmed Adnan Saygun Sanat Merkezi",
    "Alsancak Stadyumu": "Alsancak Stadyum",
}
# Telemetry checkpoints on a street their direction does not run on.
WRONG_STREET_READERS = {"IZK-RO01", "IZK-RO03", "IZK-RI16"}
# Alsancak waypoints: segment id -> (from, to, label).
WAYPOINTS = {
    "IZK-O01": ("halkapinar", "o-alsancak-1", "Halkapınar → Havagazı (1/2)"),
    "IZK-O02": ("o-alsancak-1", "havagazi", "Halkapınar → Havagazı (2/2)"),
    "IZK-O03": ("havagazi", "o-alsancak-2", "Havagazı → Alsancak Gar (1/2)"),
    "IZK-O04": ("o-alsancak-2", "alsancakgar", "Havagazı → Alsancak Gar (2/2)"),
    "IZK-I16": ("stadyum", "i-alsancak-1", "Alsancak Stadyumu → Üniversite (1/2)"),
    "IZK-I17": ("i-alsancak-1", "universite", "Alsancak Stadyumu → Üniversite (2/2)"),
}
# Estimated substation markers -> (segment, end of segment), the rule of
# attach-izmir-traction-power.mjs. The Basmane marker is a verified address and
# is not moved.
SUBSTATION_ENDS = {
    "IZM-SS-FAHRETTIN": ("IZK-O18", True),
    "IZM-SS-GOZTEPE": ("IZK-O14", True),
    "IZM-SS-KONAK": ("IZK-O09", True),
    "IZM-SS-ALSANCAK": ("IZK-O04", True),
    "IZM-SS-HALKAPINAR": ("IZK-O01", False),
}
# The engine derives curve speed limits from the radius through three
# consecutive drawn points. OSM vertices are irregular (0.5-50 m apart), so
# the track is resampled evenly at about 20 m: the radius is then taken over a
# chord of about 40 m, which follows real curves without vertex noise.
RESAMPLE_M = 20.0
CHECK_TOLERANCE_M = 2.0
# Signal -> (approach detector, its design distance before the stop line in
# metres as in v0.1.0, OSM ways of the signalised road the tram crosses).
CROSSINGS = {
    "SIG-GAZI-O": ("DET-GAZI-O", 444.7, {550938266, 1362049427}),  # Cumhuriyet Bulvari
    "SIG-GAZI-I": ("DET-GAZI-I", 419.3, {550938266, 1362049427}),
    "SIG-KONAK-O": ("DET-KONAK-O", 429.0, {733627418, 733622711}),  # 390 m from Konak Iskele
    "SIG-KONAK-I": ("DET-KONAK-I", 422.8, {733627418, 733622711}),
    "SIG-UCKUYULAR-O": ("DET-UCKUYULAR-O", 244.4, {971207714, 972346400}),  # M. Kemal Sahil Bulvari
}
REMOVED_SIGNALS = {"SIG-UCKUYULAR-I": "DET-UCKUYULAR-I"}
STOP_LINE_M = 10.0
DETECTOR_AFTER_PLATFORM_M = 10.0


def metres(lat: float, lon: float) -> tuple[float, float]:
    return (math.radians(lon - 27.1) * 6371000 * math.cos(math.radians(LAT0)),
            math.radians(lat - LAT0) * 6371000)


def canvas(lat: float, lon: float) -> dict:
    return {"x": round(AX * lon + BX, 4), "y": round(AY * lat + BY, 4)}


def relation_path(ways: dict, relation: dict) -> list[tuple[float, float]]:
    """The relation's track ways joined in order into one lat/lon polyline."""
    path: list[tuple[float, float]] = []
    for member in relation["members"]:
        if member["type"] != "way" or member["role"] != "":
            continue
        geometry = [(point["lat"], point["lon"]) for point in ways[member["ref"]]["geometry"]]
        if path:
            if geometry[-1] == path[-1]:
                geometry.reverse()
            if geometry[0] != path[-1]:
                raise SystemExit(f"relation {relation['id']}: way {member['ref']} does not join the path")
            geometry = geometry[1:]
        path.extend(geometry)
    return path


class Polyline:
    """Closed drawn cycle with chainage in metres."""

    def __init__(self, points: list[tuple[float, float]]):
        self.points = points + [points[0]]
        self.chain = [0.0]
        for a, b in zip(self.points, self.points[1:]):
            self.chain.append(self.chain[-1] + math.dist(metres(*a), metres(*b)))
        self.length = self.chain[-1]

    def project(self, lat: float, lon: float, lo: float, hi: float) -> float:
        """Chainage of the nearest point within [lo, hi]."""
        px, py = metres(lat, lon)
        best = (math.inf, 0.0)
        for index, (a, b) in enumerate(zip(self.points, self.points[1:])):
            if self.chain[index + 1] < lo or self.chain[index] > hi:
                continue
            ax, ay = metres(*a)
            bx, by = metres(*b)
            dx, dy = bx - ax, by - ay
            span = dx * dx + dy * dy
            t = 0.0 if span == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / span))
            distance = math.hypot(px - ax - t * dx, py - ay - t * dy)
            if distance < best[0]:
                best = (distance, self.chain[index] + t * math.sqrt(span))
        return best[1]

    def at(self, v: float) -> tuple[float, float]:
        v %= self.length
        for index in range(len(self.chain) - 1):
            if v <= self.chain[index + 1]:
                span = self.chain[index + 1] - self.chain[index]
                t = 0.0 if span == 0 else (v - self.chain[index]) / span
                (la, lo), (lb, lob) = self.points[index], self.points[index + 1]
                return la + t * (lb - la), lo + t * (lob - lo)
        return self.points[-1]

    def between(self, v0: float, v1: float) -> list[tuple[float, float]]:
        """Points from chainage v0 to v1 (v1 > v0, may wrap past the end)."""
        out = [self.at(v0)]
        lap = math.floor(v0 / self.length) * self.length
        index = 0
        while True:
            for k in range(1, len(self.chain)):
                position = lap + self.chain[k]
                if position <= v0 + 1e-6:
                    continue
                if position >= v1 - 1e-6:
                    out.append(self.at(v1))
                    return out
                out.append(self.points[k])
            lap += self.length
            index += 1
            if index > 2:
                raise ValueError("segment longer than two cycles")


def resample(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Evenly spaced points (about RESAMPLE_M apart) along a lat/lon polyline.

    Vertices where the track turns by more than 45 degrees (the joins of the
    two directions at the terminals) are kept, so resampling cannot cut them.
    """
    xy = [metres(*p) for p in points]
    breaks = [0]
    for k in range(1, len(points) - 1):
        a = math.atan2(xy[k][1] - xy[k - 1][1], xy[k][0] - xy[k - 1][0])
        b = math.atan2(xy[k + 1][1] - xy[k][1], xy[k + 1][0] - xy[k][0])
        turn = abs((b - a + math.pi) % (2 * math.pi) - math.pi)
        if turn > math.radians(45):
            breaks.append(k)
    breaks.append(len(points) - 1)
    out: list[tuple[float, float]] = []
    for first, last in zip(breaks, breaks[1:]):
        piece = points[first: last + 1]
        chain = [0.0]
        for a, b in zip(piece, piece[1:]):
            chain.append(chain[-1] + math.dist(metres(*a), metres(*b)))
        if chain[-1] == 0:
            continue
        count = max(1, round(chain[-1] / RESAMPLE_M))
        index = 0
        for k in range(0 if not out else 1, count + 1):
            target = chain[-1] * k / count
            while index < len(chain) - 2 and chain[index + 1] < target:
                index += 1
            span = chain[index + 1] - chain[index]
            t = 0.0 if span == 0 else (target - chain[index]) / span
            (la, lo), (lb, lob) = piece[index], piece[index + 1]
            out.append((la + t * (lb - la), lo + t * (lob - lo)))
    return out


def load_osm() -> tuple[Polyline, float, dict]:
    data = json.loads(OSM.read_text(encoding="utf-8"))
    ways = {e["id"]: e for e in data["elements"] if e["type"] == "way"}
    nodes = {e["id"]: e for e in data["elements"] if e["type"] == "node"}
    relations = {e["id"]: e for e in data["elements"] if e["type"] == "relation"}
    outbound = relation_path(ways, relations[OUTBOUND])
    inbound = relation_path(ways, relations[INBOUND])
    cycle = Polyline(outbound + inbound)
    split = cycle.chain[len(outbound) - 1]  # chainage where the inbound part starts (minus the gap)
    stops = {}
    for direction, relation_id, lo, hi in (("O", OUTBOUND, 0.0, split + 1), ("I", INBOUND, split, cycle.length)):
        for member in relations[relation_id]["members"]:
            if member["role"].startswith("stop") and member["ref"] in nodes:
                node = nodes[member["ref"]]
                stops[(direction, node["tags"]["name"])] = (
                    cycle.project(node["lat"], node["lon"], lo, hi), (node["lat"], node["lon"]))
    return cycle, split, stops


def physical_layout(network: dict) -> tuple[list[str], dict, float]:
    order = network["routes"][0]["segmentIds"]
    segments = {s["id"]: s for s in network["segments"]}
    start, position = {}, 0.0
    for segment_id in order:
        start[segment_id] = position
        position += segments[segment_id]["lengthMeters"]
    return order, start, position


def redraw(network: dict, cycle: Polyline, stops: dict) -> tuple[list[tuple[str, float, float]], dict]:
    order, start, total = physical_layout(network)
    segments = {s["id"]: s for s in network["segments"]}
    network["readers"] = [r for r in network["readers"] if r["id"] not in WRONG_STREET_READERS]
    platforms = {}  # segment id -> (physical position, drawn chainage, label)
    for reader in network["readers"]:
        if reader["kind"] != "station":
            continue
        direction = reader["segmentId"].split("-")[1][0]
        name = OSM_NAMES.get(reader["label"], reader["label"])
        if (direction, name) not in stops:
            raise SystemExit(f"{reader['id']}: no OSM stop '{name}' in direction {direction}")
        u = start[reader["segmentId"]] + reader.get("displayAt", reader["at"]) * segments[reader["segmentId"]]["lengthMeters"]
        if reader["segmentId"] in platforms:
            raise SystemExit(f"{reader['segmentId']} has two platforms")
        platforms[reader["segmentId"]] = (u, stops[(direction, name)][0], reader["label"])
    # Groups: consecutive segments up to and including one with a platform.
    groups, pending = [], []
    for segment_id in order:
        pending.append(segment_id)
        if segment_id in platforms:
            groups.append(pending)
            pending = []
    if pending:
        groups[0] = pending + groups[0]  # trailing platform-less segments lead the first group

    def run(v_start: float) -> tuple[float, dict]:
        mapping, v = {}, v_start
        for group in groups:
            u0 = start[group[0]] % total
            u_end = u0 + sum(segments[s]["lengthMeters"] for s in group)
            u_p, v_p, _ = platforms[group[-1]]
            u_p += total if u_p < u0 else 0.0
            v_p = v + (v_p - v) % cycle.length  # next occurrence of the stop ahead of v
            scale = (v_p - v) / (u_p - u0)
            for segment_id in group:
                length = segments[segment_id]["lengthMeters"]
                mapping[segment_id] = (v, scale)
                v += scale * length
        return v - v_start, mapping

    # Start where the first group starts, at the drawn position its platform
    # implies, then solve for the start that closes the cycle.
    first_platform = platforms[groups[0][-1]]
    v_start = first_platform[1] - (first_platform[0] - start[groups[0][0]] % total)
    for _ in range(50):
        closure, mapping = run(v_start)
        error = closure - cycle.length
        if abs(error) < 1e-6:
            break
        step = 1e-3
        slope = (run(v_start + step)[0] - closure) / step
        v_start -= error / slope
    else:
        raise SystemExit(f"drawn cycle does not close (error {error:.3f} m)")

    report, drawn = [], {}
    for segment_id in order:
        v0, scale = mapping[segment_id]
        if not 0.7 < scale < 1.7:
            raise SystemExit(f"{segment_id}: drawn/physical scale {scale:.3f} out of range")
        if not 0.87 < scale < 1.15:
            # Known case: the official Ataturk Spor Salonu -> Alsancak Gar leg
            # (towards Halkapinar) is 374 m, shorter than the 552 m straight
            # line between the two stops; see docs/CALIBRATION.md.
            print(f"  note: {segment_id} drawn at {scale:.3f} x its physical length")
        v1 = v0 + scale * segments[segment_id]["lengthMeters"]
        segments[segment_id]["points"] = [canvas(lat, lon) for lat, lon in resample(cycle.between(v0, v1))]
        report.append((segment_id, scale, v1 - v0))
        drawn[segment_id] = (v0, scale)
    for segment_id, (origin, destination, label) in WAYPOINTS.items():
        segments[segment_id]["from"], segments[segment_id]["to"] = origin, destination
        segments[segment_id]["label"] = label
    return report, drawn


def road_crossings(cycle: Polyline, way_ids: set, lo: float, hi: float) -> list[float]:
    """Chainages in [lo, hi] where the given OSM road ways cross the track."""
    roads = [e for e in json.loads(ROADS.read_text(encoding="utf-8"))["elements"]
             if e["type"] == "way" and e["id"] in way_ids]
    track = [metres(*p) for p in cycle.points]
    found = []
    for road in roads:
        line = [metres(p["lat"], p["lon"]) for p in road["geometry"]]
        for k in range(len(track) - 1):
            if cycle.chain[k + 1] < lo or cycle.chain[k] > hi:
                continue
            p1, p2 = track[k], track[k + 1]
            for p3, p4 in zip(line, line[1:]):
                d = (p2[0] - p1[0]) * (p4[1] - p3[1]) - (p2[1] - p1[1]) * (p4[0] - p3[0])
                if abs(d) < 1e-12:
                    continue
                s = ((p3[0] - p1[0]) * (p4[1] - p3[1]) - (p3[1] - p1[1]) * (p4[0] - p3[0])) / d
                u = ((p3[0] - p1[0]) * (p2[1] - p1[1]) - (p3[1] - p1[1]) * (p2[0] - p1[0])) / d
                if 0 <= s <= 1 and 0 <= u <= 1:
                    v = cycle.chain[k] + s * (cycle.chain[k + 1] - cycle.chain[k])
                    if lo <= v <= hi:
                        found.append(v)
    return sorted(found)


def place_signals(network: dict, cycle: Polyline, split: float, drawn: dict) -> list[str]:
    segments = {s["id"]: s for s in network["segments"]}
    readers = {r["id"]: r for r in network["readers"]}
    order, start, _ = physical_layout(network)
    platforms = [start[r["segmentId"]] + r.get("displayAt", r["at"]) * segments[r["segmentId"]]["lengthMeters"]
                 for r in network["readers"] if r["kind"] == "station"]

    def physical(segment_id: str, v: float) -> float:
        """Drawn chainage on a segment -> fraction of the segment (0..1)."""
        v0, scale = drawn[segment_id]
        span = scale * segments[segment_id]["lengthMeters"]
        return ((v - v0) % cycle.length) / span

    lines = []
    for signal_id, (detector_id, design_m, way_ids) in CROSSINGS.items():
        signal = next(s for s in network["signals"] if s["id"] == signal_id)
        detector = readers[detector_id]
        old_segment = signal["segmentId"]
        outbound = signal["segmentId"].startswith("IZK-O")
        lo, hi = (0.0, split + 1.0) if outbound else (split, cycle.length)
        crossings = road_crossings(cycle, way_ids, lo, hi)
        if not crossings:
            raise SystemExit(f"{signal_id}: the OSM road does not cross this direction")
        v_stop, v_clear = crossings[0] - STOP_LINE_M, crossings[-1] + STOP_LINE_M
        home = next((sid for sid in drawn if sid.startswith(signal["segmentId"][:5])
                     and 0 <= physical(sid, v_stop) and physical(sid, v_clear) <= 1), None)
        if home is None:
            raise SystemExit(f"{signal_id}: the crossing zone spans two segments")
        length = segments[home]["lengthMeters"]
        signal["segmentId"] = home
        signal["at"] = round(physical(home, v_stop), 6)
        signal["clearAt"] = round(physical(home, v_clear), 6)
        # The approach detector keeps its design distance before the stop
        # line, but no earlier than 10 m past the preceding platform.
        stop_line = start[home] + signal["at"] * length
        platform = max(u for u in platforms if u < stop_line)
        detector_position = max(stop_line - design_m, platform + DETECTOR_AFTER_PLATFORM_M)
        detector["segmentId"] = next(sid for sid in order
                                     if start[sid] <= detector_position < start[sid] + segments[sid]["lengthMeters"])
        detector["at"] = round((detector_position - start[detector["segmentId"]])
                               / segments[detector["segmentId"]]["lengthMeters"], 6)
        detector_gap = stop_line - detector_position
        if detector_gap < 80:
            raise SystemExit(f"{detector_id}: only {detector_gap:.0f} m before its stop line")
        lines.append(f"  {signal_id}: {home}{'' if home == old_segment else ' (was ' + old_segment + ')'} "
                     f"stop line at {signal['at'] * length:.0f} m, zone {(signal['clearAt'] - signal['at']) * length:.0f} m, "
                     f"detector {detector_gap:.0f} m before")
    network["signals"] = [s for s in network["signals"] if s["id"] not in REMOVED_SIGNALS]
    network["readers"] = [r for r in network["readers"] if r["id"] not in REMOVED_SIGNALS.values()]
    return lines


def point_on(segment: dict, fraction: float) -> tuple[float, float]:
    points = [(p["x"], p["y"]) for p in segment["points"]]
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    target = fraction * sum(lengths)
    for (a, b), length in zip(zip(points, points[1:]), lengths):
        if target <= length or length == lengths[-1]:
            t = 0.0 if length == 0 else min(1.0, target / length)
            return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
        target -= length
    return points[-1]


def run_along(segment: dict, start: float, end: float) -> list[tuple[float, float]]:
    """Drawn points of `segment` from fraction `start` to `end` (either direction)."""
    points = [(p["x"], p["y"]) for p in segment["points"]]
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    total = sum(lengths)
    cumulative = [0.0]
    for length in lengths:
        cumulative.append(cumulative[-1] + length)
    low, high = sorted((start, end))
    inner = [p for p, c in zip(points, cumulative) if low * total < c < high * total]
    run = [point_on(segment, low)] + inner + [point_on(segment, high)]
    return run if start <= end else run[::-1]


def update_depot(network: dict) -> None:
    yard = {e["id"]: e for e in json.loads(YARD.read_text(encoding="utf-8"))["elements"] if e["type"] == "way"}
    to_canvas = lambda node: (AX * node["lon"] + BX, AY * node["lat"] + BY)
    loop: list[tuple[float, float]] = []
    for way_id, count in YARD_LOOP:
        loop += [to_canvas(node) for node in yard[way_id]["geometry"][:count]]
    stabling = [[to_canvas(node) for node in way["geometry"]] for way in yard.values()
                if way["tags"].get("railway") == "tram" and way["tags"].get("service") == "yard"]
    segments = {s["id"]: s for s in network["segments"]}
    tip = next(r for r in network["readers"] if r["id"] == TERMINAL_READER)["displayAt"]
    rounded = lambda points: [{"x": round(x, 4), "y": round(y, 4)} for x, y in points]
    depot = network["depots"][0]
    marker = (loop[-1][0], min(y for track in stabling for _, y in track) - DEPOT_MARKER_ABOVE_YARD)
    depot["point"] = {"x": round(marker[0], 4), "y": round(marker[1], 4)}
    depot["yardTracks"] = [rounded(track) for track in stabling]
    for portal in depot["portals"]:
        path: list[tuple[float, float]] = []
        for segment_id, start, end in DEPOT_LEADS[portal["id"]]:
            fraction = lambda value: portal["portalAt"] if value == "portal" else tip if value == "tip" else value
            path += run_along(segments[segment_id], fraction(start), fraction(end))
        path += loop + [marker]
        deduplicated = [p for i, p in enumerate(path) if i == 0 or math.dist(p, path[i - 1]) > 1e-6]
        portal["trackPoints"] = rounded(deduplicated)


def mark_terminal_crossovers(network: dict, stops: dict) -> None:
    """Distance range from each terminal stop to its scissors crossover (display only).

    The trams are bidirectional: they leave a terminus driving from the other
    cab along the track they arrived on and change track on the scissors
    crossover; a tram bound for the second platform changes track on the same
    crossover before the stop. The renderer draws that move over this range.
    """
    switches = [(e["lat"], e["lon"]) for e in json.loads(OSM.read_text(encoding="utf-8"))["elements"]
                if e["type"] == "node" and e.get("tags", {}).get("railway") == "switch"]
    for reader in network["readers"]:
        if reader["kind"] != "station" or not reader.get("terminal"):
            continue
        direction = reader["segmentId"].split("-")[1][0]
        stop = metres(*stops[(direction, OSM_NAMES.get(reader["label"], reader["label"]))][1])
        near = sorted(d for d in (math.dist(stop, metres(*s)) for s in switches) if d <= CROSSOVER_SEARCH_M)
        if len(near) != 4:
            raise SystemExit(f"{reader['id']}: expected 4 crossover switches, found {len(near)}")
        reader["crossoverMeters"] = [round(near[0]), round(near[-1])]


def update_markers(network: dict) -> None:
    segments = {s["id"]: s for s in network["segments"]}
    for substation in network["tractionPowerSystem"]["substations"]:
        if substation["id"] in SUBSTATION_ENDS:
            segment_id, end = SUBSTATION_ENDS[substation["id"]]
            point = segments[segment_id]["points"][-1 if end else 0]
            substation["point"] = {"x": point["x"], "y": point["y"]}
    update_depot(network)
    context = network["mapContext"]
    context["subtitle"] = "Halkapınar ↔ Fahrettin Altay · OpenStreetMap track geometry, official stop distances"
    context["sourceLabel"] = ("İzmir BB açık veri portalı (stop positions and distances) · "
                              "track © OpenStreetMap contributors, ODbL (2026-12-06)")


def check(network: dict, stops: dict) -> float:
    segments = {s["id"]: s for s in network["segments"]}
    worst = 0.0
    for reader in network["readers"]:
        if reader["kind"] != "station":
            continue
        direction = reader["segmentId"].split("-")[1][0]
        lat, lon = stops[(direction, OSM_NAMES.get(reader["label"], reader["label"]))][1]
        x, y = point_on(segments[reader["segmentId"]], reader.get("displayAt", reader["at"]))
        target = canvas(lat, lon)
        error = math.dist((x, y), (target["x"], target["y"])) * 13.0
        worst = max(worst, error)
        if error > CHECK_TOLERANCE_M:
            print(f"  {reader['id']} {reader['label']}: drawn {error:.1f} m from its OSM stop")
    print(f"  {sum(r['kind'] == 'station' for r in network['readers'])} platforms, "
          f"largest distance from the OSM stop {worst:.2f} m")
    return worst


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="check only; exit 1 on a mismatch")
    args = parser.parse_args()
    network = json.loads(CONFIG.read_text(encoding="utf-8"))
    cycle, split, stops = load_osm()
    if args.check:
        sys.exit(0 if check(network, stops) <= CHECK_TOLERANCE_M else 1)
    report, drawn = redraw(network, cycle, stops)
    update_markers(network)
    mark_terminal_crossovers(network, stops)
    for line in place_signals(network, cycle, split, drawn):
        print(line)
    scales = [scale for _, scale, _ in report]
    print(f"OSM cycle {cycle.length:.0f} m drawn for {physical_layout(network)[2]:.0f} m physical; "
          f"drawn/physical scale {min(scales):.3f}-{max(scales):.3f}")
    worst = check(network, stops)
    if worst > CHECK_TOLERANCE_M:
        raise SystemExit("platforms are not drawn at their OSM stops")
    CONFIG.write_text(json.dumps(network, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {CONFIG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
