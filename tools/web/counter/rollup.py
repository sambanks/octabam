#!/usr/bin/env python3
"""Daily rollup of web-builder build counts.

Reads per-day counts from the Worker's Analytics Engine dataset, merges them
into a CSV ledger (day,remix,version,builds), and prints a Markdown summary
of day / week / month / year / total.

Analytics Engine keeps only a limited window of data, so the ledger is the
long-term record. Each run re-fetches the last DAYS complete days and replaces
those rows; earlier rows in the ledger are kept.

Environment: CF_ACCOUNT_ID, CF_ANALYTICS_TOKEN, optional DAYS (default 7).
Usage: rollup.py LEDGER.csv
"""
import csv
import datetime as dt
import json
import os
import sys
import urllib.request
from collections import defaultdict

DATASET = "octabam_builds"
EXCLUDE = "selftest"


def fetch(account, token, days):
    sql = (
        "SELECT toStartOfInterval(timestamp, INTERVAL '1' DAY) AS day, "
        "blob1 AS remix, blob2 AS version, SUM(_sample_interval) AS builds "
        f"FROM {DATASET} "
        f"WHERE timestamp >= NOW() - INTERVAL '{int(days) + 1}' DAY AND blob1 != '{EXCLUDE}' "
        "GROUP BY day, remix, version ORDER BY day FORMAT JSON"
    )
    req = urllib.request.Request(
        f"https://api.cloudflare.com/client/v4/accounts/{account}/analytics_engine/sql",
        data=sql.encode(),
        headers={"Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)["data"]


def read_ledger(path):
    if not os.path.exists(path):
        return {}
    with open(path, newline="") as f:
        return {(r["day"], r["remix"], r["version"]): int(r["builds"]) for r in csv.DictReader(f)}


def write_ledger(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["day", "remix", "version", "builds"])
        for (day, remix, version), n in sorted(rows.items()):
            w.writerow([day, remix, version, n])


def merge(ledger, fetched, today, days):
    """Replace the last `days` complete days with `fetched`; today is partial and skipped."""
    first = today - dt.timedelta(days=days)
    out = {k: v for k, v in ledger.items() if not (first.isoformat() <= k[0] < today.isoformat())}
    for r in fetched:
        day = str(r["day"])[:10]
        if first.isoformat() <= day < today.isoformat():
            out[(day, r["remix"], r["version"])] = int(float(r["builds"]))
    return out


def rollup(rows, today):
    windows = [("Day (yesterday)", 1), ("Week (7 days)", 7), ("Month (30 days)", 30), ("Year (365 days)", 365), ("Total", None)]
    remixes = sorted({k[1] for k in rows})
    table = {}
    for label, n in windows:
        lo = (today - dt.timedelta(days=n)).isoformat() if n else ""
        per = defaultdict(int)
        for (day, remix, _), c in rows.items():
            if day < today.isoformat() and day >= lo:
                per[remix] += c
        table[label] = per
    lines = ["| Window | Total | " + " | ".join(remixes) + " |", "|---|---:|" + "---:|" * len(remixes)]
    for label, _ in windows:
        per = table[label]
        lines.append(f"| {label} | {sum(per.values())} | " + " | ".join(str(per.get(r, 0)) for r in remixes) + " |")
    first = min((k[0] for k in rows), default=None)
    lines.append("")
    lines.append(f"Complete UTC days up to {(today - dt.timedelta(days=1)).isoformat()}; ledger starts {first}.")
    return "\n".join(lines)


def main():
    ledger_path = sys.argv[1]
    days = int(os.environ.get("DAYS", "7"))
    today = dt.datetime.now(dt.timezone.utc).date()
    fetched = fetch(os.environ["CF_ACCOUNT_ID"], os.environ["CF_ANALYTICS_TOKEN"], days)
    rows = merge(read_ledger(ledger_path), fetched, today, days)
    write_ledger(ledger_path, rows)
    print(rollup(rows, today))


if __name__ == "__main__":
    main()
