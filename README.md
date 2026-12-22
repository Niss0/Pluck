# Pluck

Pluck is an explainable Free Market deal-finder for MapleStory Classic. The current version is a runnable, offline prototype using synthetic Windia market data. It compares fresh listings against recent verified sales of the exact same variant, estimates net proceeds, and explains why each opportunity was accepted or rejected. The bundled prices, item names, and shop locations are synthetic, not trading advice.

## Run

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

Current implementation: a Python CLI and deterministic ranking engine, with synthetic fixtures and tests. No live provider integration, AI planner, or notifications are implemented yet.

## Privacy and local configuration

Copy `.env.example` to `.env` when approved integrations are implemented. Use local environment variables or a deployment's secret store for credentials. Keep actual budgets, inventory, trade histories, personalized plans, logs and any licensed market-data exports untracked. The included `.gitignore` covers local configuration, credentials, data directories and build artifacts. It does not remove files already tracked by Git; review staged changes before every commit. Only synthetic data is bundled.

## Data access and permission

After written data access approval, add an adapter for the approved data source while keeping the bundled fixtures and CI on synthetic data. Ask whether Windia listing updates, source timestamps, shop locations, and completed sales with quantities are available; distinguish verified transactions, seller reports, and inferred activity. Confirm the push or batch options, storage limits, and attribution first. For any approved polling, send one request at a time no more frequently than every ten seconds, use stable URLs, and stop on HTTP 403 or 429. This demo performs no requests. Data source for any future approved integration: [NiaDB](https://meowdb.com/msclassic/free-market?c=indexes&tab=prices).

The planner can propose watchlists and constraints. A deterministic scorer would alert on matches with listing freshness, evidence, estimated net profit, and location. There are no AI calls, live notifications, or automated in-game trades in this version. The player's decisions, tracked stock, and credentials stay outside the public repository.
