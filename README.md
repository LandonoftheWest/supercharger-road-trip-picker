# Supercharger Road Trip Picker

Given a route as an ordered list of candidate Tesla Supercharger stops, and a list of Superchargers you have already visited, this tool picks charging stops that stay within a maximum range and prefers sites you have not used yet. Visited sites are used only when no new one is reachable. The printed plan marks which stops are new.

Built with Grok Bot.

Use it to add variety on a drive by steering toward Superchargers you have not stopped at before, without planning a gap you cannot cover. Site lists can come from Tesla's Find Us map at [tesla.com/findus](https://www.tesla.com/findus) or from [Tesla Supercharger voting](https://www.tesla.com/supercharger-voting).

## What it does

- Reads a route: origin, destination, maximum range between stops, and candidate Superchargers (name, mile marker along the route, stall count).
- Reads a list of Superchargers already visited.
- Builds a charging plan that never exceeds the maximum range.
- Prefers unvisited stops for variety, and falls back to a visited stop only when needed.
- Marks each stop as `NEW` or `visited before`.

The files in `examples/` are **example data** for a demo. They are not a live listing from Tesla's map.

## How it works

From your current position, the tool looks at every candidate Supercharger still ahead of you and within range:

1. If the destination is already within range, you are done.
2. If any reachable stop is new, it picks the farthest unvisited one so the trip still makes progress.
3. If every reachable stop has been visited, it falls back to the farthest visited one.
4. If two stops share a mile marker, it prefers the one with more stalls.

If a gap is too long for the given range and candidates, it stops with a clear error instead of planning a route you cannot finish.

## How to run it

Python 3.10 or later. Standard library only; no packages to install.

```bash
python3 picker.py \
  --route examples/route.json \
  --visited examples/visited.json
```

`--visited` is optional (defaults to none visited). Run the tests:

```bash
python3 tests.py
```

## Example output

The command above prints this plan from the example files (sample data, not a live Tesla map listing):

```
Supercharger Road Trip Picker
Example: Front Range to Four Corners
Maximum range between stops: 150 miles

Start:  Example start: Denver, CO  (mile 0)
Stop 1: Example: Vail, CO  (mile 100, 8 stalls, +100 mi)  [NEW]
Stop 2: Example: Rifle, CO  (mile 200, 8 stalls, +100 mi)  [NEW]
Stop 3: Example: Montrose, CO  (mile 310, 8 stalls, +110 mi)  [NEW]
End:    Example end: Farmington, NM  (mile 390, +80 mi)

3 charging stops, 3 new, 0 visited before.
Unvisited Superchargers are preferred. Visited ones are used only when needed.
```

In this example, Silverthorne, Glenwood Springs, and Grand Junction are marked as already visited, so the picker skips them when a new stop is in range (Vail instead of Silverthorne, Rifle instead of Glenwood Springs, Montrose instead of Grand Junction).

## License

MIT
