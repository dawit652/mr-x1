#!/usr/bin/env python3
"""Small client for the 1xbet.et football feed. Findings: docs/1xbet-football-endpoints.md

    python3 tools/football_feed.py leagues             # every football league: id, matches, name
    python3 tools/football_feed.py matches             # every upcoming match, by kickoff
    python3 tools/football_feed.py matches 88637       # one league's matches
    python3 tools/football_feed.py matches --date 2026-12-19 --tz 0   # one day, kickoff in UTC
    python3 tools/football_feed.py live                # football matches in play
    python3 tools/football_feed.py game 399952743      # one match: 1X2, markets, sub-games
    python3 tools/football_feed.py game 779844161 --live
    python3 tools/football_feed.py game 399952743 --json   # raw feed object
    python3 tools/football_feed.py game 399952743 --timing # add the goal-timing markets
    python3 tools/football_feed.py game 399952743 --tab 12 # one market tab (Result + Total)
    python3 tools/football_feed.py game 399952743 --all    # every market, with the site's names
    python3 tools/football_feed.py game 399952743 --group 17,9404  # only these groups, named
    python3 tools/football_feed.py names 9404 9406         # the site's names for market groups
    python3 tools/football_feed.py snapshot 399952743 --out snaps   # save every option, sub-games too
    python3 tools/football_feed.py snapshot --all --out snaps       # ... for every upcoming match
    python3 tools/football_feed.py results 119237 --date 2026-12-15 # a league's finished matches
    python3 tools/football_feed.py settle snaps                     # settle every saved option
    python3 tools/football_feed.py settle snaps/384802768.json.gz --show all
    python3 tools/football_feed.py settle FILE --score "5:0 (2:0,3:0)" --goals h9,h30,h52,h66,h81

Leagues and matches come from service-api/LineFeed/GetChampsZip and Get1x2_VZip, with the
site's own country (213); live matches from the server-rendered live page. Odds come from
service-api/LineFeed/GetGameZip (pre-match) and service-api/LiveFeed/GetGameZip (live),
results from service-api/result/web/api/v3/games. Market and outcome names come from the
JSON templates the site's betting app loads (genfiles/betting-admin/market-templates).
Settlement rules are in tools/settle.py. Standard library only.
"""
import argparse
import concurrent.futures
import datetime as dt
import decimal
import glob
import gzip
import html
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import settle

SITE = "https://1xbet.et"
PARTNER = 232  # site config -1000 ("ref"), from /bff-api/config/group/get
GROUP = 658    # site config -1001 ("gr", also the analytics projectId)
COUNTRY = 213  # Ethiopia. The list methods answer HTTP 406 for any other country
EAT = 3        # the site shows East Africa Time, UTC+3


class FeedError(Exception):
    """A request the site refused or that failed."""


_pause = {"until": 0.0, "last": 0.0}  # when the site answers 429 (too many requests), every worker waits
_pause_lock = threading.Lock()
GAP = 1.0  # seconds between two requests, whatever the workers: the site answers bursts with 429


def _hold(seconds=0.0):
    """Wait out a rate-limit pause; with seconds, start or lengthen one first."""
    with _pause_lock:
        if seconds:
            _pause["until"] = max(_pause["until"], time.time() + seconds)
        left = _pause["until"] - time.time()
    if left > 0:
        time.sleep(left)


def _space():
    """Keep GAP seconds between the starts of two requests."""
    with _pause_lock:
        wait = _pause["last"] + GAP - time.time()
        if wait > 0:
            time.sleep(wait)
        _pause["last"] = time.time()


def fetch(path, params=None, tries=5):
    url = SITE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip"})
    for attempt in range(tries):
        _hold()
        _space()
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            return raw.decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < tries - 1:
                after = e.headers.get("Retry-After", "")
                wait = int(after) if after.isdigit() else 30 * 2 ** attempt
                print(f"the site asks to slow down (HTTP 429): waiting {wait} s", file=sys.stderr)
                _hold(wait)
                continue
            if e.code < 500 or attempt == tries - 1:
                raise FeedError(f"HTTP {e.code} for {url}: {e.read()[:200]!r}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if attempt == tries - 1:
                raise FeedError(f"{e} for {url}")
        time.sleep(2 * (attempt + 1))


def fetch_json(path, params=None):
    data = json.loads(fetch(path, params))
    if isinstance(data, dict) and data.get("Success") is False:
        raise FeedError(f"feed error: {data.get('Error')!r} (code {data.get('ErrorCode')}) for {path}")
    return data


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
    """Every football league with upcoming matches: [{LI, L, GC (match count)}, ...]."""
    data = fetch_json("/service-api/LineFeed/GetChampsZip",
                      {"sport": 1, "lng": "en", "country": COUNTRY, "partner": PARTNER, "gr": GROUP})
    return data.get("Value") or []


LIST_CAP = 50  # Get1x2_VZip returns at most 50 matches a call, whatever count asks for


def league_matches(league_id):
    """A league's upcoming matches, each with its kickoff (S, Unix UTC), teams, main odds
    (E) and option count (EC). Only "Alternative Matches" leagues pass the 50 cap."""
    data = fetch_json("/service-api/LineFeed/Get1x2_VZip", {
        "sports": 1, "champs": league_id, "count": LIST_CAP, "lng": "en", "mode": 4,
        "country": COUNTRY, "partner": PARTNER, "getEmpty": "true", "gr": GROUP})
    return data.get("Value") or []


def page_match_ids(league_id):
    """Match ids (CI) linked from a league's server-rendered page, which lists every match."""
    page = fetch(f"/en/line/football/{league_id}")
    return [int(i) for i, slug, text in links(page, rf"/en/line/football/{league_id}-[a-z0-9-]+/(\d+)-([a-z0-9-]+)")]


def match_header(event_id):
    """A match in the list's shape from a 1 KB GetGameZip call: kickoff, teams, 1X2, option count."""
    v = fetch_json("/service-api/LineFeed/GetGameZip", {
        "id": event_id, "lng": "en", "partner": PARTNER, "gr": GROUP, "isSubGames": "true",
        "GroupEvents": "true", "countevents": 1, "grMode": 4, "marketType": 1}).get("Value")
    if not v:
        raise FeedError(f"no game {event_id} in the LineFeed")
    item = {k: v[k] for k in ("I", "CI", "S", "O1", "O2", "O1I", "O2I", "LI", "L", "EC") if k in v}
    item["E"] = [{"G": g["G"], "T": o["T"], "C": o["C"]} for g in v.get("GE", []) for col in g["E"] for o in col]
    item["SGC"] = len(v.get("SG") or [])
    return item


def all_matches(league_ids=None, workers=2, warn=None):
    """Upcoming matches of every league (or of league_ids), sorted by kickoff. A league with
    more than 50 matches gets the rest from its page, one small request per match."""
    if league_ids is None:
        wanted = leagues()
    else:
        wanted = [{"LI": i, "GC": None} for i in league_ids]
    found, short = {}, []

    def one(lg):
        try:
            return lg, league_matches(lg["LI"]), None
        except FeedError as e:
            return lg, [], e

    def rest(league_id):
        try:
            return league_id, page_match_ids(league_id), None
        except FeedError as e:
            return league_id, [], e

    def head(event_id):
        try:
            return event_id, match_header(event_id), None
        except FeedError as e:
            return event_id, None, e

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for lg, games, err in pool.map(one, wanted):
            if err and warn:
                warn(f"league {lg['LI']}: {err}")
            for g in games:
                found[g.get("CI") or g["I"]] = g
            if len(games) >= LIST_CAP or (lg.get("GC") or 0) > len(games):
                short.append(lg["LI"])
        missing = []
        for league_id, ids, err in pool.map(rest, short):
            if err and warn:
                warn(f"league {league_id} page: {err}")
            missing += [i for i in ids if i not in found]
        for event_id, item, err in pool.map(head, missing):
            if item:
                found[item.get("CI") or item["I"]] = item
            elif warn:
                warn(f"match {event_id}: {err}")
    return sorted(found.values(), key=lambda g: (g.get("S", 0), g.get("L", ""), g.get("O1", "")))


def zone(tz):
    return dt.timezone(dt.timedelta(hours=tz))


def zone_name(tz):
    return "EAT" if tz == EAT else f"UTC{tz:+g}" if tz else "UTC"


def when(ts, tz=EAT):
    """'2026-12-19 15:30 EAT (12:30 UTC)'"""
    utc = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    if not tz:
        return f"{utc:%Y-%m-%d %H:%M} UTC"
    return f"{utc.astimezone(zone(tz)):%Y-%m-%d %H:%M} {zone_name(tz)} ({utc:%H:%M} UTC)"


def live_matches():
    page = fetch("/en/live/football")
    return links(page, r"/en/live/football/(\d+)-[a-z0-9-]+/(\d+)-([a-z0-9-]+)")


# The site's market tabs; marketType=N returns only that tab's groups (1 = all).
TABS = {1: "All markets", 2: "Popular", 3: "Total", 4: "Handicap", 5: "Players", 6: "Goals",
        7: "Intervals", 8: "Other", 12: "Result + Total", 13: "Asian markets"}


def game(event_id, live=False, market_type=1):
    feed = "LiveFeed" if live else "LineFeed"
    data = fetch_json(f"/service-api/{feed}/GetGameZip", {
        "id": event_id, "lng": "en", "partner": PARTNER, "gr": GROUP,
        "isSubGames": "true", "GroupEvents": "true",
        "countevents": 10000,  # caps the outcomes, by whole groups: 2000 cut "Players' stats" sub-games of 3,900
        "grMode": 4, "marketType": market_type,
    })
    if not data.get("Value"):
        raise FeedError(f"no game {event_id} in the {feed}")
    return data["Value"]


# ---------------------------------------------------------------- snapshots

GAME_KEYS = ("I", "CI", "S", "O1", "O2", "O1I", "O2I", "LI", "L", "PN", "TG", "TN", "EC", "MG", "SGI", "DI")
MEMBER_KEYS = ("O1", "O2", "O1I", "O2I", "O1D")   # a multi-match special's matches (STD)
OUTCOME_KEYS = ("T", "C", "P", "CE", "PL")


def slim(v):
    """A game without the fields settlement and naming don't use."""
    out = {k: v[k] for k in GAME_KEYS if k in v}
    out["GE"] = [{"G": g["G"], **({"GS": g["GS"]} if "GS" in g else {}),
                  "E": [[{k: o[k] for k in OUTCOME_KEYS if k in o} for o in col] for col in g.get("E", [])]}
                 for g in v.get("GE", [])]
    if v.get("SG"):
        out["SG"] = [{k: sg[k] for k in ("I", "CI", "PN", "TG", "EC") if k in sg} for sg in v["SG"]]
    if v.get("STD"):
        out["STD"] = [{k: m[k] for k in MEMBER_KEYS if k in m} for m in v["STD"]]
    return out


def options(v):
    return sum(len(col) for g in v.get("GE", []) for col in g.get("E", []))


def snapshot(event_id, subgames=True):
    """Every option of a pre-match game: the match and each of its sub-games (halves,
    corners, cards, ...), with the time it was taken. A game that comes back with fewer
    options than its EC says is noted in "errors"."""
    v = game(event_id)
    snap = {"saved_at": int(time.time()), "id": event_id, "game": slim(v), "subgames": []}
    short = lambda name, got, want: f"{name}: {got} of {want} options" if want and got < want else None  # noqa: E731
    errors = [short("match", options(v), v.get("EC"))]
    for sg in v.get("SG", []) if subgames else []:
        try:
            sv = game(sg["I"])
        except FeedError as e:
            errors.append(str(e))
            snap["failed"] = True
            continue
        snap["subgames"].append(slim(sv))
        errors.append(short(f"{sg.get('PN', '')} {sg.get('TG', '')}".strip(), options(sv), sg.get("EC")))
    if any(errors):
        snap["errors"] = [e for e in errors if e]
    return snap


def snap_options(snap):
    return options(snap["game"]) + sum(options(sg) for sg in snap.get("subgames", []))


def save_snapshot(snap, folder):
    """Write {CI}.json.gz. A snapshot with failed requests doesn't replace an earlier one."""
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{snap['game'].get('CI') or snap['id']}.json.gz")
    if snap.get("failed") and os.path.exists(path):
        return None
    with gzip.open(path + ".tmp", "wt", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(path + ".tmp", path)
    return path


def load_snapshot(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        data = json.load(f)
    if "game" not in data:  # a bare GetGameZip answer or Value object
        data = {"game": data.get("Value", data), "subgames": []}
    return data


def snapshot_files(paths):
    """The snapshot files in paths (files or folders). A match saved in several folders
    ({CI}.json.gz) is taken once, from its latest snapshot."""
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, "*.json.gz")) + glob.glob(os.path.join(p, "*.json")))
        else:
            files.append(p)
    latest = {}
    for f in files:
        name = os.path.basename(f)
        key = name if re.fullmatch(r"\d+\.json(\.gz)?", name) else f
        if key not in latest or os.path.getmtime(f) > os.path.getmtime(latest[key]):
            latest[key] = f
    keep = set(latest.values())
    return [f for f in dict.fromkeys(files) if f in keep]


# ---------------------------------------------------------------- results

DAY = 86400


HOUR = 3600


def results(league_id, date_from, date_to):
    """Finished matches of a league that started between two Unix times: score, statistics
    and the real kickoff. The site takes whole hours only (HTTP 400 otherwise), at most two
    days apart and not starting in the future, so the window is widened to whole hours and
    the matches outside it are dropped."""
    lo, hi = int(date_from) // HOUR * HOUR, -(-int(date_to) // HOUR) * HOUR
    data = fetch_json("/service-api/result/web/api/v3/games", {
        "champId": league_id, "dateFrom": lo, "dateTo": hi, "lng": "en", "ref": PARTNER})
    return [it for it in data.get("items") or [] if date_from <= it.get("dateStart", date_from) < date_to]


STATS = "/service-api/statisticfeed/api/v1/Game"


def event_minute(text, half):
    """"45+2'" -> (45, 2): the minute, added time counting as 45 or 90, and the added minutes."""
    m = re.match(r"\s*(\d+)(?:\s*\+\s*(\d+))?", text or "")
    if not m:
        return None
    minute, extra = int(m[1]), int(m[2] or 0)
    end = 45 if half == 0 else 90
    if minute > end and not extra:            # "47'" in the first half: 45+2
        minute, extra = end, minute - end
    return (min(max(minute, 1), 45) if half == 0 else min(max(minute, 46), 90)), extra


def match_events(v):
    """A finished match's goals, cards, substitutions and lineups from the site's
    statistics feed, for settle.Events; None when the match has no statistics id (the odds
    feed's SGI) or the feed has no finished match with events for it. Home and away are told by the feed's
    team ids (the statistics' clId is the odds feed's O1I / O2I). Regular time only:
    events of periods 1 and 3 (the halves)."""
    if not v.get("SGI"):
        return None
    data = fetch_json(STATS, {"id": v["SGI"], "lng": "en", "ref": PARTNER})
    e = data.get("entity") or {}
    if e.get("status") != 3 or not e.get("periodEvent"):
        return None
    cl = {t.get("id"): t.get("clId") for t in data.get("teams") or []}
    t1, t2 = e.get("teamId1"), e.get("teamId2")
    if (cl.get(t1), cl.get(t2)) == (v.get("O1I"), v.get("O2I")):
        side = {t1: 0, t2: 1}
    elif (cl.get(t1), cl.get(t2)) == (v.get("O2I"), v.get("O1I")):
        side = {t1: 1, t2: 0}
    else:
        return None
    names = {p.get("id"): p.get("name") or "" for p in data.get("players") or []}
    goals, cards, subs, came_on, unknown = [], [], [], {0: set(), 1: set()}, set()
    for period in e["periodEvent"]:
        for ev in period.get("events") or []:
            team, kind = side.get(ev.get("teamId")), ev.get("type")
            player, note = names.get(ev.get("player"), ""), (ev.get("note") or "").lower()
            half = {1: 0, 3: 1}.get(ev.get("periodType"))
            when = event_minute(ev.get("minute"), half) if half is not None else None
            if kind == 2:                      # a substitution: player came on for assistants[0]
                if team is not None:
                    came_on[team].add(player)
                    if when is not None:
                        off = [names.get(a, "") for a in ev.get("assistants") or []]
                        subs.append({"team": team, "half": half, "minute": when[0], "added": when[1],
                                     "on": player, "off": off[0] if off else ""})
                continue
            if team is None or when is None:
                continue                       # extra time, penalties
            at = {"team": team, "half": half, "minute": when[0], "added": when[1], "player": player}
            if kind in (1, 7):                 # goal; own goal, credited to the team it helped
                goals.append({**at, "own": kind == 7,
                              "assists": [names.get(a, "") for a in ev.get("assistants") or []] if kind == 1 else []})
            elif kind == 3:                    # yellow card
                cards.append({**at, "red": "red" in note or "krasn" in note})
            else:
                unknown.add(kind)
    order = lambda ev: (ev["half"], ev["minute"], ev["added"])  # noqa: E731
    squads = {0: {"started": [], "came on": [], "bench": []}, 1: {"started": [], "came on": [], "bench": []}}
    for lu in e.get("lineUps") or []:
        team = side.get(lu.get("team"))
        for grp in lu.get("lineUps") or [] if team is not None else []:
            role = {1: "started", 2: "bench"}.get(grp.get("type"))
            for pl in grp.get("players") or [] if role else []:
                name = names.get(pl.get("player"), "")
                squads[team]["came on" if role == "bench" and name in came_on[team] else role].append(name)
                if any(r.get("roleId") == 3 or r.get("text") == "Goalkeeper" for r in pl.get("roles") or []):
                    squads[team].setdefault("goalkeepers", []).append(name)
    reds = [e.get("redCards1"), e.get("redCards2")]
    if t1 in side and side[t1] == 1:
        reds.reverse()
    return {"goals": sorted(goals, key=order), "squads": squads, "subs": sorted(subs, key=order),
            # an event type not read here may be a card: then the cards aren't known
            "cards": None if unknown else sorted(cards, key=order),
            "red_cards": reds if None not in reds else None}


def same_match(v, item):
    ids = v.get("O1I") in (item.get("opp1Ids") or []) and v.get("O2I") in (item.get("opp2Ids") or [])
    names = (v.get("O1", "").lower(), v.get("O2", "").lower()) == (item.get("opp1", "").lower(), item.get("opp2", "").lower())
    return ids or names


def playing_minutes(item):
    """How long a match of this format lasts at the least: the results give e-football
    formats as matchInfos "3": "2x4" (two halves of 4 minutes); football is 90."""
    m = re.fullmatch(r"(\d+)x(\d+)", str((item.get("matchInfos") or {}).get("3", "")))
    return int(m[1]) * int(m[2]) if m else 90


def find_result(v, cache):
    """The results item for a snapshot's match, or (None, why). The results list a match
    once it is over (matches in play were never seen there); a guard on its length stays."""
    s = v.get("S", 0)
    if s > time.time():
        return None, f"not started (kickoff {when(s, 0)})"
    start = (s // DAY - 1) * DAY          # midnight UTC the day before: one window per league and day
    key = (v["LI"], start)
    if key not in cache:
        cache[key] = results(v["LI"], start, start + 2 * DAY)
    found = [it for it in cache[key] if same_match(v, it) and abs(it.get("dateStart", 0) - s) <= DAY]
    if not found:
        return None, "no result yet"
    item = min(found, key=lambda it: abs(it.get("dateStart", 0) - s))
    if not item.get("status") and item.get("dateStart", 0) + playing_minutes(item) * 60 > time.time():
        return None, "still being played"
    return item, ""


# A multi-match special's count, as the odds feed (DI) and the results (dopInfo) give it:
# "5 Matches", "4 Matches, GMT 20:00", "15th Tour, 10 matches".
SPECIAL = re.compile(r"(\d+) matches(?:, GMT (\d\d):(\d\d))?", re.I)
STATS_ROUND = ". Statistics Round"


def member_league(v, cache):
    """The league a special's matches are in: its own, or for a "Statistics Round" league
    ("England. Premier League. Statistics Round") the league it is named after."""
    name = v.get("L") or ""
    if not name.endswith(STATS_ROUND):
        return v["LI"]
    if "leagues" not in cache:
        cache["leagues"] = {lg.get("L"): lg.get("LI") for lg in leagues()}
    parent = cache["leagues"].get(name[:-len(STATS_ROUND)])
    if parent is None:
        raise FeedError(f"no league named {name[:-len(STATS_ROUND)]!r} for its matches")
    return parent


def combined(item):
    """A results item that adds up other matches: a multi-match special ("Home - Away",
    dopInfo "5 Matches") or combined teams ("Liverpool/Sunderland - Chelsea/Brentford")."""
    o1 = item.get("opp1") or ""
    return bool(item.get("dopInfo")) or "/" in o1 or o1.startswith("Home")


def special_members(v, item, cache):
    """The results of the matches a multi-match special ("Home vs Away") adds up, in
    order, or (None, why). The odds feed lists them (STD: teams and kickoffs). Snapshots
    saved before that was kept go by the special's count, "5 Matches", "4 Matches, GMT
    20:00" or "15th Tour, 10 matches": the league's first so many matches from its
    kickoff, at that time if it gives one. A "Statistics Round" special's matches are in
    the league it is named after, over a whole round. settle checks that they add up to
    the special's score, half by half; on the past specials tried (Copa del Rey, League
    Cup, Premier League and its Statistics Round, ten in all) they all did."""
    league = member_league(v, cache)
    listed = v.get("STD")
    if listed:
        found = []
        for m in listed:
            game = {"LI": league, "S": m.get("O1D") or v["S"], "O1": m.get("O1", ""), "O2": m.get("O2", ""),
                    "O1I": m.get("O1I"), "O2I": m.get("O2I")}
            it, why = find_result(game, cache)
            if it is None:
                return None, f"{game['O1']} - {game['O2']}, a match of the special: {why}"
            found.append(it)
        return found, ""
    m = SPECIAL.search(v.get("DI") or item.get("dopInfo") or "")
    if not m:
        return None, "a multi-match special: the snapshot doesn't say which matches it adds up"
    n, s = int(m[1]), item.get("dateStart") or v["S"]
    at = f"{m[2]}:{m[3]}" if m[2] else None
    pool, picks, start = {}, [], (s // DAY - 1) * DAY
    for key in ((league, start + k * DAY) for k in range(6)):   # a round can run over several days
        if key not in cache:
            if key[1] > time.time():
                break
            cache[key] = results(key[0], key[1], key[1] + 2 * DAY)
        pool.update((it.get("id"), it) for it in cache[key])
        picks = sorted((it for it in pool.values() if not combined(it) and it.get("dateStart", 0) >= s
                        and (at is None or time.strftime("%H:%M", time.gmtime(it["dateStart"])) == at)),
                       key=lambda it: it["dateStart"])
        if len(picks) > n:
            break
    if len(picks) < n:
        return None, f"a multi-match special: {len(picks)} of its {n} matches have results"
    if len(picks) > n and picks[n]["dateStart"] == picks[n - 1]["dateStart"]:
        return None, "a multi-match special: can't tell which of the matches at one kickoff it adds up"
    for it in picks[:n]:
        if not it.get("status") and it.get("dateStart", 0) + playing_minutes(it) * 60 > time.time():
            return None, f"{it.get('opp1')} - {it.get('opp2')}, a match of the special: still being played"
    return picks[:n], ""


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


def print_matches(games, tz, as_json):
    if as_json:
        out = []
        for g in games:
            odds = {str(o["T"]): o["C"] for o in g.get("E", []) if o.get("G") == 1}
            out.append({"id": g.get("CI"), "feed_id": g.get("I"), "kickoff": g.get("S"),
                        "kickoff_utc": dt.datetime.fromtimestamp(g["S"], dt.timezone.utc).isoformat(),
                        "league_id": g.get("LI"), "league": g.get("L"), "home": g.get("O1"), "away": g.get("O2"),
                        "options": g.get("EC"), "subgames": g.get("SGC", 0),
                        "1x2": [odds.get("1"), odds.get("2"), odds.get("3")]})
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return
    for g in games:
        odds = {o["T"]: o["C"] for o in g.get("E", []) if o.get("G") == 1}
        x12 = " ".join(f"{odds[t]:g}" if t in odds else "-" for t in (1, 2, 3))
        subs = f" +{g['SGC']} sub-games" if g.get("SGC") else ""
        print(f"{when(g['S'], tz)}  {g.get('CI') or g['I']}  {g.get('O1')} vs {g.get('O2')}  |  {g.get('L')}"
              f"  |  1X2 {x12}  |  {g.get('EC', 0)} options{subs}")


def pick(games, args):
    """--date (a day in --tz) and --hours (kicking off within the next N hours)."""
    if args.date:
        day = dt.datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=zone(args.tz))
        lo, hi = day.timestamp(), (day + dt.timedelta(days=1)).timestamp()
        games = [g for g in games if lo <= g.get("S", 0) < hi]
    if args.hours is not None:
        now = time.time()
        games = [g for g in games if now <= g.get("S", 0) < now + args.hours * 3600]
    return games


def warn(msg):
    print(f"warning: {msg}", file=sys.stderr)


def run_snapshots(ids, folder, subgames, workers, skip_existing, listed=None):
    """listed: the match list's games by id. A snapshot kept by skip_existing gets the
    statistics id (SGI) the list gives, if it was saved without one."""
    done = total = failed = 0

    def complete(path):
        try:
            return not load_snapshot(path).get("failed")
        except (OSError, ValueError, EOFError):
            return False

    def one(event_id):
        path = os.path.join(folder, f"{event_id}.json.gz")
        if skip_existing and complete(path):
            sgi = ((listed or {}).get(event_id) or {}).get("SGI")
            old = load_snapshot(path) if sgi else None
            if old and "game" in old and not old["game"].get("SGI") and old.get("id"):
                old["game"]["SGI"] = sgi
                save_snapshot(old, folder)
                return event_id, None, "kept; added its statistics id"
            return event_id, None, "kept"
        try:
            snap = snapshot(event_id, subgames)
        except FeedError as e:
            return event_id, None, e
        saved = save_snapshot(snap, folder)
        return (event_id, snap, saved) if saved else (event_id, None, "requests failed; kept the earlier snapshot")

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for n, (event_id, snap, res) in enumerate(pool.map(one, ids), 1):
            if snap is None:
                failed += not str(res).startswith("kept")
                print(f"[{n}/{len(ids)}] {event_id}: {res}")
                continue
            v, count = snap["game"], snap_options(snap)
            done, total = done + 1, total + count
            extra = f"  [{'; '.join(snap['errors'])}]" if snap.get("errors") else ""
            print(f"[{n}/{len(ids)}] {event_id} {v.get('O1')} vs {v.get('O2')}  {when(v['S'], 0)}  "
                  f"{count} options ({options(v)} match + {len(snap['subgames'])} sub-games){extra}")
    print(f"saved {done} matches, {total} options, in {folder}" + (f"; {failed} failed" if failed else ""))


def option_label(names, row, v):
    tpl = names.group(row["G"]) if names else None
    otpl = tpl and tpl["M"].get(str(row["T"]))
    if not otpl:
        return f"G={row['G']} T={row['T']} P={row['P']}"
    return f"{tpl['N']}: " + outcome_name(row["G"], row["T"], otpl, row["P"], "", v.get("O1", "^1^"), v.get("O2", "^2^"))


def run_settle(args):
    files = snapshot_files(args.paths)
    if not files:
        raise SystemExit("no snapshot files found")
    if (args.score or args.goals) and len(files) > 1:
        raise SystemExit("--score and --goals settle one snapshot at a time")
    goals = settle.parse_goals(args.goals) if args.goals else None
    names = Names() if args.show != "none" or args.json else None
    cache, report, totals = {}, [], {}
    for path in files:
        snap = load_snapshot(path)
        v = snap["game"]
        head = f"{v.get('CI') or v.get('I')}  {v.get('O1')} vs {v.get('O2')}  ({v.get('L')})"
        if args.score:
            item = {"score": args.score, "dateStart": v.get("S"),
                    "subGame": [{"title": t.split("=", 1)[0], "score": t.split("=", 1)[1]} for t in args.stat]}
            why = ""
        else:
            try:
                item, why = find_result(v, cache)
            except FeedError as e:
                item, why = None, str(e)
        if item is None:
            print(f"{head}\n  {why}")
            report.append({"id": v.get("CI"), "home": v.get("O1"), "away": v.get("O2"), "status": why})
            continue
        events, note = None, ""
        if not args.score and (v.get("STD") or SPECIAL.search(item.get("dopInfo") or "")):
            try:
                members, why = special_members(v, item, cache)
            except FeedError as e:
                members, why = None, f"a multi-match special: {e}"
            item = dict(item, members=members) if members else dict(item, members_why=why)
            note = f"a multi-match special of {len(members)} matches: " + ", ".join(
                f"{it.get('opp1')} - {it.get('opp2')} {it.get('score')}" for it in members) if members else why
        if not args.score and goals is None and not args.no_events and v.get("SGI"):
            try:
                events = match_events(v)
                note = "match events: none for this match" if events is None else \
                    f"match events: {len(events['goals'])} goals" + \
                    (f", {len(events['cards'])} cards" if events["cards"] is not None else "")
            except FeedError as e:
                note = f"match events: {e}"
        try:
            out = settle.settle_snapshot(snap, item, goals, events)
        except ValueError as e:
            if events is None:
                raise SystemExit(str(e))
            out = settle.settle_snapshot(snap, item, goals)
            events, note = None, f"match events left out: they don't add up to the result ({e})"
        played = item.get("dateStart") or v["S"]
        shift = (played - v["S"]) // 60
        moved = f", played {when(played, args.tz)}" + (f" ({shift:+d} min)" if shift else "") if played != v["S"] else ""
        print(f"{head}\n  kickoff {when(v['S'], args.tz)}{moved}  |  result {out['result']}"
              + (f"  |  {item['status']}" if item.get("status") else ""))
        if note:
            print(f"  {note}")
        if out["problem"]:
            print(f"  not settled: {out['problem']}")
            continue
        counts = settle.summary(out["rows"])
        for k, n in counts.items():
            totals[k] = totals.get(k, 0) + n
        print(f"  {len(out['rows'])} options: " + ", ".join(f"{counts[k]} {k}" for k in settle.SETTLED + (settle.OPEN,) if k in counts))
        for row in out["rows"]:
            if args.show == "all" or (args.show == "open" and row["status"] == settle.OPEN):
                reason = f"  ({row['reason']})" if row["reason"] else ""
                print(f"    [{row['game']}] {option_label(names, row, v)}  @ {row['C']}  -> {row['status']}{reason}")
        if args.json:
            for row in out["rows"]:
                row["name"] = option_label(names, row, v)
        report.append({"id": v.get("CI"), "home": v.get("O1"), "away": v.get("O2"), "league": v.get("L"),
                       "kickoff": v["S"], "played": played, "result": out["result"], "counts": counts,
                       "events": events, "rows": out["rows"],
                       **({"matches": [{"home": it.get("opp1"), "away": it.get("opp2"), "result": it.get("score")}
                                       for it in item["members"]]} if item.get("members") else {})})
    if len(files) > 1:
        settled = sum(1 for r in report if "rows" in r)
        print(f"{len(files)} snapshots, {settled} with a result" + (": " if totals else "")
              + ", ".join(f"{totals[k]} {k}" for k in settle.SETTLED + (settle.OPEN,) if k in totals))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False)
        print(f"wrote {args.json}")


def main():
    global GAP
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gap", type=float, default=GAP,
                    help=f"seconds between two requests (default {GAP:g}): the site answers bursts with HTTP 429")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("leagues", help="every football league with upcoming matches")
    p = sub.add_parser("matches", help="upcoming matches with kickoff, 1X2 and option counts")
    p.add_argument("league_id", type=int, nargs="*", help="leagues (default: all)")
    p.add_argument("--date", help="only matches kicking off on this day (YYYY-MM-DD, in --tz)")
    p.add_argument("--hours", type=float, help="only matches kicking off within the next N hours")
    p.add_argument("--tz", type=float, default=EAT, help="hours from UTC for kickoff times (default 3, EAT)")
    p.add_argument("--json", action="store_true", help="print JSON")
    p.add_argument("--workers", type=int, default=2, help="parallel requests (default 2)")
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
    p = sub.add_parser("snapshot", help="save every option of matches (and their sub-games) for settling")
    p.add_argument("event_id", type=int, nargs="*", help="match ids (CI) to save")
    p.add_argument("--all", action="store_true", help="every upcoming match (or of --league / --date)")
    p.add_argument("--league", type=int, action="append", default=[], help="with --all: only this league")
    p.add_argument("--date", help="with --all: only matches kicking off on this day (YYYY-MM-DD, in --tz)")
    p.add_argument("--hours", type=float, help="with --all: only matches kicking off within the next N hours")
    p.add_argument("--tz", type=float, default=EAT, help="hours from UTC for --date (default 3, EAT)")
    p.add_argument("--out", default="snapshots", help="folder for the snapshot files (default snapshots)")
    p.add_argument("--no-subgames", action="store_true", help="only the match itself (one request per match)")
    p.add_argument("--skip-existing", action="store_true", help="keep snapshots already saved in full")
    p.add_argument("--workers", type=int, default=2, help="parallel requests (default 2)")
    p = sub.add_parser("results", help="a league's finished matches with scores and statistics")
    p.add_argument("league_id", type=int)
    p.add_argument("--date", help="day the matches started (YYYY-MM-DD, in --tz; default today)")
    p.add_argument("--tz", type=float, default=EAT, help="hours from UTC (default 3, EAT)")
    p.add_argument("--stats", action="store_true", help="also print the statistics (corners, cards, ...)")
    p = sub.add_parser("settle", help="settle every option of saved snapshots from the results")
    p.add_argument("paths", nargs="+", help="snapshot files or folders")
    p.add_argument("--show", choices=("none", "open", "all"), default="none",
                   help="list the options: all, only the unsettled ones, or none (default)")
    p.add_argument("--score", help='settle on this score instead of the site\'s result, e.g. "2:1 (1:0,1:1)"')
    p.add_argument("--stat", action="append", default=[], metavar="TITLE=SCORE",
                   help='with --score: a statistic, e.g. "Corners=7:1 (4:1,3:0)"')
    p.add_argument("--goals", help="goal minutes in order, e.g. h12,a40,h90+2: settles the minute markets too")
    p.add_argument("--no-events", action="store_true",
                   help="don't fetch the match events (goals, cards, lineups) from the statistics feed")
    p.add_argument("--tz", type=float, default=EAT, help="hours from UTC for kickoff times (default 3, EAT)")
    p.add_argument("--json", help="also write every settled option to this JSON file")
    args = ap.parse_args()
    GAP = max(0.0, args.gap)
    try:
        run(args)
    except FeedError as e:
        raise SystemExit(str(e))


def run(args):
    if args.cmd == "leagues":
        for lg in sorted(leagues(), key=lambda x: x.get("L", "")):
            print(f"{lg['LI']}\t{lg.get('GC', 0)}\t{lg.get('L', '')}")
    elif args.cmd == "matches":
        games = pick(all_matches(args.league_id or None, args.workers, warn), args)
        print_matches(games, args.tz, args.json)
        if not args.json:
            print(f"{len(games)} matches, {sum(g.get('EC', 0) for g in games)} options without sub-games",
                  file=sys.stderr)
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
    elif args.cmd == "snapshot":
        ids, listed = list(args.event_id), {}
        if args.all:
            games = pick(all_matches(args.league or None, args.workers, warn), args)
            listed = {g.get("CI") or g["I"]: g for g in games}
            ids += [g.get("CI") or g["I"] for g in games if g.get("S", 0) > time.time()]
        if not ids:
            raise SystemExit("give match ids, or --all")
        run_snapshots(ids, args.out, not args.no_subgames, args.workers, args.skip_existing, listed)
    elif args.cmd == "results":
        day = dt.datetime.strptime(args.date, "%Y-%m-%d") if args.date else dt.datetime.now(zone(args.tz))
        start = day.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=zone(args.tz)).timestamp()
        items = results(args.league_id, start, start + DAY)
        for it in sorted(items, key=lambda it: it.get("dateStart", 0)):
            extra = f"  |  {it['status']}" if it.get("status") else ""
            extra += f"  |  {it['dopInfo']}" if it.get("dopInfo") else ""
            print(f"{when(it.get('dateStart', 0), args.tz)}  {it.get('opp1')} vs {it.get('opp2')}  "
                  f"{it.get('score')}{extra}")
            if args.stats:
                for sg in it.get("subGame") or []:
                    if settle.parse_score(sg.get("score")):
                        print(f"    {sg.get('title')}: {sg.get('score')}")
        print(f"{len(items)} finished matches", file=sys.stderr)
    elif args.cmd == "settle":
        run_settle(args)
    else:
        v = game(args.event_id, args.live, args.tab)
        if args.json:
            print(json.dumps(v, ensure_ascii=False, indent=1))
        else:
            only = {int(g) for g in args.group.split(",")} if args.group else None
            names = Names(style="short" if args.short else "full") if args.all or only else None
            print_game(v, args.timing, names, only)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:  # output piped into head and the like
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(1)
