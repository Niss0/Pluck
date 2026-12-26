"""On-demand Windia alerts from local snapshots. No network or game access."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
from math import ceil
from pathlib import Path
import sys
import time

from pluck import evaluate


def load_market(path, now):
    data = json.loads(path.read_text(encoding="utf-8"))
    captured = datetime.fromisoformat(data["captured_at"].replace("Z", "+00:00"))
    if not captured.tzinfo:
        raise ValueError("captured_at needs a UTC offset")
    elapsed = (now - captured).total_seconds()
    if not 0 <= elapsed <= 120:
        raise ValueError("snapshot is stale or dated in the future")
    if not isinstance(data["supply_risks"], list):
        raise ValueError("supply_risks must be a list")
    for key, age, unit in (("sales", "age_hours", 3600), ("listings", "age_minutes", 60)):
        ids = set()
        for row in data[key]:
            if row["server"] != "Windia":
                continue
            if not all(isinstance(row[k], str) and row[k].strip()
                       for k in ("id", "variant", "status" if key == "sales" else "location")):
                raise ValueError("missing market metadata")
            if row["id"] in ids:
                raise ValueError("duplicate Windia ID")
            ids.add(row["id"])
            for field in (("unit_price", "qty") if key == "listings" else ("unit_price",)):
                if type(row[field]) is not int or row[field] <= 0:
                    raise ValueError("invalid quantity or price")
            if type(row[age]) not in (float, int) or not 0 <= row[age] < float("inf"):
                raise ValueError("invalid age")
            row[age] += elapsed / unit
        data[key] = [r for r in data[key] if r["server"] == "Windia"]
    return data


def demo_market():
    data = json.loads(Path(__file__).with_name("mock_market.json").read_text())
    data["listings"] = [deepcopy(data["listings"][0])]
    data["listings"][0].update(unit_price=220_000, age_minutes=1)
    data["sales"].extend(dict(data["sales"][1], id=f"sample-{i}", age_hours=i+1)
                         for i in range(2))
    return data


def profit_floor(budget, percent=Decimal(5)):
    if budget <= 0 or not percent.is_finite() or percent <= 0:
        raise ValueError("use positive budget and profit percentage")
    return ceil(budget * percent / 100)


def scan(data, seen, budget, fee=Decimal(3), percent=Decimal(5), roi=Decimal(25)):
    rows = evaluate(data, budget, fee, min_sales=8, max_age=5, min_profit=profit_floor(budget, percent),
                    min_return=roi / 100, strict=True)
    alerts = []
    for r in rows:
        if r["status"] != "DEMO ALERT":
            continue
        key = (r["variant"], r["id"])
        if key in seen and r["unit_price"] >= seen[key]:
            continue
        seen[key] = r["unit_price"]
        alerts.append(r)
    return alerts


def notify(row, label, sound):
    roi = 100 * row["net_profit"] / row["spend"]
    message = (
        f'{label} | {row["variant"]} | {row["location"]} | {row["age_minutes"]:.1f}m old | '
        f'  Buy {row["qty"]} x {row["unit_price"]:,} = {row["spend"]:,} | '
        f'stressed resale {row["resale"]:,} each | estimated net +{row["net_profit"]:,} '
        f'({roi:.1f}%) | verified trades {row["recent_sales"]}/12h, {row["verified_sales"]}/48h')
    print("".join(c if c.isprintable() else " " for c in message), flush=True)
    if sound:
        if sys.platform == "win32":
            import winsound
            try:
                winsound.MessageBeep()
                return
            except RuntimeError:
                pass
        print("\a", end="", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--demo", action="store_true")
    source.add_argument("--file", type=Path)
    funds = parser.add_mutually_exclusive_group()
    funds.add_argument("--budget", type=int)
    funds.add_argument("--budget-file", type=Path, help="read integer balance every scan")
    parser.add_argument("--profit-pct", type=Decimal, default=Decimal(5))
    parser.add_argument("--min-roi", type=Decimal, default=Decimal(25))
    parser.add_argument("--fee-percent", type=Decimal, default=Decimal(3))
    parser.add_argument("--interval", type=int, default=60)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--quiet", action="store_true", help="disable alert sound")
    try:
        args = parser.parse_args()
    except InvalidOperation:
        parser.error("use numeric percentages")
    if args.demo and args.budget is None:
        args.budget = 5_000_000
    if args.budget_file is None and (args.budget is None or args.budget <= 0):
        parser.error("provide a positive --budget or --budget-file")
    if args.interval < 1 or not args.profit_pct.is_finite() or args.profit_pct <= 0:
        parser.error("provide positive --profit-pct and --interval")
    if (not args.fee_percent.is_finite() or not 0 <= args.fee_percent < 100
            or not args.min_roi.is_finite() or args.min_roi <= 0):
        parser.error("use a positive ROI and a fee in [0, 100)")
    label = "SYNTHETIC DEMO" if args.demo else "LOCAL FILE"
    print(f"{label} | Windia | offline | Ctrl+C to stop", flush=True)
    seen = {}
    while True:
        try:
            budget = (int(args.budget_file.read_text(encoding="utf-8-sig").strip())
                      if args.budget_file else args.budget)
            floor = profit_floor(budget, args.profit_pct)
            data = demo_market() if args.demo else load_market(args.file, datetime.now(timezone.utc))
            alerts = scan(data, seen, budget, args.fee_percent, args.profit_pct, args.min_roi)
            print(time.strftime("%H:%M:%S"), f"| minimum net {floor:,} | {len(alerts)} new alerts", flush=True)
            for row in alerts:
                notify(row, label, not args.quiet)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError) as err:
            print(f"Scan skipped: {err}", file=sys.stderr, flush=True)
            if args.once:
                return 1
        if args.once:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("Stopped.")
