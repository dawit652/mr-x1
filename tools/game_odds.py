#!/usr/bin/env python3
"""Fetch one football match from the 1xbet.et line feed and print its main odds.

Usage:
    python3 tools/game_odds.py 384802768          # summary
    python3 tools/game_odds.py 384802768 --json   # raw Value object

The id is the event id from the match page URL, for example
.../119237-england-league-cup/384802768-manchester-city-bradford-city
See docs/1xbet-football-endpoints.md for what the fields mean.
"""
import argparse
import datetime as dt
import gzip
import json
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://1xbet.et/service-api"
PARTNER = 658  # the site's project id (seen in analytics?projectId=658)


def get_game(event_id, lng="en"):
    params = {
        "id": event_id,
        "lng": lng,
        "partner": PARTNER,
        "isSubGames": "true",
        "GroupEvents": "true",
        "countevents": 250,
        "grMode": 4,
        "marketType": 1,
    }
    url = f"{BASE}/LineFeed/GetGameZip?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(
        url, headers={"Accept": "application/json", "Accept-Encoding": "gzip"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code}: {e.read()[:300]!r}")
    data = json.loads(raw)
    if not data.get("Success"):
        raise SystemExit(f"feed error: {data.get('Error')!r} (code {data.get('ErrorCode')})")
    return data["Value"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("event_id", type=int)
    ap.add_argument("--lng", default="en")
    ap.add_argument("--json", action="store_true", help="print the raw Value object")
    args = ap.parse_args()

    v = get_game(args.event_id, args.lng)
    if args.json:
        print(json.dumps(v, ensure_ascii=False, indent=1))
        return

    kickoff = dt.datetime.fromtimestamp(v["S"], dt.timezone.utc)
    print(f"{v['O1']} vs {v['O2']}  |  {v['L']} (league {v['LI']})  |  {kickoff:%Y-%m-%d %H:%M} UTC")
    print(f"feed id I={v['I']}  constant id CI={v['CI']}  outcomes EC={v.get('EC')}")

    names = {1: "1", 2: "X", 3: "2"}
    for group in v.get("GE", []):
        if group.get("G") == 1:
            odds = [o for row in group["E"] for o in row]
            print("1X2: " + "  ".join(f"{names.get(o['T'], o['T'])}={o['C']}" for o in odds))

    groups = [(g.get("G"), sum(len(row) for row in g.get("E", []))) for g in v.get("GE", [])]
    print("market groups (G: outcomes):", ", ".join(f"{g}:{n}" for g, n in groups))
    subs = [f"{s.get('PN') or 'match'} {s.get('TG') or ''}".strip() + f" [CI {s.get('CI')}]" for s in v.get("SG", [])]
    print(f"sub-games ({len(subs)}):")
    for s in subs:
        print("  " + s)


if __name__ == "__main__":
    main()
