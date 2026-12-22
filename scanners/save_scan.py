"""Save scan results into a database.

Reads every data/scan-*.json file and stores it in data/cloudshadow.db.
Safe to run again: a scan that is already saved is replaced, not doubled.
"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

DATA = Path("data")
DB_FILE = DATA / "cloudshadow.db"

TABLES = """
CREATE TABLE IF NOT EXISTS results (
    scan_date        TEXT NOT NULL,
    service          TEXT NOT NULL,
    final_host       TEXT,
    front_provider   TEXT NOT NULL,
    front_confidence TEXT NOT NULL,
    back_provider    TEXT NOT NULL,
    back_confidence  TEXT NOT NULL,
    PRIMARY KEY (scan_date, service)
);
CREATE TABLE IF NOT EXISTS clues (
    scan_date TEXT NOT NULL,
    service   TEXT NOT NULL,
    role      TEXT NOT NULL,
    provider  TEXT NOT NULL,
    points    INTEGER NOT NULL,
    seen      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS gaps (
    scan_date TEXT NOT NULL,
    service   TEXT NOT NULL,
    problem   TEXT NOT NULL
);
"""


def save(db, scan):
    """Store one scan. Old rows for the same date are removed first."""
    day = scan["date"]
    for table in ("results", "clues", "gaps"):
        db.execute(f"DELETE FROM {table} WHERE scan_date = ?", (day,))
    for service, r in scan["services"].items():
        front, back = r["front_door"], r["backend"]
        db.execute("INSERT INTO results VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (day, service, r["final_host"],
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


def main():
    # history/ holds the weekly scans. If both folders have the same date,
    # the history one is loaded last, so it wins.
    found = [*DATA.glob("scan-*.json"), *Path("history").glob("scan-*.json")]
    files = sorted(found, key=lambda file: file.name)
    if not files:
        print("No scan files found. Run python scanners\\scan.py first.")
        return
    with closing(sqlite3.connect(DB_FILE)) as db:
        db.executescript(TABLES)
        with db:  # save everything, or nothing if there is an error
            for file in files:
                save(db, json.loads(file.read_text()))
                print(f"Saved {file.name}")
        for table in ("results", "clues", "gaps"):
            count = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"  {table}: {count} rows")
        show(db, "FRONT DOOR, newest scan", "front_provider")
        show(db, "BACKEND, newest scan", "back_provider")


if __name__ == "__main__":
    main()