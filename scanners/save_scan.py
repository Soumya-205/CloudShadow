"""Save scan results into a database.

Reads every scan file in data/ and history/ and stores it in data/cloudshadow.db.
The database is rebuilt from those files every time, so it is safe to run again.
Sectors (Banks, Airlines...) come from services.csv.
"""
import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path

DATA = Path("data")
DB_FILE = DATA / "cloudshadow.db"

TABLES = """
DROP TABLE IF EXISTS results;
DROP TABLE IF EXISTS clues;
DROP TABLE IF EXISTS gaps;
CREATE TABLE results (
    scan_date        TEXT NOT NULL,
    service          TEXT NOT NULL,
    sector           TEXT NOT NULL,
    final_host       TEXT,
    front_provider   TEXT NOT NULL,
    front_confidence TEXT NOT NULL,
    back_provider    TEXT NOT NULL,
    back_confidence  TEXT NOT NULL,
    PRIMARY KEY (scan_date, service)
);
CREATE TABLE clues (
    scan_date TEXT NOT NULL,
    service   TEXT NOT NULL,
    role      TEXT NOT NULL,
    provider  TEXT NOT NULL,
    points    INTEGER NOT NULL,
    seen      TEXT NOT NULL
);
CREATE TABLE gaps (
    scan_date TEXT NOT NULL,
    service   TEXT NOT NULL,
    problem   TEXT NOT NULL
);
"""


def save(db, scan, sectors):
    """Store one scan. If the same date was already loaded, this one replaces it."""
    day = scan["date"]
    for table in ("results", "clues", "gaps"):
        db.execute(f"DELETE FROM {table} WHERE scan_date = ?", (day,))
    for service, r in scan["services"].items():
        front, back = r["front_door"], r["backend"]
        db.execute("INSERT INTO results VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   (day, service, sectors.get(service, "Other"), r["final_host"],
                    front["provider"], front["confidence"],
                    back["provider"], back["confidence"]))
        for c in r["clues"]:
            db.execute("INSERT INTO clues VALUES (?, ?, ?, ?, ?, ?)",
                       (day, service, c["role"], c["provider"], c["points"], c["seen"]))
        for problem in r["gaps"]:
            db.execute("INSERT INTO gaps VALUES (?, ?, ?)", (day, service, problem))


def show(db, title, column):
    """Count services per provider in the newest scan."""
    print(f"\n{title}")
    rows = db.execute(f"""
        SELECT {column}, COUNT(*), GROUP_CONCAT(service, ', ')
        FROM results
        WHERE scan_date = (SELECT MAX(scan_date) FROM results)
        GROUP BY {column}
        ORDER BY COUNT(*) DESC, {column}
    """)
    for provider, count, services in rows:
        print(f"  {provider:<16}{count}  {services}")


def show_sectors(db, title, column):
    """For each sector, count how many services use each provider."""
    print(f"\n{title}")
    rows = db.execute(f"""
        SELECT sector, {column}, COUNT(*)
        FROM results
        WHERE scan_date = (SELECT MAX(scan_date) FROM results)
        GROUP BY sector, {column}
        ORDER BY sector, COUNT(*) DESC, {column}
    """)
    by_sector = {}
    for sector, provider, count in rows:
        by_sector.setdefault(sector, []).append((provider, count))
    for sector, providers in by_sector.items():
        total = sum(count for _, count in providers)
        parts = ", ".join(f"{provider} {count}" for provider, count in providers)
        print(f"  {sector:<12}{total:>2} services: {parts}")


def main():
    # history/ holds the weekly scans. If both folders have the same date,
    # the history one is loaded last, so it wins.
    found = [*DATA.glob("scan-*.json"), *Path("history").glob("scan-*.json")]
    files = sorted(found, key=lambda file: file.name)
    if not files:
        print("No scan files found. Run python scanners\\scan.py first.")
        return
    with open("services.csv", encoding="utf-8-sig", newline="") as file:
        sectors = {row["name"]: row["sector"] for row in csv.DictReader(file)}
    DATA.mkdir(exist_ok=True)
    with closing(sqlite3.connect(DB_FILE)) as db:
        db.executescript(TABLES)
        with db:  # save everything, or nothing if there is an error
            for file in files:
                save(db, json.loads(file.read_text()), sectors)
                print(f"Saved {file}")
        for table in ("results", "clues", "gaps"):
            count = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"  {table}: {count} rows")
        show(db, "FRONT DOOR, newest scan", "front_provider")
        show(db, "BACKEND, newest scan", "back_provider")
        show_sectors(db, "FRONT DOOR BY SECTOR", "front_provider")
        show_sectors(db, "BACKEND BY SECTOR", "back_provider")


if __name__ == "__main__":
    main()