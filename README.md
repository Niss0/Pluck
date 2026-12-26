# Pluck

Pluck is an explainable Free Market deal-finder for MapleStory Classic. Pluck analyzes existing Windia market data from local files or synthetic examples. It never scans shops, captures the screen or interacts with the game. An optional Cozy Markets client collects reference history separately. It compares fresh listings against recent verified sales of the exact same variant, estimates net proceeds, and explains why each opportunity was accepted or rejected. The bundled prices, item names, and shop locations are synthetic, not trading advice.

## Analyze existing data on demand

Requires Python 3.10+ with no extra packages. On Windows use py in place of python if needed.

    python watch.py --demo --once
    python watch.py --demo --budget 5000000
    python watch.py --file data/market.json --budget-file data/balance.txt

The demo repeats the same fictional snapshot. Stop with Ctrl+C. Local mode rereads both files every 60 seconds. Enter the balance manually as a positive integer in balance.txt. No game or live listing feed is connected. A qualifying listing prints in the terminal and plays a system sound if available. A repeat within one session only alerts at a new lower price. Use --quiet to mute.

The default estimated net profit must reach both 5% of available mesos and 25% of purchase cost. Adjust with --profit-pct and --min-roi. Fees default to an illustrative 3% (--fee-percent). Each variant can use at most 20% of the balance per shortlist. Update the balance after spending. The analyzer does not track owned inventory.

The analyzer requires at least eight distinct verified same-variant sales within 48 hours, including at least three and at least twice the offered quantity within 12 hours. It reduces the lowest of the 12h and 48h lower quartiles and the cheapest competing ask by 10% before fees. A listing must be five minutes old or newer and free from known supply risks. These are heuristics. No resale probability has been measured.

For local mode, provide the same fields as mock_market.json plus a top-level captured_at ISO timestamp with UTC offset. Ages are relative to capture. The analyzer skips snapshots over two minutes old and future timestamps. Use stable unique IDs, exact variant keys, complete active listings and an explicit supply_risks array. Only assign verified to confirmed transactions. No provider adapter currently produces this file.

## Check a price manually

    python watch.py --budget 5000000 --reference 1000000 --ask 600000 --qty 1

Use an existing conservative resale estimate per unit for --reference. For a stack, --ask is also per unit. The maximum bid accounts for the 10% stress, fee, total profit target, ROI and per-variant allocation cap. Manual mode only checks the arithmetic. It cannot confirm sales, available stock or demand and never sends a buy alert.

In local file mode, the status distinguishes missing fresh listings, offers blocked before pricing, qualified deals and newly triggered alerts. The maximum bid is a standalone limit before considering other purchases. The budget file must reflect available funds. The one-minute interval only checks for changes to the supplied file.

## Optional price history

[Apply for a Cozy Markets key](https://cozy.markets/developers). After approval, set COZY_API_KEY in the process environment. Never commit a key. The program does not load .env automatically.

    python cozy.py --sync
    python cozy.py --item "Blizzard Stick"

Sync makes one Windia request when due. Run again later to build history from six-hour snapshots. No background service is installed. The local SQLite database separates listed and sold reference prices and records the sample window. Compare the same item ID, basis and window over time. Aggregate prices never count as verified sales or trigger alerts. The client is based on the [public integration example](https://github.com/matthijsgg/maplestory-classic-tracker/tree/main/src/MapleTracker.Core/CozyMarkets) and tested with simulated responses only. Validate against the approved API before relying on it. Prices from [Cozy Markets](https://cozy.markets).

## Original offline ranking demo

Python 3.10+; no packages, account, or internet required.

    python pluck.py
    python pluck.py --budget 4200000 --fee-percent 3
    python -m unittest -v

The sample ranking requires at least five distinct verified sales in the last 48 hours. The lower quartile is used as a conservative resale estimate; it is not a promise of sale. Old listings, announced supply shocks, unverified sales, and positions that exceed the per-variant or remaining budget limits are filtered out. Fees and thresholds are configurable assumptions. Listings removed from a market feed are not treated as completed sales by default.

## Architecture and roadmap

The long-term goal is an open-source market analysis and alerting engine:

1. Data adapters: load listings and source-labeled sale observations from permitted sources.
2. Market analysis: estimate resale value, sale volume, competition, liquidity and upcoming supply changes.
3. Planning: an optional AI planner proposes item-specific buy ceilings and exposure limits; users can adjust or reject the plan.
4. Scoring: deterministic rules explain each match, estimated profit, and evidence quality.
5. Notifications: send alerts to a user-configured destination; the player makes all purchase and sale decisions.

Current implementation includes local console and sound alerts, synthetic tests and an optional price history client. Live listing ingestion and AI planning remain future work.

## Privacy and local configuration

Copy `.env.example` to `.env` when approved integrations are implemented. Use local environment variables or a deployment's secret store for credentials. Keep actual budgets, inventory, trade histories, personalized plans, logs and any licensed market-data exports untracked. The included `.gitignore` covers local configuration, credentials, data directories and build artifacts. It does not remove files already tracked by Git; review staged changes before every commit. Only synthetic data is bundled.

## Data access and permission

For NiaDB, wait for written data access approval before connecting. Keep fixtures and CI synthetic. Ask whether Windia listing updates, source timestamps, shop locations, and completed sales with quantities are available; distinguish verified transactions, seller reports, and inferred activity. Confirm the push or batch options, storage limits, and attribution first. For approved NiaDB polling, send one request at a time no more frequently than every ten seconds, use stable URLs, and stop on HTTP 403 or 429. The offline demo performs no requests. Proposed listing source: [NiaDB](https://meowdb.com/msclassic/free-market?c=indexes&tab=prices).

The planner can propose watchlists and constraints. A deterministic scorer would alert on matches with listing freshness, evidence, estimated net profit, and location. There are no AI calls, live notifications, or automated in-game trades in this version. The player's decisions, tracked stock, and credentials stay outside the public repository.
