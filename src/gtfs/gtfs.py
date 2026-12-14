import csv
from pathlib import Path
from dataclasses import dataclass


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "SanFrancisco"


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


if __name__ == "__main__":
    DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "SanFrancisco"
    
    stops = load_stops(DATA_DIR)
    print(len(stops), "stops loaded")

    trips = load_trips(DATA_DIR)
    print(len(trips), "trips loaded")
