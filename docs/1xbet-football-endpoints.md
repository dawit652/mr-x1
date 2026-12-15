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
| 19 | Probably both teams to score | 180 / 181 (yes/no order unconfirmed) | Two outcomes near evens |

Still unmapped: 11581, 100, 11212, 11412, 20, 104, 8863, 136, 2663, 3559, 3561, 99,
2854, 8427, 8429, 14, 96, 9, 11, 2422, 2424 and 27.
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

- Name the remaining market codes. The UI dictionaries are listed in config `-1005`
  (for example `dictionaries/v3_game/en/dictionary_37d5...json`). They are not
  served from 1xbet.et itself: `/genfiles/dictionaries/...` returns 404 and
  `/dictionaries/...` redirects. They are probably on the CDN in config `669`,
  `v3.traincdn.com`, which needs that host allowed in the environment. They may
  only hold UI text, not market names.
- Check whether live odds updates are pushed over a WebSocket (browser capture,
  Socket tab).
