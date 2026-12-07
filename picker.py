#!/usr/bin/env python3
"""Pick Tesla Supercharger stops along a route, preferring new ones.

Given an ordered list of candidate Superchargers (name, mile marker, stall
count), a list of sites already visited, and a maximum range between stops,
this tool builds a charging plan. It prefers Superchargers you have not
used yet, and it falls back to a visited site only when no new one is
reachable. Destination must stay within range of the last chosen stop.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path


class RouteError(ValueError):
    """The route cannot be completed with the given range and candidates."""


@dataclass(frozen=True)
class Waypoint:
    name: str
    mile: float


@dataclass(frozen=True)
class Candidate:
    name: str
    mile: float
    stalls: int


@dataclass(frozen=True)
class Pick:
    stop: Candidate
    is_new: bool


def normalize_name(name: str) -> str:
    return " ".join(name.strip().lower().split())


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_route(path: Path) -> tuple[str, Waypoint, Waypoint, float, list[Candidate]]:
    data = load_json(path)
    try:
        origin = Waypoint(name=str(data["origin"]["name"]), mile=float(data["origin"]["mile"]))
        destination = Waypoint(
            name=str(data["destination"]["name"]),
            mile=float(data["destination"]["mile"]),
        )
        max_range = float(data["max_range_miles"])
        candidates = [
            Candidate(
                name=str(row["name"]),
                mile=float(row["mile"]),
                stalls=int(row["stalls"]),
            )
            for row in data["candidates"]
        ]
    except (KeyError, TypeError, ValueError) as exc:
        raise RouteError(
            "Route file needs origin, destination, max_range_miles, and candidates "
            "with name, mile, and stalls."
        ) from exc
    if destination.mile < origin.mile:
        raise RouteError("Destination mile must be at or beyond the origin mile.")
    if max_range <= 0:
        raise RouteError("max_range_miles must be greater than zero.")
    route_name = str(data.get("route_name") or "Route")
    return route_name, origin, destination, max_range, candidates


def load_visited(path: Path | None) -> set[str]:
    if path is None:
        return set()
    data = load_json(path)
    names = data.get("visited") if isinstance(data, dict) else data
    if not isinstance(names, list):
        raise RouteError("Visited file must be a list, or an object with a 'visited' list.")
    return {normalize_name(str(name)) for name in names}


def reachable(candidates: list[Candidate], current_mile: float, max_range: float) -> list[Candidate]:
    return [stop for stop in candidates if current_mile < stop.mile <= current_mile + max_range]


def choose_stop(options: list[Candidate], visited: set[str]) -> Candidate:
    """Prefer an unvisited stop. Fall back to a visited one only if needed.

    In either pool, pick the farthest stop along the route so the trip still
    makes progress. If two stops share a mile marker, prefer more stalls.
    """
    unvisited = [stop for stop in options if normalize_name(stop.name) not in visited]
    pool = unvisited if unvisited else options
    return max(pool, key=lambda stop: (stop.mile, stop.stalls, stop.name.lower()))


def pick_stops(
    origin: Waypoint,
    destination: Waypoint,
    max_range: float,
    candidates: list[Candidate],
    visited: set[str],
) -> list[Pick]:
    """Choose charging stops from origin to destination without exceeding range."""
    in_corridor = [
        stop
        for stop in candidates
        if origin.mile < stop.mile < destination.mile
    ]
    in_corridor.sort(key=lambda stop: (stop.mile, stop.name.lower()))

    picks: list[Pick] = []
    current_mile = origin.mile
    safety = 0
    while destination.mile - current_mile > max_range + 1e-9:
        options = reachable(in_corridor, current_mile, max_range)
        if not options:
            raise RouteError(
                f"No Supercharger is reachable from mile {format_mile(current_mile)} "
                f"within {format_mile(max_range)} miles, and the destination is still "
                f"{format_mile(destination.mile - current_mile)} miles away."
            )
        chosen = choose_stop(options, visited)
        picks.append(Pick(stop=chosen, is_new=normalize_name(chosen.name) not in visited))
        current_mile = chosen.mile
        safety += 1
        if safety > len(in_corridor) + 1:
            raise RouteError("Stop selection did not make progress. Check the route data.")
    return picks


def format_mile(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.1f}"


def build_plan(
    route_name: str,
    origin: Waypoint,
    destination: Waypoint,
    max_range: float,
    picks: list[Pick],
) -> str:
    lines = [
        "Supercharger Road Trip Picker",
        route_name,
        f"Maximum range between stops: {format_mile(max_range)} miles",
        "",
        f"Start:  {origin.name}  (mile {format_mile(origin.mile)})",
    ]
    last_mile = origin.mile
    new_count = 0
    for index, pick in enumerate(picks, start=1):
        tag = "NEW" if pick.is_new else "visited before"
        if pick.is_new:
            new_count += 1
        gap = pick.stop.mile - last_mile
        lines.append(
            f"Stop {index}: {pick.stop.name}  (mile {format_mile(pick.stop.mile)}, "
            f"{pick.stop.stalls} stalls, +{format_mile(gap)} mi)  [{tag}]"
        )
        last_mile = pick.stop.mile
    dest_gap = destination.mile - last_mile
    lines.append(
        f"End:    {destination.name}  (mile {format_mile(destination.mile)}, "
        f"+{format_mile(dest_gap)} mi)"
    )
    lines.append("")
    if picks:
        lines.append(
            f"{len(picks)} charging stop{'s' if len(picks) != 1 else ''}, "
            f"{new_count} new, {len(picks) - new_count} visited before."
        )
    else:
        lines.append("No charging stop needed; the destination is within range of the start.")
    lines.append("Unvisited Superchargers are preferred. Visited ones are used only when needed.")
    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Pick Supercharger stops along a route, preferring sites you have "
            "not used yet, without exceeding a maximum range."
        )
    )
    parser.add_argument("--route", required=True, type=Path, help="JSON route with candidates.")
    parser.add_argument(
        "--visited",
        type=Path,
        help="JSON list of Superchargers already visited.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        route_name, origin, destination, max_range, candidates = load_route(args.route)
        visited = load_visited(args.visited)
        picks = pick_stops(origin, destination, max_range, candidates, visited)
    except (OSError, json.JSONDecodeError, RouteError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(build_plan(route_name, origin, destination, max_range, picks))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
