import csv
import math
from datetime import date
from pathlib import Path
from dataclasses import dataclass
from collections import defaultdict

WALK_RADIUS_M = 200     # NEW: max walking distance between two stops
WALK_SPEED_MS = 1.2     # NEW: walking speed in meters per second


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

@dataclass
class Connection:
    from_stop: str
    to_stop: str
    departure: int
    arrival: int
    trip_id: str          # "WALK" for a walking hop

@dataclass
class Calendar:
    service_id: str
    days: list[bool]      # index 0 = Monday ... 6 = Sunday
    start: str            # "YYYYMMDD"
    end: str              # "YYYYMMDD"

@dataclass
class Leg:
    trip_id: str
    from_stop: str
    to_stop: str
    departure: int
    arrival: int


# ---------- loading ----------

def load_stops(folder: Path) -> dict[str, Stop]:
    stops = {}

    with open(folder / "stops.txt", "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            # some feeds have stops without coordinates; skip them
            if not row["stop_lat"] or not row["stop_lon"]:
                continue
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


def format_time(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    return f"{h:02d}:{m:02d}"


def load_stop_times(folder: Path) -> dict[str, list[StopTime]]:
    stop_times = defaultdict(list)

    with open(folder / "stop_times.txt", "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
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

    # the file isn't guaranteed to be ordered, so sort each trip by sequence
    for trip_id in stop_times:
        stop_times[trip_id].sort(key=lambda st: st.sequence)

    return stop_times


def load_calendar(folder: Path) -> dict[str, Calendar]:
    calendars = {}
    path = folder / "calendar.txt"
    if not path.exists():          # calendar.txt is optional in GTFS
        return calendars

    day_names = ["monday", "tuesday", "wednesday", "thursday",
                 "friday", "saturday", "sunday"]

    with open(path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        for row in reader:
            calendars[row["service_id"]] = Calendar(
                service_id=row["service_id"],
                days=[row[d] == "1" for d in day_names],
                start=row["start_date"],
                end=row["end_date"],
            )
    return calendars


def load_calendar_dates(folder: Path) -> dict[str, list[tuple[str, int]]]:
    # date -> list of (service_id, exception_type); 1 = added, 2 = removed
    exceptions = defaultdict(list)
    path = folder / "calendar_dates.txt"
    if not path.exists():          # also optional
        return exceptions

    with open(path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        for row in reader:
            exceptions[row["date"]].append(
                (row["service_id"], int(row["exception_type"]))
            )
    return exceptions


# ---------- day filtering ----------

def active_services(calendars: dict[str, Calendar],
                    exceptions: dict[str, list[tuple[str, int]]],
                    day: date) -> set[str]:
    day_str = day.strftime("%Y%m%d")
    active = set()

    # 1. regular weekly schedule, inside its valid date range
    for cal in calendars.values():
        if cal.start <= day_str <= cal.end and cal.days[day.weekday()]:
            active.add(cal.service_id)

    # 2. one-off changes for this exact date (holidays, extra service)
    for service_id, kind in exceptions.get(day_str, []):
        if kind == 1:
            active.add(service_id)
        else:
            active.discard(service_id)

    return active


def filter_stop_times(stop_times: dict[str, list[StopTime]],
                      trips: dict[str, Trip],
                      active: set[str]) -> dict[str, list[StopTime]]:
    # keep only trips whose service runs on the chosen day
    return {
        trip_id: sts
        for trip_id, sts in stop_times.items()
        if trip_id in trips and trips[trip_id].service_id in active
    }


# ---------- footpaths (NEW) ----------

def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    # distance in meters between two points on the Earth's surface
    R = 6371000  # Earth radius in meters
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def build_footpaths(stops: dict[str, Stop],
                    max_dist: float = WALK_RADIUS_M,
                    speed: float = WALK_SPEED_MS) -> dict[str, list[tuple[str, int]]]:
    # stop_id -> list of (neighbor_stop_id, walking seconds)
    footpaths = defaultdict(list)
    items = list(stops.values())

    # cheap pre-check: if two stops differ by more than this many degrees
    # in lat or lon, they are certainly too far apart, so skip haversine
    deg_limit = max_dist / 111_000 * 2

    for i in range(len(items)):
        a = items[i]
        for j in range(i + 1, len(items)):
            b = items[j]
            if abs(a.lat - b.lat) > deg_limit or abs(a.lon - b.lon) > deg_limit:
                continue
            d = haversine(a.lat, a.lon, b.lat, b.lon)
            if d <= max_dist:
                secs = max(1, round(d / speed))
                footpaths[a.stop_id].append((b.stop_id, secs))   # walking works
                footpaths[b.stop_id].append((a.stop_id, secs))   # both directions
    return footpaths


# ---------- algorithm ----------

def build_connections(stop_times: dict[str, list[StopTime]]) -> list[Connection]:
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


def csa(connections, footpaths, start_stop, goal_stop, start_time):   # NEW: footpaths
    earliest = {start_stop: start_time}
    came_from = {}

    # NEW: from the start stop you can already walk to nearby stops
    for neighbor, walk in footpaths.get(start_stop, []):
        t = start_time + walk
        if neighbor not in earliest or t < earliest[neighbor]:
            earliest[neighbor] = t
            came_from[neighbor] = Connection(start_stop, neighbor, start_time, t, "WALK")

    for c in connections:
        if c.from_stop in earliest and earliest[c.from_stop] <= c.departure:
            if c.to_stop not in earliest or c.arrival < earliest[c.to_stop]:
                earliest[c.to_stop] = c.arrival
                came_from[c.to_stop] = c

                # NEW: after getting off here, you can walk to nearby stops
                for neighbor, walk in footpaths.get(c.to_stop, []):
                    t = c.arrival + walk
                    if neighbor not in earliest or t < earliest[neighbor]:
                        earliest[neighbor] = t
                        came_from[neighbor] = Connection(
                            c.to_stop, neighbor, c.arrival, t, "WALK")

    path = []
    stop = goal_stop
    while stop in came_from:
        c = came_from[stop]
        path.append(c)
        stop = c.from_stop

    path.reverse()
    return earliest.get(goal_stop), path


def group_legs(path: list[Connection]) -> list[Leg]:
    # consecutive hops on the same trip are one ride; a new trip_id = a transfer
    legs = []
    for c in path:
        if legs and legs[-1].trip_id == c.trip_id:
            legs[-1].to_stop = c.to_stop
            legs[-1].arrival = c.arrival
        else:
            legs.append(Leg(c.trip_id, c.from_stop, c.to_stop, c.departure, c.arrival))
    return legs


# ---------- user interface ----------

def name_of(stops: dict[str, Stop], stop_id: str) -> str:
    # fall back to the ID if the stop isn't in our dict
    return stops[stop_id].name if stop_id in stops else stop_id


def find_stops(stops: dict[str, Stop], text: str) -> list[Stop]:
    text = text.lower()
    return [s for s in stops.values() if text in s.name.lower()]


def choose_stop(stops: dict[str, Stop], label: str) -> str:
    while True:
        text = input(f"{label} (type part of the name): ")
        matches = find_stops(stops, text)

        if not matches:
            print("No stops found, try again.")
            continue

        matches = matches[:15]  # don't flood the screen
        for i, s in enumerate(matches):
            print(f"  {i}: {s.name}  [{s.stop_id}]")

        pick = input("Type a number to choose, or just press Enter to search again: ")
        if pick.isdigit() and int(pick) < len(matches):
            return matches[int(pick)].stop_id


def ask_date() -> date:
    while True:
        text = input("Date (YYYY-MM-DD, Enter for today): ").strip()
        if not text:
            return date.today()
        try:
            return date.fromisoformat(text)
        except ValueError:
            print("Wrong format, example: 2026-12-30")


if __name__ == "__main__":
    DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "SanFrancisco"

    stops = load_stops(DATA_DIR)
    print(len(stops), "stops loaded")

    footpaths = build_footpaths(stops)   # NEW
    print(sum(len(v) for v in footpaths.values()) // 2, "walking links built")

    trips = load_trips(DATA_DIR)
    print(len(trips), "trips loaded")

    all_stop_times = load_stop_times(DATA_DIR)
    print(len(all_stop_times), "trips with stop times")

    calendars = load_calendar(DATA_DIR)
    exceptions = load_calendar_dates(DATA_DIR)

    day = ask_date()
    active = active_services(calendars, exceptions, day)

    if active:
        stop_times = filter_stop_times(all_stop_times, trips, active)
        print(f"{len(stop_times)} trips run on {day} ({day.strftime('%A')})")
    else:
        print(f"No service found for {day} (outside the feed's dates?). Using ALL trips.")
        stop_times = all_stop_times

    connections = build_connections(stop_times)
    print(len(connections), "connections built")

    start_stop = choose_stop(stops, "Start")
    goal_stop = choose_stop(stops, "Goal")
    start_time = parse_time(input("Start time (HH:MM:SS): "))

    arrival, path = csa(connections, footpaths, start_stop, goal_stop, start_time)

    if arrival is None:
        print("No route found")
    else:
        legs = group_legs(path)
        rides = [l for l in legs if l.trip_id != "WALK"]
        print(f"\nArrive at {name_of(stops, goal_stop)} at {format_time(arrival)}")
        print(f"{len(rides)} ride(s), {max(len(rides) - 1, 0)} transfer(s):\n")
        for i, leg in enumerate(legs, start=1):
            if leg.trip_id == "WALK":
                mins = max(1, round((leg.arrival - leg.departure) / 60))
                print(f"{i}. Walk {mins} min")
                print(f"     from {name_of(stops, leg.from_stop)}")
                print(f"     to   {name_of(stops, leg.to_stop)}")
            else:
                route = trips[leg.trip_id].route_id
                print(f"{i}. Take route {route} (trip {leg.trip_id})")
                print(f"     from {name_of(stops, leg.from_stop)} at {format_time(leg.departure)}")
                print(f"     to   {name_of(stops, leg.to_stop)} at {format_time(leg.arrival)}")