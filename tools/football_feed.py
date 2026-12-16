#!/usr/bin/env python3
"""Small client for the 1xbet.et football feed. Findings: docs/1xbet-football-endpoints.md

    python3 tools/football_feed.py leagues             # football leagues: id and name
    python3 tools/football_feed.py matches 105759      # upcoming matches in one league
    python3 tools/football_feed.py live                # football matches in play
    python3 tools/football_feed.py game 399952743      # one match: 1X2, markets, sub-games
    python3 tools/football_feed.py game 779844161 --live
    python3 tools/football_feed.py game 399952743 --json   # raw feed object
    python3 tools/football_feed.py game 399952743 --timing # add the goal-timing markets
    python3 tools/football_feed.py game 399952743 --tab 12 # one market tab (Result + Total)
    python3 tools/football_feed.py game 399952743 --all    # every market, with the site's names
    python3 tools/football_feed.py game 399952743 --group 17,9404  # only these groups, named
    python3 tools/football_feed.py names 9404 9406         # the site's names for market groups

League and match ids come from the site's server-rendered pages. Odds come from
service-api/LineFeed/GetGameZip (pre-match) and service-api/LiveFeed/GetGameZip (live).
Market and outcome names come from the JSON templates the site's betting app loads
(genfiles/betting-admin/market-templates). Standard library only.
"""
import argparse
import datetime as dt
import decimal
import gzip
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request

SITE = "https://1xbet.et"
PARTNER = 232  # site config -1000 ("ref"), from /bff-api/config/group/get
GROUP = 658    # site config -1001 ("gr", also the analytics projectId)


def fetch(path, params=None):
    url = SITE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code} for {url}: {e.read()[:200]!r}")
    return raw.decode("utf-8")


def links(page, href_pattern):
    """Unique links matching href_pattern, in page order: (*captured groups, link text).
    When the same link appears several times, the first non-empty text wins."""
    found = {}
    regex = r'<a\b[^>]*href="' + href_pattern + r'"[^>]*>(.*?)</a>'
    for m in re.finditer(regex, page, re.S):
        key = m.groups()[:-1]
        text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", m.groups()[-1])).split())
        if not found.get(key):
            found[key] = text
    return [(*key, text) for key, text in found.items()]


def leagues():
    """The sport page shows only the top leagues; every match page lists all of
    them in its footer, so merge the sport page with its first match page."""
    league_href = r"/en/line/football/(\d+)-[a-z0-9-]+"
    page = fetch("/en/line/football")
    found = dict(links(page, league_href))
    first = re.search(r'href="(/en/line/football/\d+-[a-z0-9-]+/\d+-[a-z0-9-]+)"', page)
    if first:
        for league_id, name in links(fetch(first.group(1)), league_href):
            if not found.get(league_id):
                found[league_id] = name
    return list(found.items())


def matches(league_id):
    page = fetch(f"/en/line/football/{league_id}")
    return links(page, rf"/en/line/football/{league_id}-[a-z0-9-]+/(\d+)-([a-z0-9-]+)")


def live_matches():
    page = fetch("/en/live/football")
    return links(page, r"/en/live/football/(\d+)-[a-z0-9-]+/(\d+)-([a-z0-9-]+)")


# The site's market tabs; marketType=N returns only that tab's groups (1 = all).
TABS = {1: "All markets", 2: "Popular", 3: "Total", 4: "Handicap", 5: "Players", 6: "Goals",
        7: "Intervals", 8: "Other", 12: "Result + Total", 13: "Asian markets"}


def game(event_id, live=False, market_type=1):
    feed = "LiveFeed" if live else "LineFeed"
    data = json.loads(fetch(f"/service-api/{feed}/GetGameZip", {
        "id": event_id, "lng": "en", "partner": PARTNER, "gr": GROUP,
        "isSubGames": "true", "GroupEvents": "true", "countevents": 2000,  # 250 cuts most markets off
        "grMode": 4, "marketType": market_type,
    }))
    if not data.get("Success"):
        raise SystemExit(f"feed error: {data.get('Error')!r} (code {data.get('ErrorCode')})")
    return data["Value"]


# The main markets, printed by default (checked against the site's names, see docs).
# --all and --group print every group with the site's own names instead.
MARKETS = {
    1: ("1X2", {1: "1", 2: "X", 3: "2"}),
    8: ("Double chance", {4: "1X", 5: "12", 6: "X2"}),
    17: ("Total goals", {9: "Over", 10: "Under"}),
    2: ("Handicap", {7: "Home", 8: "Away"}),
    15: ("Home team total", {11: "Over", 12: "Under"}),
    62: ("Away team total", {13: "Over", 14: "Under"}),
    19: ("Both teams to score", {180: "Yes", 181: "No"}),
    14: ("Total goals odd/even", {182: "Even", 183: "Odd"}),
    99: ("Asian total", {3827: "Over", 3828: "Under"}),
    2854: ("Asian handicap", {3829: "Home", 3830: "Away"}),
    8427: ("Home team Asian total", {7778: "Over", 7779: "Under"}),
    8429: ("Away team Asian total", {7780: "Over", 7781: "Under"}),
}


def _split(p, scale):
    whole = int(p)
    return whole, round((p - whole) * scale)


def _interval(p):
    """a + b/1000 = minutes a to b (76.09 = 76-90); a bare minute means "from a"."""
    a, b = _split(p, 1000)
    return f"min {a}-{b}" if b else f"min {a}+"


# How P encodes minutes in the timing markets (see the doc's encoding table).
P_FORMS = {
    "interval": _interval,
    "minute": lambda p: f"min {p:g}",
    "line_by_min": lambda p: "{:g} by min {}".format(_split(p, 1000)[0] / 100, _split(p, 1000)[1]),
    "line_by_clock": lambda p: "by {1}:59".format(*_split(p, 10000)),
    "line": lambda p: f"{p:g}",
}

# Goal-timing markets, printed with --timing: (name, {T: side}, P form).
TIMING = {
    887: ("Goal in interval", {2949: "Yes", 2950: "No"}, "interval"),
    12: ("Team scores in interval", {2951: "Home", 2952: "Away"}, "interval"),
    13: ("Team doesn't score in interval", {2953: "Home", 2954: "Away"}, "interval"),
    309: ("Total goals by minute", {1197: "Over", 1198: "Under"}, "line_by_min"),
    9151: ("Home goals by minute", {9436: "Over", 9437: "Under"}, "line_by_min"),
    9152: ("Away goals by minute", {9438: "Over", 9439: "Under"}, "line_by_min"),
    9346: ("Both teams score", {13546: "Yes", 13547: "No"}, "line_by_clock"),
    303: ("Result at minute", {1189: "1", 1190: "X", 1191: "2"}, "minute"),
    305: ("Double chance at minute", {1192: "1X", 1193: "12", 1194: "X2"}, "minute"),
    75: ("Half of the first goal", {651: "1st", 652: "2nd", 653: "No goal"}, None),
    130: ("Time of the first goal", {1781: "", 1720: "", 2948: "No goal"}, "interval"),
    8015: ("First goal by / after", {480: "", 481: "", 482: "No goal"}, "interval"),
    2416: ("First goal: team and time", {2795: "Home by", 2796: "Home from", 2797: "Away by",
                                         2798: "Away from", 2799: "No goal"}, "minute"),
    2456: ("Time of the home team's first goal", {2854: "", 2855: "Doesn't score"}, "interval"),
    2458: ("Time of the away team's first goal", {2856: "", 2857: "Doesn't score"}, "interval"),
    34: ("Time of the 2nd goal", {483: "", 484: "", 485: "No 2nd goal"}, "interval"),
    10035: ("Time of the last goal", {837: "", 962: "No goal"}, "interval"),
    9348: ("Sum of the goal minutes", {10010: "Over", 10011: "Under"}, "line"),
    9934: ("Sum of the home team's goal minutes", {12158: "Over", 12159: "Under"}, "line"),
    9935: ("Sum of the away team's goal minutes", {12160: "Over", 12161: "Under"}, "line"),
    10041: ("Minutes the home team leads", {1029: "Over", 1030: "Under"}, "line"),
    10042: ("Minutes the away team leads", {1031: "Over", 1032: "Under"}, "line"),
    10043: ("Minutes the scores are level", {1033: "Over", 1034: "Under"}, "line"),
}


def timing_lines(v):
    """One line per timing market: outcomes grouped by decoded P, in feed order."""
    out = []
    for group in v.get("GE", []):
        known = TIMING.get(group.get("G"))
        if not known:
            continue
        name, sides, form = known
        by_p = {}
        for o in (o for col in group.get("E", []) for o in col if o["T"] in sides):
            key = P_FORMS[form](o["P"]) if form and "P" in o else ""
            side = sides[o["T"]]
            by_p.setdefault(key, []).append(f"{side}={o['C']}" if side else str(o["C"]))
        parts = [f"{p}: {' '.join(odds)}" if p else " ".join(odds) for p, odds in by_p.items()]
        out.append(f"{name}: " + " | ".join(parts))
    return out


TEMPLATES = "/genfiles/betting-admin/market-templates"


class Names:
    """The site's names for market groups (G) and outcomes (T). The betting app loads them
    from JSON templates: bets_model_map_{style}_{lang}.json maps a chunk id to the range of
    G codes it holds, and bets_model_{style}_{lang}_{chunk}.json holds those groups as
    {chunk: {G: {"N": name, "M": {T: {"N": name, "T": template type}}}}}. Chunk 0 is not in
    the map; it holds the core groups (1X2, handicap, totals, ...). style: full or short."""

    def __init__(self, lang="en", style="full"):
        self.lang, self.style = lang, style
        self.ranges, self.groups, self.loaded = None, {}, set()

    def _load(self, chunk):
        self.loaded.add(chunk)
        data = json.loads(fetch(f"{TEMPLATES}/bets_model_{self.style}_{self.lang}_{chunk}.json"))
        for groups in data.values():
            self.groups.update((int(g), tpl) for g, tpl in groups.items())

    def group(self, g):
        if g not in self.groups and 0 not in self.loaded:
            self._load(0)
        if g not in self.groups:
            if self.ranges is None:
                self.ranges = json.loads(fetch(f"{TEMPLATES}/bets_model_map_{self.style}_{self.lang}.json"))
            for chunk, (first, last) in self.ranges.items():
                if first <= g <= last and int(chunk) not in self.loaded:
                    self._load(int(chunk))
                    break
        return self.groups.get(g)


def _js(x):
    """A number as JavaScript prints it: 2 not 2.0, 0.5, 1.25."""
    if isinstance(x, str):
        return x
    x = float(x)
    if x == int(x):
        return str(int(x))
    return f"{x:.10f}".rstrip("0") if abs(x) < 1e-4 else repr(x)


def _fixed(x, digits):
    """JavaScript's Number.toFixed(digits), read back as a number."""
    q = decimal.Decimal(1).scaleb(-digits)
    return float(decimal.Decimal(x).quantize(q, rounding=decimal.ROUND_HALF_UP))


def _fill(name, values):
    for value in values:
        name = name.replace("()", _js(value), 1)
    return name


SIGNED = {2, 109, 2234, 2854, 11492}  # handicap groups: the line is shown with its sign


def outcome_name(g, t, tpl, p=0, player="", home="^1^", away="^2^"):
    """Fill an outcome template the way the site's betNameParser does: the template type
    says how P splits into the numbers that replace each "()"; "[]" is the player and
    ^1^ / ^2^ the teams. The feed leaves P out when it is 0."""
    name, tt, i = tpl["N"], tpl.get("T"), float(p or 0)
    r = int(i)
    if tt == 3:
        name = name.replace("()", (f"(+{_js(i)})" if i > 0 else f"({_js(i)})") if g in SIGNED else _js(i), 1)
    elif tt == 5:  # a + b/1000: a score, a range or two minutes
        b = _fixed((i - r) * 1000, 2)
        name = _fill(name, [r, b / 10 if g == 311 else b])
    elif tt in (7, 9):
        name = name.replace("[]", player or "[player]", 1)
        if tt == 9:
            name = name.replace("()", f"(+{_js(i)})" if g == 3388 and i > 0 else f"({_js(i)})", 1)
    elif tt == 13:  # L1*100 + L2/100: two half lines
        b = _fixed((i - r) * 100, 2)
        name = _fill(name, [r / 100, abs(b) if t in (1965, 1966) else b])
    elif tt == 17:  # L*100 + M/1000: a line by minute M
        b = _fixed((i - r) * 1000, 5)
        name = _fill(name, [r / 100, abs(b) if t in (1195, 1196) else b])
    elif tt == 37:
        name = _fill(name, [r])
    elif tt == 39:  # M + N/1000: goal N by minute M
        name = _fill(name, [_fixed((i - r) * 1000, 5), r])
    elif tt == 41:  # European handicap as a starting score
        name = name.replace("()", f"{_js(i)}:0" if i > 0 else f"0:{_js(abs(i))}", 1)
    elif tt == 75:  # L*100 + a/100 + b/10^4: a line from a:00 to b:59
        f = i - r
        a = int(f * 100)
        b = _fixed((f * 100 - int(f * 100)) * 100, 0)
        name = _fill(name, [r / 100, abs(a), abs(b)])
    elif tt == 81:  # x1*100 + y1 + x2/100 + y2/10^4: two scores
        frac = _fixed((i - r) * 100, 2)
        name = _fill(name, [int(r / 100), _fixed((r / 100 - int(r / 100)) * 100, 2), int(frac),
                            _fixed((frac - int(frac)) * 100, 5)])
    elif tt == 117:  # handicap*1000 + total/1000
        name = _fill(name, [f"{r / 1000:.1f}", f"{abs((i - r) * 1000):.1f}"])
    elif tt == 123:  # three scores
        name = _fill(name, [int(r / 1e6), int((r / 1e6 - int(r / 1e6)) * 100),
                            int(_fixed((r / 1e4 - int(r / 1e4)) * 100, 2)),
                            _fixed(_fixed(r / 100 - int(r / 100), 2) * 100, 2), int((i - r) * 100),
                            int(_fixed(_fixed(i * 100, 2) - int(i * 100), 2) * 100)])
    elif tt != 1 and "()" in name:  # a type football didn't show: put P in as is
        name = name.replace("()", _js(i), 1)
    return name.replace("^1^", home).replace("^2^", away).replace("^X^", "X")


def named_lines(v, names, only=None):
    """Every market group of a game (or only the G codes in `only`), with the site's names."""
    out = []
    for group in v.get("GE", []):
        g = group.get("G")
        if only and g not in only:
            continue
        tpl = names.group(g) or {"N": "?", "M": {}}
        out.append(f"[{g}] {tpl['N']}" + (f"  (GS {group['GS']})" if "GS" in group else ""))
        for o in (o for col in group.get("E", []) for o in col):
            otpl = tpl["M"].get(str(o["T"]))
            label = (outcome_name(g, o["T"], otpl, o.get("P"), (o.get("PL") or {}).get("N", ""),
                                  v.get("O1", "^1^"), v.get("O2", "^2^"))
                     if otpl else f"T={o['T']} P={o.get('P', 0)}")
            out.append(f"    {label}  {o['C']}" + ("  (main line)" if o.get("CE") else ""))
    return out


def main_line(columns):
    """Line markets have one column per side, aligned by line. Return the line the
    feed flags with CE=1, or else the one whose odds are closest together."""
    pairs = [list(p) for p in zip(*columns)]
    if not pairs:
        return []
    flagged = [p for p in pairs if any(o.get("CE") for o in p)]
    if flagged:
        return flagged[0]
    return min(pairs, key=lambda p: max(o["C"] for o in p) - min(o["C"] for o in p))


def print_game(v, timing=False, names=None, only=None):
    kickoff = dt.datetime.fromtimestamp(v["S"], dt.timezone.utc)
    print(f"{v['O1']} vs {v['O2']}  |  {v['L']} (league {v['LI']})  |  {kickoff:%Y-%m-%d %H:%M} UTC")
    # Live games have no CI: their URL id is the feed id I.
    print(f"feed id I={v['I']}  constant id CI={v.get('CI', '-')}  outcomes EC={v.get('EC')}")
    sc = v.get("SC") or {}
    if sc:
        fs = sc.get("FS", {})  # zero scores are left out of the feed
        minute = f"  minute {sc['TS'] // 60}" if isinstance(sc.get("TS"), int) else ""
        print(f"score {fs.get('S1', 0)}-{fs.get('S2', 0)}  |  {sc.get('CPS', '')}{minute}")
    if names:
        for line in named_lines(v, names, only):
            print(line)
        return
    for group in v.get("GE", []):
        known = MARKETS.get(group.get("G"))
        if not known:
            continue
        name, sides = known
        # Keep only the named outcomes: some groups mix in other lines (G=19 has a P=2 pair).
        columns = [[o for o in col if o["T"] in sides] for col in group.get("E", [])]
        columns = [col for col in columns if col]
        has_lines = any("P" in o for col in columns for o in col)
        picked = main_line(columns) if has_lines else [o for col in columns for o in col]
        parts = []
        for o in picked:
            line = ""
            if has_lines:
                p = o.get("P", 0)  # the feed leaves out P when the line is 0
                line = f" {p:+g}" if group["G"] in (2, 2854) else f" {p:g}"
            parts.append(f"{sides.get(o['T'], o['T'])}{line}={o['C']}")
        print(f"{name}: " + "  ".join(parts))
    if timing:
        for line in timing_lines(v):
            print(line)
    groups = [(g.get("G"), sum(len(row) for row in g.get("E", []))) for g in v.get("GE", [])]
    print("market groups (G: outcomes):", ", ".join(f"{g}:{n}" for g, n in groups))
    subs = v.get("SG", [])
    print(f"sub-games ({len(subs)}):")
    for s in subs:
        label = f"{s.get('PN') or 'match'} {s.get('TG') or ''}".strip()
        print(f"  {label} [CI {s.get('CI')}]")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("leagues")
    p = sub.add_parser("matches")
    p.add_argument("league_id", type=int)
    sub.add_parser("live")
    p = sub.add_parser("game")
    p.add_argument("event_id", type=int)
    p.add_argument("--live", action="store_true", help="use LiveFeed (match in play)")
    p.add_argument("--json", action="store_true", help="print the raw Value object")
    p.add_argument("--timing", action="store_true", help="also print the goal-timing markets")
    p.add_argument("--tab", type=int, default=1, choices=sorted(TABS),
                   help="only one market tab: " + ", ".join(f"{k} {v}" for k, v in TABS.items()))
    p.add_argument("--all", action="store_true", help="print every market with the site's names")
    p.add_argument("--group", help="print only these market groups (comma-separated G codes), named")
    p.add_argument("--short", action="store_true", help="the site's short names (with --all / --group)")
    p = sub.add_parser("names", help="the site's names for market groups and their outcomes")
    p.add_argument("groups", type=int, nargs="+", metavar="G")
    p.add_argument("--short", action="store_true", help="the site's short names")
    args = ap.parse_args()

    if args.cmd == "leagues":
        for league_id, name in leagues():
            print(f"{league_id}\t{name}")
    elif args.cmd == "matches":
        for match_id, slug, text in matches(args.league_id):
            print(f"{match_id}\t{text[:90] or slug}")
    elif args.cmd == "live":
        for league_id, match_id, slug, text in live_matches():
            print(f"{match_id}\tleague {league_id}\t{text[:90] or slug}")
    elif args.cmd == "names":
        names = Names(style="short" if args.short else "full")
        for g in args.groups:
            tpl = names.group(g)
            if not tpl:
                print(f"[{g}] not in the site's templates")
                continue
            print(f"[{g}] {tpl['N']}")
            for t, otpl in sorted(tpl["M"].items(), key=lambda kv: int(kv[0])):
                print(f"    {t}  {otpl['N']}  (template type {otpl.get('T')})")
    else:
        v = game(args.event_id, args.live, args.tab)
        if args.json:
            print(json.dumps(v, ensure_ascii=False, indent=1))
        else:
            only = {int(g) for g in args.group.split(",")} if args.group else None
            names = Names(style="short" if args.short else "full") if args.all or only else None
            print_game(v, args.timing, names, only)


if __name__ == "__main__":
    main()
