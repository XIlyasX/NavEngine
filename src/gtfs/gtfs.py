import csv
from pathlib import Path
from dataclasses import dataclass
from collections import defaultdict


@dataclass
class Stop:
    stop_id: str
    name: str
    lat: float
    lon: float

@dataclass
class Trip:
    trip_id: str
    route_id: str
    service_id: str

@dataclass
class StopTime:
    stop_id: str
    arrival: int
    departure: int
    sequence: int

@dataclass  # NEW
class Connection:
    from_stop: str
    to_stop: str
    departure: int
    arrival: int
    trip_id: str


def load_stops(folder: Path) -> dict[str, Stop]:
    stops = {}

    with open(folder / "stops.txt", "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            stops[row["stop_id"]] = Stop(
                stop_id=row["stop_id"],
                name=row["stop_name"],
                lat=float(row["stop_lat"]),
                lon=float(row["stop_lon"])
            )
    return stops

def load_trips(folder: Path) -> dict[str, Trip]:
    trips = {}

    with open(folder / "trips.txt", "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            trips[row["trip_id"]] = Trip(
                trip_id=row["trip_id"],
                route_id=row["route_id"],
                service_id=row["service_id"]
            )
    return trips


def parse_time(t: str) -> int:
    hr, mn, sc = t.split(":")
    return int(hr) * 3600 + int(mn) * 60 + int(sc)


def load_stop_times(folder: Path) -> dict[str, list[StopTime]]:
    stop_times = defaultdict(list)

    with open(folder / "stop_times.txt", "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:  # NEW
            # If one time is blank, use the other. If both are blank, skip the row.
            arr = row["arrival_time"] or row["departure_time"]
            dep = row["departure_time"] or row["arrival_time"]
            if not arr:
                continue

            stop_times[row["trip_id"]].append(StopTime(
                stop_id=row["stop_id"],
                arrival=parse_time(arr),
                departure=parse_time(dep),
                sequence=int(row["stop_sequence"]),
            ))

    # NEW: the file isn't guaranteed to be ordered, so sort each trip by sequence
    for trip_id in stop_times:
        stop_times[trip_id].sort(key=lambda st: st.sequence)

    return stop_times


def build_connections(stop_times: dict[str, list[StopTime]]) -> list[Connection]:  # NEW
    connections = []
    for trip_id, sts in stop_times.items():
        # pair each stop with the next one on the same trip
        for a, b in zip(sts, sts[1:]):
            connections.append(Connection(
                from_stop=a.stop_id,
                to_stop=b.stop_id,
                departure=a.departure,
                arrival=b.arrival,
                trip_id=trip_id,
            ))
    connections.sort(key=lambda c: c.departure)
    return connections


if __name__ == "__main__":
    DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "tiny_gtfs"

    stops = load_stops(DATA_DIR)
    print(len(stops), "stops loaded")

    trips = load_trips(DATA_DIR)
    print(len(trips), "trips loaded")

    stop_times = load_stop_times(DATA_DIR)  # NEW
    print(len(stop_times), "trips with stop times")

    connections = build_connections(stop_times)  # NEW
    print(len(connections), "connections built")

    # sanity check: print one trip's stops and the first few connections
    first_trip = next(iter(stop_times))
    for st in stop_times[first_trip][:5]:
        assert st.stop_id in stops
        print(st)
    print(connections[:3])