import csv
from pathlib import Path
from dataclasses import dataclass


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data" / "SanFrancisco"
stops_path = DATA_DIR / "stops.txt"

stops = {}

@dataclass
class Stop:
    stop_id: str
    name: str
    lat: float
    lon: float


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

if __name__ == "__main__":
    DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "SanFrancisco"
    stops = load_stops(DATA_DIR)
    print(len(stops), "stops loaded")


