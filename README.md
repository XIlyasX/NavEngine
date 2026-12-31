# Transit Engine

A command-line transit router in Python. It reads a GTFS feed and answers: "I'm at stop A at 08:00 on this date. What's the earliest I can reach stop B, and which buses do I take?"

Built as a first project to practice data structures and algorithms on real data.

## Features

- Loads GTFS files (stops, trips, stop_times, calendar)
- Filters trips by service day (weekday/Saturday/Sunday)
- Earliest-arrival routing with the Connection Scan Algorithm (CSA)
- Walking transfers between stops within 200 m (haversine distance)
- Route output grouped into rides and walks
- Stop search by name

## Run

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
python src/gtfs/loader.py
```

Put a GTFS feed in `data/<feed>/`, set `DATA_DIR` in the main block, then enter a date, start and goal stops, and a start time.

## How it works

```
GTFS files -> loaders -> day filter -> connections (sorted by departure) -> CSA + footpaths -> route legs
```

A **connection** is one bus hop: `(from_stop, to_stop, departure, arrival, trip_id)`. Times are stored as seconds since midnight, since GTFS allows times past 24:00.

## Limitations

- Optimises arrival time only, not number of transfers
- May walk ahead and re-board the same trip
- Walking is a straight line and doesn't chain
- Overnight trips from the previous day are not included

## Future work

RAPTOR, Dijkstra comparison, tests, API, map GUI

## Credits

I wrote the loaders, time parsing, connection builder and core CSA loop. The day filter, footpaths, leg grouping and interface were written with help from Claude (AI assistant).
