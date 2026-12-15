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
curl -s --compressed 'https://1xbet.et/service-api/LineFeed/GetGameZip?id=399952743&lng=en&partner=232&gr=658&isSubGames=true&GroupEvents=true&countevents=2000&grMode=4&marketType=1'
```

`countevents` caps the outcomes returned. At 250 a Premier League game returned 14
groups. At 2000 it returned all 198 groups (1,166 outcomes, matching `EC`). Keep
`grMode=4`: `grMode=2` renumbers the groups, so the `G` codes here no longer apply.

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
| 19 | Both teams to score | 180 Yes, 181 No; 11273 Yes / 11274 No with `P=N` = each team scores N+ goals | Yes matches the goal model within sd 0.008 over 20 matches. `P` = 2, 3, 4 all occur; the 2+ reading fits best (sd 0.04) |
| 8863 | Short correct-score list (up to 3:3) | 8617 score (`P` as in G=136), 8618 probably "any other score" | Every score has the same price as G=136, in the full match and in the 1st-half sub-game |
| 104 | How goal N is scored | 818 shot (1.32), 819 header (5.1), 821 penalty (7.9), 2488 no goal (11.6); 820 (35) and 822 (22) are own goal and free kick, order unconfirmed (`P` = goal number) | Brentford–Newcastle, `P=1`. "No goal" 11.6 = 0:0 in G=136 |
| 11581 | 1X2 at a higher margin | 16684 home, 16685 draw, 16686 away | Same probabilities as G=1 (sd 0.02–0.04 over 20 matches), overround 5.3% against G=1's 1.5% |
| 100 | Probably to qualify (cup tie) | 794 home, 795 away | 1.09 / 7.4 on a League Cup match |
| 11212 | Result & both teams to score | Yes: 15770 home win, 15772 draw, 15771 away win. No (the complement): 15773, 15775, 15774. With `P=N` (15776–15781): the same, with each team scoring N+ | Each of the six base outcomes fits within sd 0.004–0.07 over 20 matches. "No" is "not (result and both score)", e.g. 15773 = X2 or no BTTS |
| 11412 | Double chance & both teams to score | Yes: 16259 1X, 16258 12, 16260 X2. No (the complement): 16262, 16261, 16263. `P=N` variant 16264–16269 | Fits within sd 0.007–0.019 over 20 matches |
| 14 | Total goals odd/even | 182 Even, 183 Odd | sd 0.016 over 7 live matches |
| 91 | Home team goals odd/even | 755 Even, 757 Odd | 3 live matches |
| 92 | Away team goals odd/even | 766 Even, 767 Odd | 3 live matches |
| 99 | Asian total | 3827 Over, 3828 Under (`P` = line, quarter lines split the stake) | Settled as Asian lines: margin 1.03–1.09, sd ≤ 0.05 over 28 live prices |
| 2854 | Asian handicap | 3829 home, 3830 away (`P` = that team's handicap) | margin 1.07, sd 0.04–0.05 |
| 8427 | Home team Asian total | 7778 Over, 7779 Under | sd ≤ 0.05 |
| 8429 | Away team Asian total | 7780 Over, 7781 Under | sd ≤ 0.04 |
| 27 | 3-way (European) handicap | 425 draw with home handicap `P` (home + P = away), 426 away (home + P < away), both confirmed; 424 home by elimination | Draw: sd 0.08 over 24 prices. The win sides fit loosely, which is expected for long odds |
| 87 | Total goals: exactly / under / over N | 741 exactly `P`, 743 under `P`, 739 over `P` | Pre-match: over sd 0.03–0.04, exactly 0.01–0.04 over 20 games. The live fit was looser |
| 88 | Home team goals: exactly / under / over N | 751 exactly, 753 under, 749 over | Over confirmed on pre-match games (sd < 0.03) |
| 89 | Away team goals: exactly / under / over N | 764 exactly, 765 under, 763 over | All three confirmed on pre-match games (sd < 0.03) |
| 9 | Another goal in the match (live) | 215 Yes, 178 No | 2 live matches |
| 11 | Half-time / full-time | 15–23 = 1/1, 1/X, 1/2, X/1, X/X, X/2, 2/1, 2/X, 2/2; 2858 and 2859 are extras (1H 1 & 2H 2, 1H 2 & 2H 1) | 1/1, X/1, X/2 and 2/2 fit within sd 0.011–0.036 over 20 pre-match games; the long-odds outcomes fit the same order |
| 154 | Away team scores the next goal? | 477 Yes, 475 No (the two always sum to about 1.08); 476 unknown | 477 fits the goal model within sd 0.028 over 5 live matches |

| 18 | Highest-scoring half | 188 1st half, 189 equal, 190 2nd half | sd 0.011–0.019 over 20 pre-match games |
| 32 | Goal in both halves | 478 Yes, 479 No | sd 0.012 |
| 43 | Home team wins at least one half | 504 Yes, 505 No | sd 0.011 |
| 44 | Away team wins at least one half | 506 Yes, 507 No | sd 0.019 |
| 71 | 1st-half result & 2nd-half result | 669 1/1, 668 1/X, 667 1/2, 666 X/1, 665 X/X, 673 X/2, 671 2/1, 672 2/X, 670 2/2 | sd 0.011–0.043, except X/X (665), which is left over by elimination |
| 2422 | Home team's highest-scoring half | 2808 1st, 2809 equal, 2810 2nd | 2 of 3 fit within sd 0.03 |
| 2424 | Away team's highest-scoring half | 2811 1st, 2812 equal, 2813 2nd | sd < 0.03 |
| 2663 | Home win or 1X & total | 196 W1 & under `P`, 197 W1 & over, 198 1X & under, 199 1X & over; 206–209 are their "No" sides (e.g. 206 = X2 or over) | sd 0.01–0.03 |
| 2665 | Away win or X2 & total | 191 W2 & under, 192 W2 & over, 193 X2 & under, 194 X2 & over; 211–214 are the "No" sides | sd 0.01–0.05 |
| 2667 | Draw & total | 201 X & under, 203 X & over; 202 and 204 are the "No" sides | sd 0.01–0.03 |
| 2444 | Both teams to score & total | 3523 BTTS & over `P`, 3525 BTTS & under; 3524 and 3526 are the "No" sides | sd 0.01–0.02 |
| 858 | No BTTS & total | 1820 no BTTS & under `P`, 1822 no BTTS & over; 1821 and 1823 are the "No" sides | sd ≤ 0.02 |
| 2866 / 2867 | Away / home team to score | 205 away Yes, 200 No; 210 home Yes, 195 No | sd 0.03 |
| 3309 / 3311 | Home / away team scores exactly `P` | 4555 / 4563 Yes; 4556 / 4564 No | sd 0.01–0.02 |
| 9939 | Total goals exactly `P` | 4548 exactly `P` (others in the group unclear) | sd 0.01–0.03 |
| 6681, 10037, 10038 | Team scores in both halves | 5194 and 486 home Yes; 488 away Yes; the other outcome in each is No | sd 0.02–0.03 |
| 10161 | Draw: yes/no | 179 Yes, 216 No | 216 fits "no draw" within sd 0.02 |
| 303 / 305 | Probably the result / double chance at minute `P` (`P` = 15, 30, 60, 75) | 1189 / 1190 / 1191 = 1 / X / 2; 1192 / 1193 / 1194 = 1X / 12 / X2 | They fit the half-time and 2nd-half results with sd 0.01–0.03, which a model with no minute-level detail can't tell apart from "at minute P" |
| 763 | Probably both teams to score by minute `P` | 1503 Yes, 1504 No | Same caveat as 303 |

The pre-match sample used 21 matches from 7 leagues. Each was checked against a Poisson goal model fitted to its own 1X2 and totals, splitting the match 45/55 between halves. The live checks used the live matches available at the time, with the model fitted from the current score. `sd` is the spread of log(implied ÷ model) across matches: a small, steady spread means the name fits.


Still unmapped (a full pre-match game has about 200 groups; these are the ones seen often): 3559, 3561, 12 and 13 (`P` = minute range, e.g. 16.03 = minutes 16–30), 34, 49, 60, 73, 75, 104's own goal / free kick pair, 281/283 (`P` 9.5/10.5), 2412/2414/2416, 2876/2878/2888/2890/9107 (`P` is a score), 9151/9152/9346/9380/9381 (minute ranges), the 10032–10108 two-way specials, and 96 and 309 (`P` looks like a minute range), 852, 854, 2987/2989, 2422, 2424, and the live-only codes seen once (18, 44, 49, 60, 1032, 3309, 3311, 7961, 9429, 9913, 9939, 10044, 10045, 10106, 10161, 10190). The site's own market names are listed under "UI text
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
