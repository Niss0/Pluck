"""Optional Windia price history. Requires an approved Cozy Markets key."""
import argparse
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

CREDIT = "Prices from Cozy Markets | https://cozy.markets"
PATH = "/trade-api/dev/v1/usual-prices?world=windia"


def timestamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timestamp missing offset")
    return int(dt.timestamp())


def setup(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS history (
          item INTEGER, stamp INTEGER, name TEXT, price INTEGER, basis TEXT,
          window TEXT, samples INTEGER, PRIMARY KEY(item, stamp));
        CREATE TABLE IF NOT EXISTS cache (id INTEGER PRIMARY KEY, due INTEGER, etag TEXT);
    """)


def request(key, etag):
    headers = {"Authorization": "Bearer " + key,
               "User-Agent": "Pluck/1 (+https://github.com/Niss0/Pluck)"}
    if etag:
        headers["If-None-Match"] = etag
    conn = http.client.HTTPSConnection("cozy.markets", timeout=15)
    try:
        conn.request("GET", PATH, headers=headers)
        response = conn.getresponse()
        body = response.read(8_000_001) if response.status == 200 else b""
        if len(body) > 8_000_000:
            raise ValueError("unexpected response size")
        return response.status, response.getheader("ETag"), body
    finally:
        conn.close()


def refresh(db, key, now, fetch=request):
    cache = db.execute("SELECT due,etag FROM cache WHERE id=1").fetchone()
    if cache and now < cache[0]:
        return "Cached. No request needed."
    if not key:
        raise ValueError("An approved COZY_API_KEY is required for --sync.")
    status, tag, body = fetch(key, cache[1] if cache else None)
    if status == 429:
        with db:
            db.execute("INSERT OR REPLACE INTO cache VALUES(1,?,?)",
                       (now + 21600, cache[1] if cache else None))
        raise ValueError("Rate limited. Paused for six hours.")
    if status == 304 and cache:
        with db:
            db.execute("UPDATE cache SET due=? WHERE id=1", (now + 21600,))
        return "Unchanged."
    if status != 200:
        raise ValueError(f"Cozy HTTP {status}. Stopped. Check key and provider limits.")
    data = json.loads(body)
    stamp = timestamp(data["updated_at"])
    if data["world"].lower() != "windia" or stamp > now or not data["items"]:
        raise ValueError("wrong world, future timestamp or empty data")
    due = timestamp(data["next_update_at"]) if data.get("next_update_at") else stamp + 21600
    rows = []
    for item in data["items"]:
        if not item or item.get("basis") not in ("sold", "listed") or not item.get("usual"):
            continue
        price = int(item["usual"])
        count = int(item.get("sales" if item["basis"] == "sold" else "listings", 0))
        if price > 0 and count >= 0 and int(item["item_id"]) > 0:
            rows.append((int(item["item_id"]), stamp, item["name"], price,
                         item["basis"], item.get("window") or "", count))
    if not rows:
        raise ValueError("no usable prices")
    with db:
        db.executemany("INSERT OR IGNORE INTO history VALUES(?,?,?,?,?,?,?)", rows)
        db.execute("INSERT OR REPLACE INTO cache VALUES(1,?,?)", (max(now+300, due), tag))
    return f"Read {len(rows)} reference prices as of {data['updated_at']}."


def history(db, name):
    return db.execute("""SELECT datetime(stamp,'unixepoch'), item, name, price, basis, window, samples
                         FROM history WHERE instr(lower(name), lower(?)) > 0
                         ORDER BY stamp DESC, item LIMIT 120""", (name,))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sync", action="store_true", help="fetch one snapshot if due")
    parser.add_argument("--item", help="search saved history by name")
    args = parser.parse_args()
    if not args.sync and not args.item:
        parser.error("choose --item or --sync")
    print(CREDIT, "| Windia | historical reference only")
    folder = Path(__file__).resolve().parent / "data"
    folder.mkdir(exist_ok=True)
    db = sqlite3.connect(folder / "windia.sqlite3")
    try:
        setup(db)
        if args.sync:
            print(refresh(db, os.getenv("COZY_API_KEY"), int(time.time())))
        if args.item:
            print("UTC | Cozy ID | item | usual mesos | basis | window | samples")
            for row in history(db, args.item):
                print(" | ".join(str(x) for x in row if x is not None).replace("\x1b", ""))
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, http.client.HTTPException, sqlite3.Error, ValueError, KeyError,
            TypeError, AttributeError, OverflowError) as error:
        print("History unavailable:", error, file=sys.stderr)
        sys.exit(1)
