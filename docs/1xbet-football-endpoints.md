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
python3 tools/football_feed.py game 399952743 --timing   # adds goal-timing markets
python3 tools/football_feed.py game 399952743 --tab 12     # one market tab (Result + Total)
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
market), but not names.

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

### Market codes

These are inferred from the odds, first on two pre-match games and one live game,
then on 21 pre-match and up to 10 live matches (method under the table). The site's
name dictionaries don't use these numeric codes (see below).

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
| 154 | Probably the last goal | 475 home, 476 no goal, 477 away | Pre-match prices fit first goal and last goal equally: the model gives both the same odds. Live, once a goal is in, 476 is gone and 475 + 477 sum to about 1.08. A last-goal market keeps two outcomes then; a first-goal market would be settled and a next-goal market would keep "no goal" |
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
| 9939 | Total goals: exact, range, at most, at least | 4548 exactly `P`, 4550 between a and b (`P` = a + b/1000), 4546 `P` or fewer, 4552 `P` or more; 4549, 4551, 4547 and 4553 are their "No" sides | sd 0.01–0.03 |
| 6681, 10037, 10038 | Team scores in both halves | 5194 and 486 home Yes; 488 away Yes; the other outcome in each is No | sd 0.02–0.03 |
| 10161 | Draw: yes/no | 179 Yes, 216 No | 216 fits "no draw" within sd 0.02 |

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
| L×100 + M/10⁴ | 50.0014 | The same with a clock minute: 14 means up to 14:59 | 9346, 9380, 9381 |
| M | 15, 30, 60, 75 | At or by minute M | 303, 305, 763, 2412, 2414 |
| M + 0.001 | 15.001 | By minute M | 2884, 2886 |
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
| 49 | Goal in minutes 81–90 | 517 Yes, 516 No | none |
| 50 | Goal in minutes 1–10 (8 matches) | 518 Yes, 519 No | none |
| 309 | Total goals by minute M: over/under | 1197 Over, 1198 Under | Line by minute |
| 9151 / 9152 | Home / away team goals by minute M: over/under | 9436 / 9438 Over, 9437 / 9439 Under | Line by minute |
| 9380 / 9381 | The same as 9151 / 9152, with a clock minute in `P` | 13538 / 13542 Over, 13539 / 13543 Under | Line by clock minute |
| 2884 / 2886 | Home / away team scores by minute M | 814 / 816 Yes, 815 / 817 No | M + 0.001. Same prices as 9151 / 9152 at 0.5 |
| 9346 | Both teams score by minute M | 13546 Yes, 13547 No | Line by clock minute |
| 763 | Both teams score by minute M | 1503 Yes, 1504 No | M |
| 303 | Result at minute M | 1189 home, 1190 draw, 1191 away | M |
| 305 | Double chance at minute M | 1192 1X, 1193 12, 1194 X2 | M |
| 75 | Half of the first goal | 651 1st, 652 2nd, 653 no goal | none |
| 130 | Time of the first goal | 1781 in minutes a–b (10- or 15-minute bands), 1720 at minute 81 or later, 2948 no goal | Interval, or 81 |
| 8015 | Time of the first goal, split near its median | 480 by minute M, 481 after M, 482 no goal | Interval. M is set per match, around minute 20 |
| 2416 | First goal: team and time | 2795 home by minute 30, 2796 home from 31, 2797 away by 30, 2798 away from 31, 2799 no goal | 30 or 31 |
| 2412 / 2414 | Home / away team's first goal by or after minute M | 2791 / 2793 by minute `P` (15, 30, 45, 60, 75), 2792 / 2794 from minute `P` (16–76). Not scoring is in neither. In 2 of 19 matches 2791 / 2793 came with `P` = 61 and 76 and were priced as the "No" side of 2792 / 2794 at the same `P` | M |
| 2456 / 2458 | Time of the home / away team's first goal | 2854 / 2856 in minutes a–b (15-minute bands), 2855 / 2857 the team doesn't score | Interval |
| 10049 / 10050 | Home / away team's first goal in minutes a–b | 2557 / 2559 Yes, 2558 / 2560 No | Interval |
| 10051 / 10052 | Home / away team scores in minutes a–90 | 2561 / 2563 Yes, 2562 / 2564 No | Interval, a = 52–56 |
| 11396 / 11397 | Home / away team's first goal is in half `P` | 1147 / 1149 Yes, 1148 / 1150 No | 1 or 2 |
| 2888 / 2890 | Half of the home / away team's x-th goal | 4406 / 4407 in half y, 4408 / 4409 the team has no x-th goal | x + y/1000, or x |
| 34 | Time of the 2nd goal | 483 minutes 1–55, 484 56–90, 485 no 2nd goal | Interval |
| 10035 | Time of the last goal | 837 in minutes a–b (split near minute 75), 962 no goal | Interval |
| 9348 | Sum of the goal minutes: over/under | 10010 Over, 10011 Under | Line. Implied P(over) matches the model within sd 0.018 over 37 lines |
| 2740 | Probably the first goal comes after minute 10 (6 matches) | 3573 Yes, 3572 probably No | 10 |
| 9934 / 9935 | Sum of the home / away team's goal minutes: over/under | 12158 / 12160 Over, 12159 / 12161 Under | Line set per match (Bayern at home 131.5, Bournemouth's opponents away 21.5). Within sd 0.010 / 0.015 over 17 matches |
| 10041 / 10042 | Minutes the home / away team is in the lead: over/under | 1029 / 1031 Over, 1030 / 1032 Under | Line set per match. When the other side is clearly stronger, 10042 sits at 0.5 with uneven odds. Within sd 0.010 / 0.008 over 17 matches |
| 10043 | Minutes the scores are level: over/under | 1033 Over, 1034 Under | Line set per match, 29.5–43.5. Within sd 0.011 over 20 matches |

#### Score and goal-count markets

| `G` | Market | `T` codes | Notes |
|---|---|---|---|
| 60 | Race to `P` goals | 578 home, 579 away, 580 neither | `P` = 2–4 |
| 864 | Winning margin | 1828 home by exactly `P`, 1830 home by a–b, 1834 away by exactly `P`, 1836 away by a–b, 2450 draw; 1829, 1831, 1835 and 1837 are their "No" sides | 2833 and 2835 unclear |
| 2876 / 2878 | Home / away team goals between a and b | 1747 / 1749 Yes, 1748 / 1750 No | `P` = a + b/1000, e.g. 0.001 = 0–1 |
| 3005 | Result & total between a and b | 3984 home win, 3988 away win | |
| 285 | Each team's goals against 1.5 | 1145 both teams over 1.5, 1143 both under; 1146 and 1144 are their "No" sides | margin 1.23 / 1.16, sd 0.038 / 0.040 |
| 901 | Each half's goals against 1.5 | 512 over 1.5 in both halves, 514 under 1.5 in both halves; 513 and 515 are their "No" sides | sd 0.035 / 0.031; 514's prices differ from 285's 1143 |
| 2851 | Both teams to score & total 2.5 | 2837 BTTS & over, 2838 no BTTS & over, 2839 BTTS & under (1:1), 2840 no BTTS & under | sd 0.021–0.062 |
| 8931 | Goals of the higher-scoring team: over/under | 8788 Over, 8789 Under | |
| 2880 / 2882 | Home / away team scores `P` goals in a row | 1125 / 1127 Yes, 1126 / 1128 No | `P` = 2–4 |
| 3493 | Either team scores `P` goals in a row | 4852 Yes, 4853 No | `P` = 2–4 |
| 275 | Winning margin, either team | 4850 decided by exactly `P` goals, 4918 by `P` or more; 4851 and 4919 are their "No" sides | `P` = 1–3. sd 0.017–0.024 at `P` = 1 and 2, looser at 3 |
| 852 | A team wins to nil | 1808 Yes, 1809 No | sd 0.021 / 0.010 |
| 3009 | 2nd-half result & 2nd-half total over 1.5 | 3996 home wins the 2nd half and it has 2+ goals, 4000 the same for away; 3997 and 4001 are their "No" sides | sd 0.035 / 0.054 |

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

#### Probable

| `G` | Market | `T` codes | Notes |
|---|---|---|---|
| 9107 | Score X:Y at some point in the match | 9250 Yes, 9251 No | `P` = score |
| 8097 | Score X:Y or Y:X at some point | 7171 | `P` = two scores |
| 3265 | One of three correct scores | 7197 | `P` = three scores |
| 10034 | A team wins from behind | 1810 Yes, 1811 No | 1810: margin 1.17, sd 0.039 |
| 9322 | Team to score | 9957 home Yes, 9956 home No, 9955 away Yes, 9954 away No | |
| 73 | Goal specials | 662 goal in the match, 658 goal in the 1st half, 660 goal in the 2nd half, 656 goal in both halves, 664 probably no goal | 654, 655, 657, 659, 661 and 663 unclear |

### Still unmapped

Most of these appear in at least 10 of the 21 pre-match matches (a full game has about
200 groups). None fits a goal-based reading cleanly. Most sit in no tab besides "All
markets"; those may be about other events, such as cards, corners or penalties.

- 104's own goal / free kick pair (820, 822).
- 108: three outcomes with `P` = 119, 120.15 and 151.
- 10204: two even-odds lines per match. The first moves only with the home team's
  expected goals, the second only with the away team's. The closest reading, the
  average minute of that team's goals (late if none), fits loosely (sd 0.016–0.053).
- 158 ("Players" tab): 965 / 966 at 2.3–2.45 / 1.49–1.55 in every Premier League and
  Bundesliga game, whatever the teams. Not a team market.
- "Goals" tab: 160, 162, 800, 860, 2418. 800's prices follow the league, not the teams
  (Premier League 3.4, Bundesliga 4.0, La Liga 4.6–5.5), and its outcome codes differ by
  league (1552 / 1553 or 2789 / 2790).
- Comeback and lead specials: 10032, 10033 ("Popular" tab), 3239, 2474, 883. Only
  their likely sides (priced about 1.03–1.2) fit comeback readings, and that proves
  little. 2474 loosely fits "led but didn't win" (5211 home, 5209 away; sd 0.055).
- 3007 (three yes/no pairs), 3011 ("Total" tab; `P` = 50.015 and 150.005),
  829 ("Result + Total" tab; two pairs at 2.5), 10060 / 10061 (a home / away pair)
  and 864's 2833 / 2835.
- Other two-way specials, in no tab: 61, 2440, 7875–7881, 8201, 8213,
  9313–9316, 9404–9408, 9418, 9422–9428, 9894, 9897, 9898, 9929/9930, 9972, 10039,
  10040, 10044–10048, 10062–10105, 10262, 10577, 11607/11608, 11619.
- About 40 more groups appear in fewer than 10 of the 21 matches.
- Seen only in earlier samples: 96, 854, 3559, 3561, and the live-only 1032, 7961, 9913,
  10190.

Coverage of the 21 pre-match matches: 114 of 212 groups are named and 8 more are
probable, which is 86% of all outcomes. Of the 167 groups seen in at least 10 matches,
48 are left.

The site's own market names are listed under "UI text dictionaries".
`tools/football_feed.py game` prints the named markets at their main line. With
`--timing` it also prints the goal-timing markets, with `P` decoded ("min 16-30",
"1.5 by min 60"). `--tab N` passes `marketType=N`, so only that tab's groups come back.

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

- Name the groups under "Still unmapped". Odds alone are unlikely to name them: most
  look like card, corner or penalty markets, which the goal model can't price. The
  site's name dictionaries are reachable (see "UI text dictionaries" below), but they
  key market names by slug, not by the feed's numeric `G`. The `G`-to-slug mapping
  lives in the betting-app JS, which hasn't been obtained. Ways in: compare odds with
  the match page in a browser, or use a HAR capture, which includes the betting-app
  bundle URLs.
- Check whether live odds updates are pushed over a WebSocket (browser capture,
  Socket tab).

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
