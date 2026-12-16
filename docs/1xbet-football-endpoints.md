# 1xbet.et football API endpoints: findings

Last updated 2026-12-16. Every endpoint marked "verified" was called successfully on that date.

## Working pipeline

```
/service-api/LineFeed/GetChampsZip    (JSON)  every football league, with its match count (country=213)
/service-api/LineFeed/Get1x2_VZip     (JSON)  a league's matches: kickoff, teams, 1X2, option count (max 50)
/en/line/football/{leagueId}          (HTML)  every match id of a league (for leagues past 50)
/en/live/football                     (HTML)  football matches in play, with ids
/service-api/LineFeed/GetGameZip      (JSON)  one pre-match game: all markets and odds
/service-api/LiveFeed/GetGameZip      (JSON)  one live game: odds + score + clock
/service-api/result/web/api/v3/games  (JSON)  finished matches: score by half, statistics, real kickoff
/service-api/statisticfeed/api/v1/Game (JSON) one match by statistics id (SGI): goals, cards, lineups
```

`tools/football_feed.py` wraps all of this (standard library only). Settlement is in
`tools/settle.py`, described in [settlement.md](settlement.md):

```bash
python3 tools/football_feed.py leagues          # 241 lines: id <tab> matches <tab> name
python3 tools/football_feed.py matches          # all 2,289 upcoming matches, by kickoff (EAT and UTC)
python3 tools/football_feed.py matches 105759   # England. Championship
python3 tools/football_feed.py matches --date 2026-12-19 --tz 0   # one day, kickoff in UTC
python3 tools/football_feed.py live
python3 tools/football_feed.py snapshot --all --out snaps         # every option of every match, sub-games too
python3 tools/football_feed.py results 119237 --date 2026-12-15 --stats
python3 tools/football_feed.py settle snaps --json settled.json
python3 tools/football_feed.py game 399952743
python3 tools/football_feed.py game 399952743 --timing   # adds goal-timing markets
python3 tools/football_feed.py game 399952743 --tab 12     # one market tab (Result + Total)
python3 tools/football_feed.py game 399952743 --all        # every market, with the site's names
python3 tools/football_feed.py game 399952743 --group 17,9404
python3 tools/football_feed.py names 9404 9406             # the site's names for market groups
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

### League and match lists: `GetChampsZip`, `Get1x2_VZip` (verified 2026-12-16)

Both answer only with the site's own country, `country=213` (Ethiopia). Any other
country, the cloud server's own geo 153 included, or a missing `country`, gives HTTP 406.

```bash
curl -s --compressed 'https://1xbet.et/service-api/LineFeed/GetChampsZip?sport=1&lng=en&country=213&partner=232&gr=658'
curl -s --compressed 'https://1xbet.et/service-api/LineFeed/Get1x2_VZip?sports=1&champs=88637&count=50&lng=en&mode=4&country=213&partner=232&getEmpty=true&gr=658'
```

- `GetChampsZip`: 241 football leagues, each with `LI` (id), `L` (name), `GC` (number of
  matches), `SI`/`SN` (sport), `CI`, `CHIMG`.
- `Get1x2_VZip`: one league's matches in kickoff order, as list items:
  - `I`, `CI`, `S` (kickoff, Unix UTC);
  - `O1`/`O2` and `O1I`/`O2I` (teams and team ids), `L`/`LI`;
  - `E` (the main outcomes, with `G`), `AE`, `WP` (win probabilities);
  - `EC` (option count of the match), `SGC` (number of sub-games), `MIS` (round, venue).
- It returns 50 matches at most, whatever `count` asks for. Every paging parameter tried
  gives 406: `tf`, `tz`, `skip`, `offset`, `page`, `from`, `start`, `partOfDay`,
  `dateFrom`, `gameNumber`, `virtualSports`, `cyberFlag`, `antisports`. `champs` takes
  one league at a time.
- Only the 10 "Alternative Matches" leagues pass 50 (up to 117 matches). Their HTML page
  lists every match id. `GetGameZip` with `countevents=1` (about 1 KB) then gives each
  missing match's kickoff, teams, 1X2, `EC` and `SG`. Every `SG` entry has its own `EC`.
- `GetSportsShortZip?sports=1&...&country=213` also answers (46 sports).
- On 2026-12-16 the lists gave 2,289 matches with 944,375 options. 10 matches were
  listed without odds (betting not open yet).
- The list's `EC` counts the match only. A sub-game's options are in its `SG` entry or
  its own `GetGameZip`.

### Results: `result/web/api/v3/games` (verified 2026-12-16)

```bash
curl -s --compressed 'https://1xbet.et/service-api/result/web/api/v3/games?champId=119237&dateFrom=1797292800&dateTo=1797465600&lng=en&ref=232'
```

- `champId` is the league `LI`. `dateFrom`/`dateTo` are Unix seconds and must fall on
  **whole hours**. A time off the hour gives HTTP 400, and so do:
  - a window longer than 2 days;
  - a window starting in the future (it may end in the future);
  - adding `gr` or `country`.
- `items`: one per finished match.
  - `id` (the results' own id, not the feed `I`), `champId`, `champName`;
  - `opp1`/`opp2` and `opp1Ids`/`opp2Ids` (the feed's `O1I`/`O2I`);
  - `dateStart`: the real kickoff;
  - `score`, `status` (e.g. "Match canceled"), `dopInfo` ("5 Matches" on specials over
    several matches);
  - `subGame` `[{title, score}]`, `countSubGame`, `matchInfos`.
- `score` is "2:1 (1:0,1:1)" or "10:11(4:4,6:7)": the final score, then each period.
  A cancelled match reads "0:0 (0:0)" with status "Match canceled".
- After extra time the periods are the halves, extra time (one period), and the penalty
  shoot-out as 1:0 or 0:1 for its winner. The final score counts the shoot-out too.
  - Zamora–Valladolid "1:0 (0:0,0:0,1:0)": won in extra time, no fourth period.
  - Rayo Majadahonda–Mallorca "2:1 (0:0,0:0,1:1,1:0)": 1:1 in extra time, home won the
    shoot-out. Sub-games "Extra-Time" 1:1 (0:1,1:0) and "Penalty Shootout" 4:3 (4:3).
  - Antequera–Villarreal "2:1 (0:1,1:0,0:0,1:0)": 1:1, 0:0 in extra time ("Extra-Time"
    0:0 (0:0,0:0)), Antequera won on penalties ("Penalty Shootout" 4:2 (4:2)).
  - Liverpool–Chelsea, League Cup "2:1 (1:1,0:0,0:0,1:0)": that cup has no extra time,
    yet its period reads 0:0; there is no "Extra-Time" sub-game, and "Penalty
    Shootout" reads 6:5.
  - Extra-time statistics have their own titles, e.g. "Corners. Extra-Time".
- `subGame` statistics come as scores with halves: Corners, Yellow Cards, Shots On
  Target, Offsides, Fouls, Posts and Crossbars, Substitutions, Goal kicks, Throw-ins,
  Shots Towards The Goal, VAR Checks, Saves, Medical Team. Ball Possession is one
  figure, e.g. "34:66 (34:66)".
- Others are text only:
  - "Accumulator Outcomes": "Goals: 5 Corners: 8 Cards: 1". Corners are regular
    time's. Cards count red cards too (City–Bradford: 1, with no yellow card). Goals
    count extra time and the shoot-out (Antequera–Villarreal: 3).
  - "Alternative Outcomes": the site's performance points, "Match total: 84 pts.
    Performance Team 1: 76 pts. Performance Team 2: -7 pts. Cards Team 1: 0 pts. Cards
    Team 2: 25 pts. Points for the first 5 mins: 13 pts. ...". A team's points can be
    negative.
  - "Players' stats": just the score, "5-0".
  - "Duel between Players (Goals)": each player's goals and who didn't start, e.g. "0 -
    Ayyoub Bouaddi 0 - Will Swan Player not in the starting lineup : Elliot Anderson".
    The pre-match feed lists these sub-games with no options.
  - "Quick events": the regular-time score, also after extra time (Liverpool–Chelsea,
    won on penalties: 1:1 (1:1,0:0)).
  - Seen once each: "Expected goals" "2.10:1.82 (1.04:0.83, 1.06:0.99)", "Dribbling",
    "Aerial battles", "Interceptions", and "Passes" as text ("Team 1: Short , Medium ,
    Long , Total 79 ...").
- Coverage checked:
  - normal leagues;
  - "Alternative Matches" leagues, under their own `champId`;
  - multi-match specials ("Home - Away"), under the cup's `champId`;
  - e-football (FC 26 eSports Battle: 82 matches in two days in one league), with
    halves, about 25 minutes after kickoff;
  - virtual leagues (Virtual eComp).

### Multi-match specials (verified 2026-12-16)

- A league's round, day or kickoff time also comes as one game, "Home" vs "Away"
  (`O1I` 142205, `O2I` 142207), or "Home (Special bets)" vs "Away (Special bets)"
  (552873, 552877). Its markets are on the sum of its matches, plus count markets
  (highest-scoring match, number of draws, teams that score exactly N, ...). 104 of
  the 2,293 matches saved on 2026-12-16 were such games, in 66 leagues, with 49,658
  options.
- `GetGameZip` describes it:
  - `DI`: "5 Matches";
  - `STD`: the matches, each with `O1`, `O2`, `O1I`, `O2I` and `O1D` (kickoff);
  - `GI` "statDay": the same list as one string;
  - `MIO.TSt`: the round ("Tour 16").
- The results list it under the league's `champId`, with the same team ids. `dopInfo`
  is "5 Matches" or "4 Matches, GMT 20:00", and `dateStart` is the first match's
  kickoff.
  - Its score adds up the matches' regular time, half by half. League Cup, 28 October:
    "9:6(6:4,3:2)" from Liverpool–Chelsea 1:1 (then penalties), Sunderland–Brentford
    3:2, Bournemouth–Aston Villa 3:0, Manchester City–Brighton 2:2 (then penalties)
    and Fulham–Crystal Palace 0:1.
  - On ten past specials, the league's first N matches from `dateStart` (at the
    `dopInfo` time, if given) added up exactly.
  - Sub-games "5 Matches. Corners" and "5 Matches. Yellow Cards" add up those
    statistics.
- "Statistics Round" leagues ("England. Premier League. Statistics Round", 27 of them)
  hold one special a round. Its result is under that league: "15th Tour, 10 matches",
  dated at the round's first kickoff. Its matches are under the league it is named
  after. The Premier League round of 12–14 December added up to its "15:19(6:10,9:9)".
- Combined teams come as their own items too: "Liverpool/Sunderland/Fulham -
  Chelsea/Brentford/Crystal Palace" "4:4(4:3,0:1)".

### Match events: `statisticfeed/api/v1/Game` (verified 2026-12-16)

```
GET /service-api/statisticfeed/api/v1/Game?id={SGI}&lng=en&ref=232
```

- `SGI` is a 24-hex-digit statistics id. `GetGameZip` gives it for most real matches:
  Premier League, J-League, Indonesia's Super League, Italy's Primavera, Iran's
  Azadegan League. It is missing for e-football, virtual matches and some small leagues
  (Ethiopia's Higher League). `HLU: true` marks a match with lineups.
- The answer has `teams` (with `clId`, the odds feed's team id `O1I`/`O2I`), `players`
  (`id` to `name`), `gameShorts` (both teams' recent and next matches, with their
  statistics ids and scores) and `entity`, the match itself:
  - `status` 3 when finished (1 before kickoff), `score1`/`score2`, `periods` with type 1
    (first half), 3 (second half) and 0 (result).
  - `teamId1`/`teamId2`: map them to home and away through `teams[].clId`.
  - `periodEvent`: per half, the events in order, each with `minute` ("35'", "45+2'",
    "90+4'"), `type`, `player`, `assistants`, `teamId` and `note`:

    | `type` | Event | `teamId` | `assistants` |
    |---|---|---|---|
    | 1 | goal (note "Goal") | the scorer's team | the assisting player |
    | 7 | own goal (note "Own goal") | the team it counted for | none |
    | 3 | yellow card (note "Yellow card - Foul", ...) | the player's team | none |
    | 2 | substitution | the team | `player` came on, `assistants` went off |

    Other types (red card, penalty) did not appear in the matches read. `settle` uses
    the substitutions for "Including substitutes" (the replacement chain), for a
    scorecast player who came on after the first goal, and for "goal before
    substitution". A substitution in minute 46 is a half-time one (rule 8.26.15).
  - `lineUps`: per team, type 1 "Lineup" (the starting eleven), type 2 "Substitutions"
    (the bench) and type 3 "Coach".
  - `redCards1`/`redCards2`, `yellowCards1`/`yellowCards2`, `corners1`/`corners2`.
  - `gameStatistic`: "Match", "Half", "Half", each a list of statistics (xG, possession,
    shots, shots on target, corners, yellow cards, ...).
- The odds feed shortens player names: "Yeremy Pino" for "Yeremy Jesus Pino Santos".
  `settle` matches a name when every word of the shorter is in the longer (or the same
  surname and first initial), within the player's team.
- On seven finished Premier League, Europa League and League Cup matches, every goal
  list added up to the half scores. Own goals sit under the team they helped, with the
  other team's player.
- `result1xzone/web/api/v1/game?gameId=...` answered `{"count":0}` for football; it
  serves the site's own virtual games.

### Lineups: `statisticfeed/api/v1/LineUps` (verified 2026-12-16)

```
GET /service-api/statisticfeed/api/v1/LineUps?gameId={SGI}&lng=en&ref=232
```

- The parameter is `gameId`. Sending `statisticGameId` instead gives HTTP 400, "The
  gameId field is required".
- `players` gives each player's `id`, `name`, `shortName`, `country` and `rating`;
  `teams` is as in `Game`.
- `entity` has `teamHome`, `lineUpsHome` and `missingHome`, and the same for away.
  - A lineup entry has `player`, `num`, `line`, `position`, `type` (1 starter, 2
    substitute, 3 coach), `roles` (Goalkeeper, Captain), `birthDate` and `rating`.
  - Its `events` are the player's own: cards with their reason ("Yellow card -
    Unsportsmanlike conduct"), goals with the assist, and substitutions.
  - `missing` lists the players out, with `reasonText` ("Knee injury (ACL)",
    "Hamstring injury").
- It gives no per-player shots, fouls or tackles (Crystal Palace–Manchester United).

### Betting rules: `agreements-legacy-api/rulespdf` (verified 2026-12-16)

```
GET /agreements-legacy-api/rulespdf
```

- The rules page (`/en/information/rules`) is drawn by script, but its "Download T&C"
  button links here: the whole rules as a PDF (237 pages, 826 KB). `pdftotext -layout`
  reads it. Football is section 8.26 (85 rules); general rules are sections 1–7.
- `settle.py` follows what the rules settle (see [settlement.md](settlement.md), "The
  site's rules"): which player markets stand for the starting 11 only, what "Including
  substitutes" counts, exact braces and hat-tricks, added time in clock intervals,
  whole-minute durations, and what counts as a card.

### Kickoff times

- `S` is the scheduled kickoff in Unix seconds UTC. The site shows it in EAT (UTC+3);
  the tool prints both: "2026-12-19 15:30 EAT (12:30 UTC)".
- The results' `dateStart` is the real kickoff, which can differ. Man City–Bradford was
  listed at 20:00 UTC and kicked off at 19:45 UTC. `settle` prints both.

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
curl -s --compressed 'https://1xbet.et/service-api/LineFeed/GetGameZip?id=399952743&lng=en&partner=232&gr=658&isSubGames=true&GroupEvents=true&countevents=10000&grMode=4&marketType=1'
```

`countevents` caps the outcomes returned, in whole groups:
- At 250 a Premier League game returned 14 groups. At 2000 it returned all 198 groups
  (1,166 outcomes, matching `EC`).
- A match's own game has at most 1,392 outcomes (all 2,293 matches, 2026-12-16), but a
  big cup match's "Players' stats" sub-game has up to 3,909. 2000 cut that one to 34 of
  its 64 groups (2,048 outcomes); 5000 and 10000 return them all. The tool uses 10000
  and notes any game that returns fewer outcomes than its `EC`.

Keep `grMode=4`: `grMode=2` renumbers the groups, so the `G` codes here no longer apply.

The site rate-limits. After one tool run had made about 9,000 requests in 17 minutes
with 4 workers, further requests got HTTP 429 with an empty body. Some hours later it
answered 429 after a few dozen requests, even at one request every 1.5 s. The tool
keeps `--gap` seconds between the starts of two requests, whatever the workers
(default 1), and defaults to 2 workers. On 429 every worker pauses for `Retry-After`,
or 30 s doubling each time, up to 4 retries.

`marketType` picks one of the site's market tabs. The tab names and ids come from the
match page's server-rendered HTML, which shows them as filter buttons with outcome
counts. Each id returns only that tab's groups (verified on three games: Premier League,
La Liga, Bundesliga). Ids 9–11 and 14–40 returned no groups.

| `marketType` | Tab | Groups in it |
|---|---|---|
| 0 or 1 | All markets | Everything (about 200 groups) |
| 2 | Popular | 1, 2, 8, 11, 15, 17, 18, 19, 27, 62, 136, 275, 829, 2663, 2665, 10032, 10033, 10034 |
| 3 | Total | 14, 15, 17, 62, 87, 88, 89, 91, 92, 901, 3011, 3309, 3311, 9934, 9935 |
| 4 | Handicap | 2 |
| 5 | Players | 158 |
| 6 | Goals | 12, 13, 19, 20, 32, 60, 104, 136, 160, 162, 800, 860, 887, 2418, 2456, 2458, 2851, 10049, 10050 |
| 7 | Intervals | 12, 13, 303, 305, 309, 887, 9151, 9152, 10041, 10042 |
| 8 | Other | 60 |
| 12 | Result + Total | 829, 858, 2663, 2665, 2667, 2851, 2987, 2989, 3005, 3009, 9429–9433, 10106, 10107 |
| 13 | Asian markets | 99, 2854, 8427, 8429 |

Only 72 of the 199 groups seen on those three games are in a tab besides "All
markets". The tabs gave the analysis below a hint (a group in "Result + Total" is a goal
market). The names come from the market templates described below.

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
| `GE` | `[{G, GS, E: [[outcome]]}]` | Markets grouped by `G`. `GS` is constant for a `G`, except that 883, 9313, 9314, 9418 and 9429 come as several entries per game, one per `GS`, each with its own outcomes. Key markets by (`G`, `GS`) |
| `SG` | `[{I, CI, PN, TG, ...}]` | Sub-games: halves, corners, player duels, ... |
| `SC` (live) | `{"FS": {"S1": 1, "S2": 1}, "PS": [...], "CP": 2, "CPS": "Half-time", "TS": 2700}` | Score: `FS` full score (a zero side is omitted), `PS` per period, `CP` current period, `CPS` status text, `TS` elapsed seconds |

Each outcome is `{T: type, C: odds, CV: odds as text, P: line, CE: 1 on the main line, G, GS}`.
`P` is left out when the line is 0, just as zero scores are left out of `SC.FS`.
Line markets (totals, handicaps) have one column per side in `E`, aligned by line.

### Market and outcome names (verified)

The site names every `G` and `T` in JSON templates that its betting app loads:

```bash
curl -s --compressed 'https://1xbet.et/genfiles/betting-admin/market-templates/bets_model_map_full_en.json'
curl -s --compressed 'https://1xbet.et/genfiles/betting-admin/market-templates/bets_model_full_en_0.json'
```

- `bets_model_map_{style}_{lang}.json` maps each chunk id to the range of `G` codes it
  holds: `"1": [4, 12]` up to `"81": [11720, 11763]`.
- `bets_model_{style}_{lang}_{chunk}.json` holds those groups:
  `{chunk: {G: {"N": group name, "C": columns, "GN": {...}, "M": {T: {"N": outcome name, "T": template type, "G", "ST"}}}}}`.
- Chunk 0 isn't in the map. It holds 66 core groups (1, 2, 8, 14, 15, 17, 19, 62, 99 and
  others), and the app looks there first.
- `style` is `full` or `short`, the site's two naming styles. `lang` is the language code:
  `fr` gives French names, for example. Only `en` was checked against the feed.

The 82 files hold 5,063 groups across all sports. Every group seen in the samples (258)
and every outcome code in them has a template. They are listed with their names in
[football-market-names.md](football-market-names.md).

In a name, `^1^` and `^2^` are the home and away team, `()` is a number taken from `P`,
and `[]` is a player's name (the outcome's `PL.N`). The outcome's template type says how
`P` splits into those numbers. These are the types football uses, read from the betting
app's name parser:

| Type | `P` | Example |
|---|---|---|
| 1 | not used | "Both Teams To Score - Yes" |
| 3 | the number; handicaps (`G` 2, 2854 and others) get a sign | 2.5 → "Total Over 2.5"; −1.5 → "Handiсap Brentford (-1.5)" |
| 5 | a + b/1000 | 1.002 → "Correct Score 1-2"; 76.09 → "Goal From 76 To 90 Minute - Yes"; 120.15 → "Total Goal Minutes 120-150" |
| 7, 9 | 7: the player's name goes in "[]". 9: the same, and `P` in "()" | 7 → "(player) To Score A Goal At Any Time - Yes"; 9 with 1.5 → "(player) To Score Including Substitutions Over (1.5)" |
| 13 | L1×100 + L2/100 | 50.015 → "First Half Total Over 0.5 And Second Half Total Over 1.5 - Yes" |
| 17 | L×100 + M/1000 | 150.06 → "Total Over 1.5 In 60 Minute" |
| 37 | the whole number | 3 → "Total Exactly 3 (3Way)" |
| 39 | M + N/1000 | 15.001 → "Brentford To Score Its Goal 1 Up To 15 Minute - Yes"; 30.002 → "Goal 2 Will Be Scored Up To 30 Minute - Yes" |
| 41 | ±N as a starting score | 1 → "European Handicap 1:0 X"; −2 → "European Handicap 0:2 X" |
| 75 | L×100 + a/100 + b/10⁴ | 50.0014 → "Each Team Total Over 0.5 From 0:00 To 14:59 - Yes" |
| 81 | x1×100 + y1 + x2/100 + y2/10⁴ | 0.0001 → "Brentford Or 0-0 Or 0-1 - Yes"; 200.0002 → "Score 2-0 Or 0-2 During The Match - Yes" |
| 117 | H×1000 + L/1000 | −1500.0025 → "Handicap Brentford -1.5 + TO 2.5" |
| 123 | h1×10⁶ + a1×10⁴ + h2×100 + a2 + h3/100 + a3/10⁴ | 1020103.0104 → "Correct Score 1-2 Or 1-3 Or 1-4 - Yes" |

The feed leaves `P` out when it is 0, so a missing `P` reads as 0 (correct score 0-0).
Some templates carry the site's own typos. 67 handicap templates, `G` 2 and 2854 among
them, spell "Handiсap" with a Cyrillic "с". 9429's 10344 reads "Over () - No", where the
odds and the sister group 10106 say "Under () - Yes". Match markets on `G` and `T`, not
on their text.

How it was found: every page's server state names the betting app's entry script
(`scriptsToLoad`: `/sys-static/sys-betting-app-static/Desktop/Default/entry-….js`), even
the JS-free pages served to automated clients. That script builds the template URLs
(`/genfiles/betting-admin/market-templates`, `bets_model_map`, `bets_model`) and holds the
name parser (`betNameParser.transformBetNameByType`), which `tools/football_feed.py`
ports for the types above.

### Market codes

These were first inferred from the odds, on two pre-match games and one live game,
then on 21 pre-match and up to 10 live matches (method under the table). All of them
were then checked against the site's own names (previous section). The rows use the
site's meaning, and the rows it corrected say so.

| `G` | Market | `T` codes | Evidence |
|---|---|---|---|
| 1 | 1X2 | 1 home, 2 draw, 3 away | Three single outcomes matching the page's win probabilities |
| 8 | Double chance | 4 = 1X, 5 = 12, 6 = X2 | Man City–Bradford 1.031 / 1.092 / 5.3, consistent with its 1X2 |
| 17 | Total goals | 9 Over, 10 Under (`P` = line) | Over 0.5 at 1.001 for Man City–Bradford |
| 2 | Handicap | 7 home, 8 away (`P` = handicap) | Home −5.5 at 11.6, away +5.5 at 1.001; ±0 matches draw-no-bet |
| 15 | Home team total | 11 Over, 12 Under | Man City over 1.5 at 1.18 |
| 62 | Away team total | 13 Over, 14 Under | Bradford over 0.5 at 1.78 |
| 136 | Correct score | 731 score, 3786 any other score | `P` = home + away/1000: 1.001 = 1:1, 0.002 = 0:2, no `P` = 0:0. 0:0 at 11.6 matches "no 1st goal" in G=20 |
| 20 | Which team scores goal N | 388 home, 389 away, 390 no such goal (`P` = goal number) | "No 2nd goal" 7.44 = Under 1.5 (G=17) 7.44; "no 1st goal" 11.6 = 0:0 |
| 19 | Both teams to score | 180 Yes, 181 No; 11273 Yes / 11274 No with `P=N` = each team scores N+ goals | Yes matches the goal model within sd 0.008 over 20 matches. `P` = 2, 3, 4 all occur; the 2+ reading fits best (sd 0.04) |
| 8863 | Short correct-score list (up to 3:3) | 8617 score (`P` as in G=136), 8618 any other score | Every score has the same price as G=136, in the full match and in the 1st-half sub-game |
| 104 | How goal N is scored | 818 shot from open play (1.32), 819 header (5.1), 820 direct free kick (35), 821 penalty (7.9), 822 own goal (22), 2488 no goal (11.6) (`P` = goal number) | Brentford–Newcastle, `P=1`. "No goal" 11.6 = 0:0 in G=136 |
| 11581 | 1X2 "2UP" (site name "1X2 (2UP)", usually an early payout once a team leads by two goals) | 16684 home, 16685 draw, 16686 away | Close to G=1's probabilities (sd 0.02–0.04 over 20 matches) with a 5.3% overround against G=1's 1.5%. The early payout would explain the difference |
| 100 | To qualify (cup tie) | 794 home, 795 away | 1.09 / 7.4 on a League Cup match |
| 11212 | Result & both teams to score | Yes: 15770 home win, 15772 draw, 15771 away win. No (the complement): 15773, 15775, 15774. With `P=N` (15776–15781): the same, with each team scoring N+ | Each of the six base outcomes fits within sd 0.004–0.07 over 20 matches. "No" is "not (result and both score)", e.g. 15773 = X2 or no BTTS |
| 11412 | Double chance & both teams to score | Yes: 16259 1X, 16258 12, 16260 X2. No (the complement): 16262, 16261, 16263. `P=N` variant 16264–16269 | Fits within sd 0.007–0.019 over 20 matches |
| 9322 | No BTTS & double chance | 9954 no BTTS & 1X, 9956 no BTTS & X2; 9955 and 9957 are their "No" sides | sd 0.072 / 0.138. Read as "team to score" before the site's names |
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
| 9 | Draw 0-0 (site name "Draw") | 178 Yes, 215 No | 2 live matches at 0:0, where it means "no further goal". Read as "another goal" before the site's names |
| 11 | Half-time / full-time | 15–23 = 1/1, 1/X, 1/2, X/1, X/X, X/2, 2/1, 2/X, 2/2; 2858 and 2859 are the site's "HT-FT 1/2 X" and "HT-FT 2/1 X". Their meaning is unclear: neither "home leads at half-time and doesn't win" nor "home wins the 1st half and away the 2nd" fits cleanly | 1/1, X/1, X/2 and 2/2 fit within sd 0.011–0.036 over 20 pre-match games; the long-odds outcomes fit the same order |
| 154 | Last goal | 475 home, 476 no goal, 477 away | Site name "Last Goal". Pre-match prices fit first and last goal equally; live, once a goal is in, 476 is gone and 475 + 477 sum to about 1.08 |
| 18 | Highest-scoring half | 188 1st half, 189 equal, 190 2nd half | sd 0.011–0.019 over 20 pre-match games |
| 32 | Goal in both halves | 478 Yes, 479 No | sd 0.012 |
| 43 | Home team wins at least one half | 504 Yes, 505 No | sd 0.011 |
| 44 | Away team wins at least one half | 506 Yes, 507 No | sd 0.019 |
| 49 | Draw in at least one half | 516 Yes, 517 No | sd 0.009. Read as "goal in minutes 81–90" before the site's names |
| 71 | 1st-half result & 2nd-half result | 669 1/1, 668 1/X, 667 1/2, 666 X/1, 665 X/X, 673 X/2, 671 2/1, 672 2/X, 670 2/2 | sd 0.011–0.043, except X/X (665), which is left over by elimination |
| 2422 | Home team's highest-scoring half | 2808 1st, 2809 equal, 2810 2nd | 2 of 3 fit within sd 0.03 |
| 2424 | Away team's highest-scoring half | 2811 1st, 2812 equal, 2813 2nd | sd < 0.03 |
| 2663 | Home win or 1X & total | 196 W1 & under `P`, 197 W1 & over, 198 1X & under, 199 1X & over; 206–209 are their "No" sides (e.g. 206 = X2 or over) | sd 0.01–0.03 |
| 2665 | Away win or X2 & total | 191 W2 & under, 192 W2 & over, 193 X2 & under, 194 X2 & over; 211–214 are the "No" sides | sd 0.01–0.05 |
| 2667 | Draw & total | 201 X & under, 203 X & over; 202 and 204 are the "No" sides | sd 0.01–0.03 |
| 2444 | Both teams to score & total | 3523 BTTS & over `P`, 3525 BTTS & under; 3524 and 3526 are the "No" sides | sd 0.01–0.02 |
| 858 | No BTTS & total | 1820 no BTTS & under `P`, 1822 no BTTS & over; 1821 and 1823 are the "No" sides | sd ≤ 0.02 |
| 2866 / 2867 | Home / away team wins to nil | 200 / 195 Yes, 205 / 210 No | sd 0.054 / 0.086. Read as "team to score" before the site's names |
| 3309 / 3311 | Home / away team goals: `P` or fewer, exactly `P`, `P` or more | 4554 `P` or fewer (seen for 3309 only), 4555 / 4563 exactly `P`, 4556 / 4564 `P` or more | Exactly `P`: sd 0.047 / 0.050 over 80 prices. 4556 / 4564 were read as "No" before the site's names |
| 9939 | Total goals: exact, range, at most, at least | 4548 exactly `P`, 4550 between a and b (`P` = a + b/1000), 4546 `P` or fewer, 4552 `P` or more; 4549, 4551, 4547 and 4553 are their "No" sides | sd 0.01–0.03 |
| 6681 | Each team to score in both halves | 5194 home, 5195 away (single outcomes) | sd 0.02–0.03 |
| 10037 / 10038 | Home / away team scores in both halves | 486 / 488 Yes, 487 / 489 No | sd 0.02–0.03 |
| 10161 | Score draw (a draw with goals) | 179 Yes, 216 No | 179: sd 0.031. Read as "draw" before the site's names |
| 10034 | A team comes from behind and wins | 1810 Yes, 1811 No | 1810: margin 1.17, sd 0.039 |

The pre-match sample used 21 matches from 7 leagues. Each was checked against a Poisson goal model fitted to its own 1X2 and totals, splitting the match 45/55 between halves. The live checks used the live matches available at the time, with the model fitted from the current score. `sd` is the spread of log(implied ÷ model) across matches: a small, steady spread means the name fits.

### Goal-timing and score markets

Most of the remaining groups put minutes or scores in `P`. They were named on the same
21 pre-match matches, with a simulation that also gives each goal a minute (see the time
profile below). Unless a row says otherwise, every outcome named in these tables fits
within sd 0.05.

#### How `P` encodes minutes and scores

| Form | Example | Meaning | Groups |
|---|---|---|---|
| a + b/1000 | 1.015, 16.03, 76.09 | Minutes a to b. The end is in thousandths, so .03 = 30 and .09 = 90 | 887, 12, 13, 130, 2456, 2458, 10049–10052, 8015, 10035, 34 |
| L×100 + M/1000 | 50.015, 150.06 | Over/under L by minute M: 0.5 by 15, 1.5 by 60 | 309, 9151, 9152 |
| L×100 + a/100 + M/10⁴ | 50.0014 | The same with clock minutes: from a:00 to M:59 (a = 0 in the samples) | 9346, 9380, 9381 |
| M | 15, 30, 60, 75 | At or by minute M | 303, 305, 763, 2412, 2414 |
| M + N/1000 | 15.001, 30.002 | Goal N by minute M | 2884, 2886 (N = 1 in the samples), 96 (live, N = 2) |
| h + a/1000 | 1.001 = 1:1, 0.002 = 0:2 | A score | 136, 8863, 9107 |
| a + b/1000 | 2.003 | A goal count or margin from a to b | 864, 9939, 2876, 2878, 3005 |
| x + y/1000 | 2.001 | A team's x-th goal, in half y (x alone: no x-th goal) | 2888, 2890 |
| x1×100 + y1 + x2/100 + y2/10⁴ | 200.0002 | Two scores: 2:0 or 0:2 | 8097 |
| h1×10⁶ + a1×10⁴ + h2×100 + a2 + h3/100 + a3/10⁴ | 1020103.0104 | Three scores: 1:2, 1:3 or 1:4 | 3265 |

#### The bookmaker's time profile

G=887 ("goal in minutes a–b") gives each 15-minute interval the same share of a
match's expected goals. Across 20 matches the shares vary by less than 0.006:

| Minutes | 1–15 | 16–30 | 31–45+ | 46–60 | 61–75 | 76–90+ |
|---|---|---|---|---|---|---|
| Share of goals | 0.140 | 0.141 | 0.160 | 0.145 | 0.160 | 0.253 |

"+" includes added time. Within the last interval, 81–90+ holds 0.175 and 86–90+ holds
0.118. The first half gets 44% of the goals, close to the 45/55 split used above. The
checks below draw each team's goals from its fitted Poisson rate and place each goal in
a minute with this profile. Markets with a line set per match (309, 8015, 9348) were
checked at that line: the model should give each side about the same chance there.

#### Goal-timing markets

| `G` | Market | `T` codes | `P` |
|---|---|---|---|
| 887 | Goal in minutes a–b | 2949 Yes, 2950 No | Interval |
| 12 | Team scores in minutes a–b | 2951 home, 2952 away | Interval |
| 13 | Team doesn't score in minutes a–b | 2953 home, 2954 away | Interval |
| 309 | Total goals by minute M: over/under | 1197 Over, 1198 Under | Line by minute |
| 9151 / 9152 | Home / away team goals by minute M: over/under | 9436 / 9438 Over, 9437 / 9439 Under | Line by minute |
| 9380 / 9381 | The same as 9151 / 9152, with a clock minute in `P` | 13538 / 13542 Over, 13539 / 13543 Under | Line by clock minute |
| 2884 / 2886 | Home / away team scores its goal N by minute M | 814 / 816 Yes, 815 / 817 No | M + N/1000, N = 1 in the samples. Same prices as 9151 / 9152 at 0.5 |
| 9346 | Each team scores over L by minute M | 13546 Yes, 13547 No | Line by clock minute. L = 0.5 in the samples: both teams score by minute M |
| 763 | Both teams score by minute M | 1503 Yes, 1504 No | M |
| 303 | Result at minute M | 1189 home, 1190 draw, 1191 away | M |
| 305 | Double chance at minute M | 1192 1X, 1193 12, 1194 X2 | M |
| 75 | Half of the first goal | 651 1st, 652 2nd, 653 no goal | none |
| 130 | Time of the first goal | 1781 in minutes a–b (10- or 15-minute bands), 1720 at minute 81 or later, 2948 no goal | Interval, or 81 |
| 73 | First goal by or after a fixed minute | 654 / 656 / 658 / 660 / 662 by minute 15 / 30 / half-time / 60 / 75; 655 / 657 / 659 / 661 / 663 from minute 16 / 31 / 46 / 61 / 76; 664 no goal | none. 654–662 fit within sd 0.007–0.053 over 17 matches; 663 is looser (sd 0.11). 664 is priced at 2.4 times its chance (sd 0.40), like 2440's "no goals" |
| 8015 | Time of the first goal, split near its median | 480 by minute M, 481 after M, 482 no goal | Interval. M is set per match, around minute 20 |
| 2416 | First goal: team and time | 2795 home by minute 30, 2796 home from 31, 2797 away by 30, 2798 away from 31, 2799 no goal | 30 or 31 |
| 2412 / 2414 | Home / away team's first goal by or after minute M | 2791 / 2793 by minute `P` (15, 30, 45, 60, 75), 2792 / 2794 from minute `P` (16–76). Not scoring is in neither. In 2 of 19 matches 2791 / 2793 came with `P` = 61 and 76 and were priced as the "No" side of 2792 / 2794 at the same `P` | M |
| 2456 / 2458 | Time of the home / away team's first goal | 2854 / 2856 in minutes a–b (15-minute bands), 2855 / 2857 the team doesn't score | Interval |
| 10049 / 10050 | Home / away team's first goal in minutes a–b | 2557 / 2559 Yes, 2558 / 2560 No | Interval |
| 10051 / 10052 | Home / away team's last goal is in minutes a–b | 2561 / 2563 Yes, 2562 / 2564 No | Interval, a = 52–56 and b = 90, which makes it the same as scoring in minutes a–90 |
| 11396 / 11397 | Home / away team's first goal is in half `P` | 1147 / 1149 Yes, 1148 / 1150 No | 1 or 2 |
| 2888 / 2890 | Half of the home / away team's x-th goal | 4406 / 4407 in half y, 4408 / 4409 the team has no x-th goal | x + y/1000, or x |
| 34 | Time of the 2nd goal | 483 minutes 1–55, 484 56–90, 485 no 2nd goal | Interval |
| 10035 | Time of the last goal | 837 in minutes a–b (split near minute 75), 962 no goal | Interval |
| 9348 | Sum of the goal minutes: over/under | 10010 Over, 10011 Under | Line. Implied P(over) matches the model within sd 0.018 over 37 lines |
| 9934 / 9935 | Sum of the home / away team's goal minutes: over/under | 12158 / 12160 Over, 12159 / 12161 Under | Line set per match (Bayern at home 131.5, Bournemouth's opponents away 21.5). Within sd 0.010 / 0.015 over 17 matches |
| 10041 / 10042 | Minutes the home / away team is in the lead: over/under | 1029 / 1031 Over, 1030 / 1032 Under | Line set per match. When the other side is clearly stronger, 10042 sits at 0.5 with uneven odds. Within sd 0.010 / 0.008 over 17 matches |
| 10043 | Minutes the scores are level: over/under | 1033 Over, 1034 Under | Line set per match, 29.5–43.5. Within sd 0.011 over 20 matches |

#### Score and goal-count markets

| `G` | Market | `T` codes | Notes |
|---|---|---|---|
| 60 | Race to `P` goals | 578 home, 579 away, 580 neither | `P` = 2–4 |
| 864 | Winning margin | 1828 home by exactly `P`, 1830 home by a–b, 1834 away by exactly `P`, 1836 away by a–b, 2450 draw; 1829, 1831, 1835 and 1837 are their "No" sides. 2832 / 2833 home / away by exactly `P` and 2834 / 2835 home / away by `P` or more are single outcomes | |
| 2876 / 2878 | Home / away team goals between a and b | 1747 / 1749 Yes, 1748 / 1750 No | `P` = a + b/1000, e.g. 0.001 = 0–1 |
| 3005 | Result & total between a and b | 3984 home win, 3988 away win | |
| 9107 | Score X:Y at some point in the match | 9250 Yes, 9251 No | `P` = score |
| 8097 | Score X:Y or Y:X at some point | 7171 Yes | `P` = two scores |
| 3265 | One of three correct scores | 7197 Yes | `P` = three scores |
| 285 | Each team's goals against 1.5 | 1145 both teams over 1.5, 1143 both under; 1146 and 1144 are their "No" sides | margin 1.23 / 1.16, sd 0.038 / 0.040 |
| 901 | Each half's goals against 1.5 | 512 over 1.5 in both halves, 514 under 1.5 in both halves; 513 and 515 are their "No" sides | sd 0.035 / 0.031; 514's prices differ from 285's 1143 |
| 2851 | Both teams to score & total 2.5 | 2837 BTTS & over, 2838 no BTTS & over, 2839 BTTS & under (1:1), 2840 no BTTS & under | sd 0.021–0.062 |
| 8931 | At least one team scores over `P` | 8788 Yes, 8789 No | The same as the higher-scoring team's goals over `P` |
| 2880 / 2882 | Home / away team scores `P` or more goals in a row | 1125 / 1127 Yes, 1126 / 1128 No | `P` = 2–4 |
| 3493 | Either team scores `P` goals in a row | 4852 Yes, 4853 No | `P` = 2–4 |
| 275 | Winning margin, either team | 4850 decided by exactly `P` goals, 4918 by `P` or more; 4851 and 4919 are their "No" sides | `P` = 1–3. sd 0.017–0.024 at `P` = 1 and 2, looser at 3 |
| 852 | A team wins to nil | 1808 Yes, 1809 No | sd 0.021 / 0.010 |
| 3009 | Match result & 1st-half total over `P` | 3996 home win & 1st half over `P`, 4000 away win & 1st half over `P`; 3997 and 4001 are their "No" sides | `P` = 1.5. The site's name fits within sd 0.083 / 0.104. The reading used before, 2nd-half result & 2nd-half total over 1.5, fits more tightly (sd 0.035 / 0.054), so the prices may not follow the name |

#### Result & team total (keyed by `GS`)

These groups come from the "Result + Total" tab. They were checked with exact
Poisson probabilities per team and half instead of the simulation (same fitted rates).
Each row is one (`G`, `GS`) market: 9429 holds three of them. `P` is the team-total line,
0.5–2.5 where several lines are offered. Each named side fits within sd 0.006–0.05 at
most lines; long-odds lines are noisier.

| `G` | `GS` | Market | `T` codes |
|---|---|---|---|
| 2987 | 1065 | Home win & home goals over/under `P` | 3973 win & over, 10334 win & under; 3974 and 10335 are their "No" sides |
| 2989 | 1066 | Away win & away goals over/under `P` | 3975 win & over, 10336 win & under; 3976 and 10337 "No" |
| 10106 | 3277 | 1X & home goals over/under `P` | 10338 over, 10340 under; 10339 and 10341 "No" |
| 9429 | 3278 | X2 & away goals over/under `P` | 10342 over, 10344 under; 10343 and 10345 "No" |
| 9430 | 3279 | Draw & home over 0.5 (a scoring draw) | 10346 Yes, 10347 No |
| 9431 | 3280 | Draw & away over 0.5 (the same event, same prices) | 10350 Yes, 10351 No |
| 9432 | 3281 | Home win & away over 0.5 | 10358 Yes, 10359 No |
| 9433 | 3282 | Away win & home over 0.5 | 10362 Yes, 10363 No |
| 10107 | 3283 | X2 & home over 0.5 | 10366 Yes, 10367 No |
| 9429 | 3284 | 1X & away over 0.5 | 10370 Yes, 10371 No |
| 10108 | 3289 | 12 & home over 0.5 | 10382 Yes, 10383 No |
| 9429 | 3290 | 12 & away over 0.5 | 10386 Yes, 10387 No |

The 0.5 lines equal both-teams-to-score combinations (home win & away over 0.5 =
home win & BTTS), so prices can't tell which wording the site uses.

#### Result & total corners

`P` is the total-corners line. In all 10 matches that offer these groups it is the main
line of the game's Corners sub-game (its `G` = 17, at 9.5 or 10.5). They were checked as
P(result) from the goal model times P(corners over `P`) from the Corners sub-game's
odds, taking the two as independent.

| `G` | Market | `T` codes | Notes |
|---|---|---|---|
| 281 | Draw & total corners over/under `P` | 1133 draw & over, 1131 draw & under; 1134 and 1132 are their "No" sides | sd 0.021 / 0.059 |
| 283 | Win & total corners over/under `P` | 1137 home win & over, 1135 home win & under, 1141 away win & over, 1139 away win & under; 1136, 1138, 1140 and 1142 are their "No" sides | sd 0.030–0.088 |

### Groups named by the templates

The site's templates name every group seen in the samples. All 258 are listed in
[football-market-names.md](football-market-names.md), and the tables above cover
122 of them. The groups below are goal markets that the odds alone couldn't name.
After the templates named them, each was checked against the goal model or the
simulation, as above.

| `G` | Market | `T` codes | Check |
|---|---|---|---|
| 3007 | Home win / draw / away win in the 1st half or the match | 3990 / 3992 / 3994 Yes, 3991 / 3993 / 3995 No | Yes sides: sd 0.012–0.018 |
| 3011 | 1st-half total over L1 and 2nd-half total over L2 | 4002 Yes, 4003 No | `P` = L1×100 + L2/100 (50.015 = 0.5 and 1.5). sd 0.026 |
| 3239 | The halves are won by different teams | 4466 Yes, 4467 No | sd 0.023 |
| 10046 / 10047 | Home / away team wins both halves | 508 / 510 Yes, 509 / 511 No | 508: sd 0.028 |
| 10048 | Both halves drawn | 2353 Yes, 2354 No | sd 0.041 |
| 10039 / 10040 | Home / away team wins by exactly one goal or draws | 500 / 502 Yes, 501 / 503 No | 500: sd 0.016 |
| 9897 | Both teams score in at least one half | 12031 Yes, 12032 No | sd 0.018 |
| 860 | Both teams score in both halves | 1824 Yes, 1825 No | sd 0.097 (long odds) |
| 9404 | Only the home team / only the away team / only one team scores in both halves | 10209 / 10211 / 10213 Yes, 10210 / 10212 / 10214 No | 10209: sd 0.041. 10213: sd 0.012 |
| 10096 | Neither team scores in both halves | 10215 Yes, 10216 No | sd 0.015 |
| 2418 | Home / away team keeps a clean sheet | 2803 home, 2804 away | sd 0.055 / 0.114 |
| 2440 | Which teams score | 2828 only home, 2829 only away, 2831 no goals | 2828 / 2829 are the same events as 2866 / 2867's win to nil. 2831 is priced at 2.4 times its chance (sd 0.38), like 73's "no goal" |
| 829 | Half-time / full-time & total over `P` | 1652 home/home & over, 1668 away/away & over; 1653 and 1669 are their "No" sides | `P` = 2.5. sd 0.055 / 0.085 |
| 9898 | Win or a correct score | 12033 home win or score `P`, 12035 away win or score `P`; 12037 / 12039 the same with two scores | sd 0.024–0.038 |
| 9313–9316 | Home / away team scores goal number `P` & the result (9313 / 9314) or double chance (9315 / 9316) | 9918–9941, Yes / No pairs: home win, draw, away win, then 1X, 12, X2 | `P` = 1 in the samples: the team scores the first goal. sd 0.026–0.048 |
| 7875 / 7877 / 7879 / 7881 | Team scores first & wins / doesn't win / draws / loses | 6844–6859: home Yes, home No, away Yes, away No for each | No sides: sd 0.004–0.016. Yes sides: sd 0.033–0.097, at margins up to 1.67 on long odds |
| 10032 / 10033 | Home / away team comes from behind and wins | 496 / 498 Yes, 497 / 499 No | No: sd 0.017 / 0.026. Yes: sd 0.14 / 0.19 at margins of 1.6 / 1.8 (long odds) |
| 2474 | Home / away team comes from behind and wins or draws | 5209 / 5211 Yes, 5210 / 5212 No | Yes: sd 0.057 / 0.055. No: sd 0.015 / 0.008 |
| 10060 / 10061 | Home / away team leads at some point and doesn't lose | 4854 / 4856 Yes, 4855 / 4857 No | sd 0.016–0.027 |
| 10577 | Either team trails at some point and avoids defeat | 14173 Yes, 14174 No | sd 0.037 / 0.016 |
| 11619 | Each team leads at some point | 16797 Yes, 16798 No | sd 0.033 / 0.007 |
| 10204 | Home / away team's longest spell without a goal is under `P` minutes | 13109 / 13113 Yes, 13110 / 13114 No | sd 0.026–0.030. It explains why each line moves with one team's strength only |
| 108 | Sum of the goal minutes, in three bands | 1802 `P` or fewer, 827 a–b, 1803 `P` or more | `P` = 119, 120.15 (120–150) and 151. sd 0.018–0.034 |

The comeback, lead and first-goal rows use the simulation's goal order. A long-odds
side often carries a much larger margin than its short-odds side, so the short side
fits more tightly.

The other 103 groups are named in football-market-names.md only. Most can't be priced
from goals: penalties, sending-offs and cards (50, 883, 10098–10103 and others), corners
(mostly in the Corners sub-game, plus 2740, a goal within `P` seconds of a corner), how
goals are scored (61 own goal, 8201 header, 8213 from outside the box) and player markets
(119, 158 substitute to score, 160, 162). The rest are goal markets that weren't checked:
mostly live-only groups (next goal with a handicap, result after N goals, method of
qualifying), multi-goal bands (7961, 8801, 8803) and the "behind by N goals" specials
(9555, 10085, 10086, 10094, 10095).

`tools/football_feed.py game` prints the main markets at their main line. With
`--timing` it also prints the goal-timing markets, with `P` decoded ("min 16-30",
"1.5 by min 60"). `--tab N` passes `marketType=N`, so only that tab's groups come back.
`--all` prints every group with the site's names filled in, `--group G,G` only those
groups, and `--short` uses the site's short names. `names G ...` prints a group's templates.

## Not working (HTTP 406)

These return `feed/NotAcceptableException`, also with `country=213`:

- `LiveFeed/Get1x2_VZip` and `LiveFeed/GetChampsZip`: the live lists. The live HTML
  page gives the ids instead.
- `LineFeed/Get1x2_VZip` with any parameter beyond those above (see the list section).

Before 2026-12-16 every list method failed for want of `country=213`: the cloud server's
own geo is 153, and the site sends its own country, not the visitor's.

## Still to do

- Check whether live odds updates are pushed over a WebSocket (browser capture,
  Socket tab).
- Find how the statistics feed marks penalties and red cards (event types other than 1,
  2, 3 and 7), and whether a finished match's statistics id can be found without a
  snapshot.
- Per-player shots, fouls and tackles: the site's scripts call no such endpoint for
  football. The statistics feed's player endpoints are cricket's (`CricketPlayerDetailed`,
  `CricketTopPlayers`) and league tables (`TopChamp/TopPlayers`, `TopChamp/LineUps`).
  `LineUps` has ratings and each player's events, but no shots, fouls or tackles.
- `LineUps` could settle more: card reasons for "yellow card for simulation" (9375)
  and "for removing his top" (9478), and `roles` for "goalkeeper to get a yellow card"
  (3507). The reason texts for those cards haven't been seen yet.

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
- These dictionaries key names by slug, not by the feed's `G` and `T`. The names for
  `G` and `T` are in the market templates (see "Market and outcome names").
