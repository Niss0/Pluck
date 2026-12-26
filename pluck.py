"""Offline synthetic market demonstration."""
import argparse
import json
from decimal import Decimal
from fractions import Fraction
from math import ceil, floor
from pathlib import Path


def price_limits(reference, qty, budget, fee_percent, min_profit, min_return,
                 max_share=Decimal("0.2")):
    """Compute an independent per-unit bid ceiling, with whole-meso rounding."""
    if reference <= 0 or qty <= 0 or budget <= 0 or not 0 <= fee_percent < 100:
        raise ValueError("invalid price, quantity, budget or fee")
    resale = reference * 9 // 10
    net = floor(resale * (1 - Fraction(fee_percent) / 100))
    ceiling = min(net - ceil(Fraction(min_profit, qty)),
                  floor(net / (1 + Fraction(min_return))),
                  floor(budget * Fraction(max_share) / qty))
    return resale, net, max(0, ceiling)


def evaluate(snapshot, budget, fee_percent=Decimal(3), min_sales=5,
             max_age=15, max_share=Decimal("0.2"), min_return=Decimal("0.15"),
             *, min_profit=0, strict=False):
    if budget <= 0 or not 0 <= fee_percent < 100:
        raise ValueError("Use a positive budget and a fee from 0 to less than 100%.")
    sale_prices, seen_sales, recent = {}, set(), {}
    asks = {}
    if strict:
        for offer in snapshot["listings"]:
            if (offer["server"] == "Windia" and offer["unit_price"] > 0
                    and offer["qty"] > 0 and offer["age_minutes"] >= 0):
                asks.setdefault(offer["variant"], []).append(
                    (offer["unit_price"], offer["id"]))
    for sale in snapshot["sales"]:
        if (sale["server"] != "Windia" or sale["status"] != "verified"
                or not 0 <= sale["age_hours"] <= 48
                or sale["unit_price"] <= 0 or sale["id"] in seen_sales):
            continue
        seen_sales.add(sale["id"])
        sale_prices.setdefault(sale["variant"], []).append(sale["unit_price"])
        if sale["age_hours"] <= 12:
            recent.setdefault(sale["variant"], []).append(sale["unit_price"])

    candidates, outcomes, seen_listings = [], [], set()
    for listing in snapshot["listings"]:
        if listing["id"] in seen_listings:
            continue
        seen_listings.add(listing["id"])
        prices = sorted(sale_prices.get(listing["variant"], []))
        last12 = sorted(recent.get(listing["variant"], []))
        price, qty = listing["unit_price"], listing["qty"]
        spend = price * qty
        row = {**listing, "verified_sales": len(prices), "spend": spend}
        reason = None
        if listing["server"] != "Windia":
            reason = "Wrong world"
        elif not 0 <= listing["age_minutes"] <= max_age:
            reason = "Listing might be stale"
        elif listing["variant"] in snapshot["supply_risks"]:
            reason = "Upcoming supply change"
        elif len(prices) < min_sales:
            reason = "Not enough verified sales of this variant"
        elif strict and len(last12) < max(3, qty * 2):
            reason = "Too few recent trades for this quantity"
        elif price <= 0 or qty <= 0:
            reason = "Invalid price or quantity"
        elif spend > budget * max_share:
            reason = "Exceeds the exposure limit for one variant"
        else:
            resale = prices[ceil(len(prices) / 4) - 1]
            if strict:
                # Limit the exit by recent trades and the cheapest competing ask.
                rival = min((ask for ask, key in asks.get(listing["variant"], [])
                             if key != listing["id"]), default=resale)
                reference = min(resale, last12[ceil(len(last12) / 4) - 1], rival)
                resale, net_each, ceiling = price_limits(
                    reference, qty, budget, fee_percent, min_profit, min_return, max_share)
                row.update(recent_sales=len(last12), max_bid=ceiling)
            else:
                net_each = int(resale * (1 - fee_percent / 100))
            profit = (net_each - price) * qty
            row.update(resale=resale, net_profit=profit)
            if min_profit and profit < min_profit:
                reason = "Estimated net profit is too small"
            elif profit < spend * min_return:
                reason = "Estimated net margin is below the alert threshold"
        if reason:
            outcomes.append({**row, "status": reason})
        else:
            candidates.append(row)

    remaining, allocated = budget, {}
    for row in sorted(candidates, key=lambda item: (-item["net_profit"], item["age_minutes"])):
        variant, spend = row["variant"], row["spend"]
        if spend > remaining or spend + allocated.get(variant, 0) > budget * max_share:
            outcomes.append({**row, "status": "Not selected within shortlist exposure limits"})
            continue
        remaining -= spend
        allocated[variant] = allocated.get(variant, 0) + spend
        outcomes.append({**row, "status": "DEMO ALERT"})
    return sorted(outcomes, key=lambda item: (item["status"] != "DEMO ALERT", -item.get("net_profit", 0)))


def main():
    parser = argparse.ArgumentParser(description="Rank mock Windia Free Market listings.")
    parser.add_argument("--budget", type=int, default=5_000_000)
    parser.add_argument("--fee-percent", type=Decimal, default=Decimal(3))
    args = parser.parse_args()
    snapshot = json.loads(Path(__file__).with_name("mock_market.json").read_text())
    print("SYNTHETIC DATA ONLY | Windia | budget {:,} mesos".format(args.budget))
    for row in evaluate(snapshot, args.budget, args.fee_percent):
        print("{id}: {variant} | {status} | ask {unit_price:,} x {qty} | {verified_sales} verified sales".format(**row))
        if row["status"] == "DEMO ALERT":
            print("  Resale estimate {:,} each | net profit {:,} | {}m old | {}".format(
                row["resale"], row["net_profit"], row["age_minutes"], row["location"]))


if __name__ == "__main__":
    main()
