#!/usr/bin/env python3
"""Tests for the Supercharger road trip picker."""

from __future__ import annotations

import unittest
from pathlib import Path

import picker


def stop(name: str, mile: float, stalls: int = 8) -> picker.Candidate:
    return picker.Candidate(name=name, mile=mile, stalls=stalls)


ORIGIN = picker.Waypoint("Start", 0)
DEST = picker.Waypoint("End", 400)


class PreferNewTests(unittest.TestCase):
    def test_prefers_unvisited_even_if_a_visited_stop_is_farther(self) -> None:
        candidates = [
            stop("Example: New Town", 80),
            stop("Example: Old Town", 120),
        ]
        dest = picker.Waypoint("End", 200)
        picks = picker.pick_stops(ORIGIN, dest, 150, candidates, {picker.normalize_name("Example: Old Town")})
        self.assertEqual(picks[0].stop.name, "Example: New Town")
        self.assertTrue(picks[0].is_new)
        self.assertEqual(len(picks), 1)

    def test_falls_back_to_visited_when_no_new_stop_is_in_range(self) -> None:
        candidates = [
            stop("Example: Only Option", 100),
            stop("Example: Later New", 250),
        ]
        visited = {picker.normalize_name("Example: Only Option")}
        dest = picker.Waypoint("End", 400)
        picks = picker.pick_stops(ORIGIN, dest, 150, candidates, visited)
        self.assertEqual(picks[0].stop.name, "Example: Only Option")
        self.assertFalse(picks[0].is_new)
        self.assertEqual(picks[1].stop.name, "Example: Later New")
        self.assertTrue(picks[1].is_new)

    def test_among_unvisited_picks_the_farthest_stop(self) -> None:
        candidates = [
            stop("Example: Near", 40, stalls=16),
            stop("Example: Far", 120, stalls=8),
        ]
        picks = picker.pick_stops(ORIGIN, picker.Waypoint("End", 200), 150, candidates, set())
        self.assertEqual(picks[0].stop.name, "Example: Far")

    def test_never_exceeds_maximum_range(self) -> None:
        candidates = [
            stop("Example: A", 90),
            stop("Example: B", 180),
            stop("Example: C", 270),
        ]
        dest = picker.Waypoint("End", 360)
        picks = picker.pick_stops(ORIGIN, dest, 100, candidates, set())
        miles = [0.0] + [pick.stop.mile for pick in picks] + [360.0]
        gaps = [miles[i + 1] - miles[i] for i in range(len(miles) - 1)]
        self.assertTrue(all(gap <= 100 + 1e-9 for gap in gaps), gaps)

    def test_destination_within_range_needs_no_stops(self) -> None:
        picks = picker.pick_stops(ORIGIN, picker.Waypoint("End", 80), 100, [stop("Example: A", 40)], set())
        self.assertEqual(picks, [])

    def test_impossible_gap_raises_a_clear_error(self) -> None:
        with self.assertRaises(picker.RouteError) as ctx:
            picker.pick_stops(ORIGIN, DEST, 80, [stop("Example: Too Far", 200)], set())
        self.assertIn("No Supercharger is reachable", str(ctx.exception))

    def test_plan_marks_new_and_visited_stops(self) -> None:
        picks = [
            picker.Pick(stop=stop("Example: New", 100), is_new=True),
            picker.Pick(stop=stop("Example: Old", 200, 12), is_new=False),
        ]
        plan = picker.build_plan("Example route", ORIGIN, picker.Waypoint("End", 280), 120, picks)
        self.assertIn("[NEW]", plan)
        self.assertIn("[visited before]", plan)
        self.assertIn("2 charging stops, 1 new, 1 visited before.", plan)


class DemoSmokeTest(unittest.TestCase):
    def test_example_command_exits_zero(self) -> None:
        root = Path(__file__).resolve().parent
        code = picker.main(
            [
                "--route",
                str(root / "examples" / "route.json"),
                "--visited",
                str(root / "examples" / "visited.json"),
            ]
        )
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
