# 1xbet.et football API endpoints: findings

Last updated 2026-12-15. Every endpoint marked "verified" was called successfully on that date.

## Working pipeline

```
/en/line/football                     (HTML)  top leagues + link to a match page
/en/line/football/{matchUrl}          (HTML)  footer lists all ~207 football leagues
/en/line/football/{leagueId}-{slug}   (HTML)  upcoming matches of one league, with ids
/en/live/football                     (HTML)  football matches in play, with ids
/service-api/LineFeed/GetGameZip      (JSON)  one pre-match game: all markets and odds
/service-api/LiveFeed/GetGameZip      (JSON)  one live game: odds + score + clock
```

`tools/football_feed.py` wraps all of this (standard library only):

```bash
python3 tools/football_feed.py leagues          # 207 lines: id <tab> name
python3 tools/football_feed.py matches 105759   # England. Championship
python3 tools/football_feed.py live
python3 tools/football_feed.py game 399952743
python3 tools/football_feed.py game <live id> --live
```

## Feed parameters (required)

| Param | Value | Where it comes from |
|---|---|---|
| `partner` | `232` | Site config `-1000` ("ref") |
| `gr` | `658` | Site config `-1001` (group id; also the analytics `projectId`) |
| `lng` | `en` | Language |

The site config is public JSON, and the page requests it itself (the
`get?groups=...` request in the original screenshot):

```bash
curl -s --compressed 'https://1xbet.et/bff-api/config/group/get?groups=b.core,d.core&lang=en'
```

Other useful keys in it:
- `-1010`: whence = `55`
- `-1012`: visitor geo `{code, id}`, detected from the caller's IP. The cloud server got `us` / `153`.
- `-1008`: currency
- `-1005`: paths of UI text dictionaries
- `669`: CDN `https://v3.traincdn.com`

The site's JS builds feed params with these names: `ref`, `partner`, `lng`,
`country`, `fcountry`, `whence`, `gr`, `group`, `groupId`.

## Verified endpoints

### HTML pages (ids for leagues and matches)

These are server-rendered and can be parsed with regexes; see `links()` in the tool.

| Page | What it gives |
|---|---|
| `/en/line/football` | Top 5 leagues and some top matches |
| any match page, e.g. `/en/line/football/119237-england-league-cup/384802768-manchester-city-bradford-city` | Footer with **all ~207 football leagues**: `href="/en/line/football/{leagueId}-{slug}"` and name |
| `/en/line/football/{leagueId}-{slug}` (`/en/line/football/{leagueId}` also works) | That league's matches: `href="/en/line/football/{leagueId}-{slug}/{matchId}-{slug}"` |
| `/en/live/football` | Live matches: `href="/en/live/football/{leagueId}-{slug}/{matchId}-{slug}"` (10 at test time) |

The pages also link other sports with the same URL scheme (`/en/line/basketball`,
`/en/line/ice-hockey`, ...), but I only tested football.

### Pre-match odds: `LineFeed/GetGameZip`

```bash
curl -s --compressed 'https://1xbet.et/service-api/LineFeed/GetGameZip?id=399952743&lng=en&partner=232&gr=658&isSubGames=true&GroupEvents=true&countevents=250&grMode=4&marketType=1'
```

`id` is the match id from the page URL. It was verified with 384802768 (Man City vs
Bradford, 1X2 1.195/9.1/14.5) and 399952743 (West Brom vs Sheffield Utd,
1.89/3.44/3.99). An earlier test with `partner=658` and no `gr` also returned data.

### Live odds and score: `LiveFeed/GetGameZip`

Same parameters, with `LiveFeed` in place of `LineFeed` and the id from `/en/live/football`.
Verified with 779844161 (Levski Sofia vs Ludogorets, 1–1 at half-time) and
779858359 (Al-Ahli Jeddah vs Al Ettifaq).

Live games have no `CI`: their URL id is the feed id `I`.

### Response fields

Responses are `{"Success", "Error", "ErrorCode", "Value": {...}}`.
A sample is in `samples/GetGameZip_384802768.json`.

| Field | Example | Meaning |
|---|---|---|
| `I` | 769097739 | Feed game id (the URL id for live games) |
| `CI` | 384802768 | Constant id, used in pre-match URLs (missing on live games) |
| `SI` / `SN` | 1 / Football | Sport |
| `LI` / `L` | 119237 / England. League Cup | League id and name |
| `CN` / `COI` | England / 231 | Country of the league |
| `O1`, `O1I` / `O2`, `O2I` | Manchester City, 1994 / ... | Teams and team ids |
| `S` | 1797364800 | Kick-off, Unix seconds UTC (the site shows UTC+3) |
| `EC` | 1323 | Number of outcomes |
| `MIS` | `[{K, V}]` | Match info: K=1 round, K=2 venue, K=9 temperature, K=11 country |
| `GE` | `[{G, GS, E: [[outcome]]}]` | Markets grouped by `G` |
| `SG` | `[{I, CI, PN, TG, ...}]` | Sub-games: halves, corners, player duels, ... |
| `SC` (live) | `{"FS": {"S1": 1, "S2": 1}, "PS": [...], "CP": 2, "CPS": "Half-time", "TS": 2700}` | Score: `FS` full score (a zero side is omitted), `PS` per period, `CP` current period, `CPS` status text, `TS` elapsed seconds |

Each outcome is `{T: type, C: odds, CV: odds as text, P: line, CE: 1 on the main line, G, GS}`.
`P` is left out when the line is 0, just as zero scores are left out of `SC.FS`.
Line markets (totals, handicaps) have one column per side in `E`, aligned by line.

### Market codes

These are inferred from the odds on two pre-match games and one live game. The
site's name dictionary wasn't reachable (see below).

| `G` | Market | `T` codes | Evidence |
|---|---|---|---|
| 1 | 1X2 | 1 home, 2 draw, 3 away | Three single outcomes matching the page's win probabilities |
| 8 | Double chance | 4 = 1X, 5 = 12, 6 = X2 | Man City–Bradford 1.031 / 1.092 / 5.3, consistent with its 1X2 |
| 17 | Total goals | 9 Over, 10 Under (`P` = line) | Over 0.5 at 1.001 for Man City–Bradford |
| 2 | Handicap | 7 home, 8 away (`P` = handicap) | Home −5.5 at 11.6, away +5.5 at 1.001; ±0 matches draw-no-bet |
| 15 | Home team total | 11 Over, 12 Under | Man City over 1.5 at 1.18 |
| 62 | Away team total | 13 Over, 14 Under | Bradford over 0.5 at 1.78 |
| 136 | Correct score | 731 (3786 probably "any other") | `P` = home + away/1000: 1.001 = 1:1, 0.002 = 0:2, no `P` = 0:0. 0:0 at 11.6 matches "no 1st goal" in G=20 |
| 20 | Which team scores goal N | 388 home, 389 away, 390 no such goal (`P` = goal number) | "No 2nd goal" 7.44 = Under 1.5 (G=17) 7.44; "no 1st goal" 11.6 = 0:0 |
| 19 | Both teams to score | 180 Yes, 181 No (confirmed); 11273 / 11274 with `P=2` is a second yes/no line, not yet named | Brentford–Newcastle: Yes 1.51, No 2.42. The `P=2` line (3.715 / 1.235) isn't 1st-half BTTS, which the 1st-half sub-game prices at 3.48 / 1.27 |
| 8863 | Short correct-score list (up to 3:3) | 8617 score (`P` as in G=136), 8618 probably "any other score" | Every score has the same price as G=136, in the full match and in the 1st-half sub-game |
| 104 | How goal N is scored | 818 shot (1.32), 819 header (5.1), 821 penalty (7.9), 2488 no goal (11.6); 820 (35) and 822 (22) are own goal and free kick, order unconfirmed (`P` = goal number) | Brentford–Newcastle, `P=1`. "No goal" 11.6 = 0:0 in G=136 |
| 11581 | Probably a 1X2 variant | 16684 / 16685 / 16686 | 1.147 / 9.1 / 14, close to G=1 |
| 100 | Probably to qualify (cup tie) | 794 home, 795 away | 1.09 / 7.4 on a League Cup match |

Seen but not yet named: 11212 (9 outcomes in three triples, T 15770–15778, last triple has `P=2`) and 11412 (12 outcomes, T 16258–16269, half with `P=2`).

Still unmapped: 2663, 3559, 3561, 99, 2854, 8427, 8429, 14, 96, 9,
11, 2422, 2424 and 27. The site's own market names are listed under "UI text
dictionaries".
`tools/football_feed.py game` prints the named markets at their main line.

## Not working (HTTP 406)

These return `feed/NotAcceptableException`. The methods do exist: a made-up method
name returns 404 instead. They still fail with the site's own `partner=232&gr=658`
plus every variant tried (`country=153`, `tf`/`tz`, `whence`/`fcountry`, `gr=285`,
`ref=`):

- `LineFeed/GetChampsZip?sport=1&...`: league list
- `LineFeed/Get1x2_VZip?sports=1&...` or `?champs={leagueId}`: match lists with main odds
- `LineFeed/GetSportsShortZip?sports=1&...`: sports tree

The HTML pages above already cover the same data (league ids and match ids), so these
aren't needed for the pipeline. To make them work, get the exact request (query and
headers) from a browser capture: DevTools → Network → Keep log → reload → right-click
→ **Save all as HAR (sanitized)**.

## Still to do

- Name the remaining market codes. The site's name dictionaries are reachable
  (see "UI text dictionaries" below), but they key market names by slug, not by
  the feed's numeric `G`. The `G`-to-slug mapping lives in the betting-app JS,
  which hasn't been obtained. Alternatives: compare odds with the match page in a
  browser, or use a HAR capture, which includes the betting-app bundle URLs.

## UI text dictionaries (verified)

- Index of all 212 dictionaries: `GET /translation-api/by-lang/en`. The
  `data.attributes.dictionaryMap` field is a JSON string mapping id → path.
  The same paths are in config `-1005`.
- File: `GET /genfiles/web-app-v2/{path}`, for example
  `/genfiles/web-app-v2/dictionaries/v2_betting/en/dictionary_47774d7fc27e433bac6f0e2373ad133a.json`.
  Hashes change with each release, so read the index first.
- `v2_betting` holds the site's market-group names (`v2_betting_base_groups_*`, 94
  across all sports and games). Football ones include 1x2, Double chance,
  Handicap, Individual Total 1/2, Both to score / GG/NG, Correct Score, 1X2&O/U,
  GG&O/U, 12&GG/NG, 1/2&Goals and Who will score. `main` holds labels such as
  "Both Teams To Score – Yes/No".
- Check whether live odds updates are pushed over a WebSocket (browser capture,
  Socket tab).
