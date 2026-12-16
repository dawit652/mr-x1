# Settling every option of every match

Last updated 2026-12-16. The rules are in `tools/settle.py`. `tools/football_feed.py`
saves the odds and fetches the results and the match events. Feed details are in
[1xbet-football-endpoints.md](1xbet-football-endpoints.md).

## How to run it

```bash
python3 tools/football_feed.py matches                              # every upcoming match, kickoff in EAT and UTC
python3 tools/football_feed.py snapshot --all --out snaps           # save every option of every match, sub-games too
python3 tools/football_feed.py snapshot --all --hours 6 --out snaps # only matches kicking off in the next 6 hours
python3 tools/football_feed.py settle snaps                         # once the matches are over
python3 tools/football_feed.py settle snaps --show open             # list what stayed unsettled, and why
python3 tools/football_feed.py settle snaps --json settled.json     # every option: name, odds, status, payout
python3 tools/football_feed.py settle snaps --no-events             # the results only, no match events
python3 tools/football_feed.py settle snaps/398932466.json.gz --goals h12,a40,h90+2   # with goal minutes
python3 tools/football_feed.py settle FILE --score "2:1 (1:0,1:1)" --stat "Corners=7:3 (4:1,3:2)"
python3 tools/football_feed.py --gap 2 snapshot --all --out snaps   # slower, if the site answers HTTP 429
python3 tools/test_settle.py
```

Save the odds before kickoff. At kickoff a match leaves the pre-match feed, and the
results carry no odds. A snapshot (`{CI}.json.gz`) keeps every option of the match and
of each of its sub-games (halves, corners, cards, players, ...):
- the market group `G`, the outcome `T`, the line `P`, the odds `C` and the player `PL`,
- the scheduled kickoff `S`,
- the team ids, used to find the result,
- the statistics id `SGI`, used to fetch the match events.

`settle` looks up the result of each snapshot. A match with no result yet is reported
as "not started", "no result yet" or "still being played"; run it again later. Then it
fetches the match events from the site's statistics feed, when the match has a
statistics id: every goal and card with its minute and player, and the lineups.
`--skip-existing` keeps snapshots already saved in full, so a second `snapshot --all`
run only adds new matches and refetches failed ones. It also gives kept snapshots the
statistics id from the match list when they were saved without one, so their match
events can be fetched.

## What "all matches" covers (2026-12-16)

`matches` listed **2,289 upcoming matches in 241 leagues**: every league of
`GetChampsZip`. That includes the 10 "Alternative Matches" leagues that pass the list's
50-match cap. They hold 867 matches; the 367 past the cap come from the league pages.

`snapshot --all` saved **2,293 matches with about 1.79 million options**: 949,124 in the
matches themselves and 837,082 in their 6,246 sub-games. The first run took 17 minutes
with 4 workers and about 9,000 requests. Options per match, sub-games included:

| Options | Matches |
|---|---|
| 2,000 or more (max 7,100: Crystal Palace–Sunderland) | 212 |
| 1,000 or more | 673 |
| 500 or more | 882 |
| 300 or more | 1,623 |
| 100 or more | 2,038 |
| 1 or more | 2,283 |
| none yet (betting not open) | 10 |

The site prices some matches far more than others. Of the 1,401 matches under 500, 208
are e-football or virtual (56–147 options each). Most of the rest are Alternative
Matches and small leagues. `snapshot` saves every option the site offers; none are
dropped. A match or sub-game that comes back with fewer options than its `EC` is noted
in the snapshot's `errors`.

`countevents` caps a game's outcomes by whole groups. At 2000 it cut the "Players'
stats" sub-games of 14 big matches (3,909 options at most) to about 2,048, so the tool
now asks for 10000, and those matches were saved again. One match is still short of
its `EC`: the site lists 3,912 options for Crystal Palace–Sunderland's "Players'
stats" and gives 3,859.

The site rate-limits. After about 9,000 requests in 17 minutes it answered HTTP 429
with an empty body. Later that day it answered 429 after a few dozen requests, even at
one request every 1.5 s. The tool keeps `--gap` seconds between requests (default 1),
waits out a 429 (`Retry-After`, else 30 s, doubling), and never replaces a complete
snapshot with one whose requests failed.

## Statuses and payouts

| Status | When | Payout per unit staked |
|---|---|---|
| win | | odds `C` |
| lose | | 0 |
| void | the line was hit exactly (whole lines), the match was cancelled, or the player didn't play | 1 |
| half-win | quarter line: one half won, the other void | (C + 1) / 2 |
| half-lose | quarter line: one half lost, the other void | 0.5 |
| unsettled | the result can't decide it; the reason is given | none |

Rules:
- Bets settle on regular time, the first two periods of the score. "2:1 (0:1,1:0,0:0,1:0)"
  was 1:1 after 90 minutes.
- Quarter lines (2.25, 2.75) split the stake in two (2 and 2.5, 2.5 and 3).
- A match with status "Match canceled" makes every option void.
- Cup ties:
  - After 90 minutes the score lists extra time as one period, then the penalty
    shoot-out as 1:0 or 0:1 for its winner. The total counts the shoot-out too. Seen in
    the Copa del Rey and League Cup results:

    | Score | Match | Means |
    |---|---|---|
    | 1:0 (0:0,0:0,1:0) | Zamora–Valladolid | 0:0, then 1:0 in extra time |
    | 2:1 (0:0,0:0,1:1,1:0) | Rayo Majadahonda–Mallorca | 0:0, 1:1 in extra time, home won the shoot-out (4:3) |
    | 2:1 (0:1,1:0,0:0,1:0) | Antequera–Villarreal | 1:1, no goal in extra time, home won the shoot-out (4:2) |
    | 2:1 (1:1,0:0,0:0,1:0) | Liverpool–Chelsea, League Cup | 1:1, no extra time (that cup goes straight to penalties), Liverpool won the shoot-out (6:5) |

  - The results' "Extra-Time" sub-game (e.g. 1:1 (0:1,1:0)) and "Penalty Shootout"
    sub-game (4:3) say the same. When a result has them, they must agree with the
    score, or nothing about extra time is read from it. Neither is any other layout: a
    level extra time with no shoot-out, a shoot-out after a decided extra time, five
    periods.
  - Extra time is played only at a level tie. So its winner goes through, first leg or
    not, and at a level extra time the shoot-out's winner does. This decides "to
    qualify" (`G` 100) and the "to qualify and ..." combinations (10534–10540).
  - "Team Wins" (101) counts extra time and penalties:
    - with no extra time, the regular-time winner;
    - for a single match level after 90 minutes, the extra-time winner, or the
      shoot-out's winner;
    - extra time after a decided 90 minutes is a second leg's, so it stays unsettled.
  - "Extra Time" (8587) is yes when extra time had goals or the result has an
    "Extra-Time" sub-game. A 0:0 extra-time period alone stays unsettled: a cup that
    goes straight to penalties writes one too.
  - "Player stats (including extra time)" counts the goals of regular time and extra
    time, not the shoot-out.
  - Two-legged ties decided without extra time stay unsettled.
- Players, when the match events are known (the site's rules, below):
  - A player who sat on the bench all match, or wasn't in the matchday squad, is void.
  - A player who came on as a substitute is void in the starting-11 markets ("To Score
    A Goal", first goal, over/under, "Player vs Team") and in every "Including
    Substitutions" market. Elsewhere his bets stand.
  - "Including Substitutions" counts the player and whoever replaced him.
  - A player not found in the lineups is left unsettled.
  - An own goal never counts for a player. "First (last) goalscorer" is left unsettled
    when that goal was an own goal.
  - Two-player outcomes ("A/B": either to score, either to score first, at least one to
    assist, to score or assist) settle when both played. Both on the bench is void; one
    of them is left unsettled.

## The site's rules

The site's betting rules are a 237-page PDF, from the rules page's "Download T&C" link:
`https://1xbet.et/agreements-legacy-api/rulespdf`. Football is section 8.26.
`settle.py` follows it wherever it says how a market settles:

- **Players who didn't start** (general rule 13; football rules 24–27, 42, 66, 81):
  - A player who didn't play at all is void everywhere.
  - "To Score A Goal" (119 `T` 832), "To Score First Goal" (117), "Player Will Score
    Over/Under" (737) and "Player vs Team" (3247, 3249): bets stand only for the
    starting 11, so a substitute's are void.
  - "() To Score A Goal At Any Time" (119 `T` 5869, 5870) and every player market the
    rules don't name: a substitute's bets stand.
  - "Including Substitutions" (11142–11144, 11296, 11566–11571, 11586–11591): void
    unless the player started. Then the player and whoever replaced him count, down
    the whole chain of substitutions. The rules' example: Gift Orban is replaced by
    Prass and Prass scores, so "Orban To Score Including Substitutes" wins. A total
    ("over 1.5 including substitutions") settles only when counting the players
    together and apart gives the same answer.
  - "Player To Score First Goal And ..." (765 scorecast, 3269–3273): void when the
    player came on after the first goal, or put the first goal into his own net.
  - Own goals never count as a player's goals.
- **Brace and hat-trick** (160, 162, 1156, 1158; rule 29): exactly two and exactly
  three goals. A hat-trick makes "A Player To Score Two Goals - Yes" lose.
- **Clock intervals** ("from a:00 to b:59": 9346, 9380, 9381, 10036; rule 21): added
  time comes after 44:59 and 89:59. A goal at 45+2 counts from 45:00 on, not in "40:00
  to 44:59", and a goal at 90+3 is in no interval that ends at 89:59. Minute intervals
  (goal from minute 31 to 45, first goal time, goal by minute N; rule 20) count added
  time as minute 45 or 90.
- **Durations** (10041–10043, 10204; rule 77): whole minutes of a 90-minute match,
  added time left out. A goal in minute m leaves m − 1 minutes before it, then m′ − m − 1
  up to a goal in minute m′, and 90 − m after the last goal. The rules' example: goals
  at 11:01 and 15:59 leave 3 minutes between them. With the events, durations are exact.
- **Without lineups** (no match events): a player bet the score decides is lost (or
  won) only if the player played, or started where only the starting 11 count; else
  it is void. Such bets stay unsettled, with that as the reason: "lose if the player
  started, else void".

## How the result decides each market

The results API gives the final score, each half's score, and statistics with halves:
"Corners", "Yellow Cards", "Shots On Target", "Offsides", "Fouls", "Substitutions",
"Throw-ins", "Goal kicks", and so on. The statistics feed adds the match events. They
are used when the match has a statistics id and its goals add up to the result:
- every goal with its minute, scorer and assist, and own goals;
- yellow cards with minute and player;
- each team's red-card count;
- the lineups: starters, substitutes who came on, and the unused bench;
- substitutions: minute, the player who came on and the one he replaced.

- **Result, totals, handicaps, team totals, odd/even, both teams to score, correct
  score, their combinations, half markets, HT-FT**: decided by the half scores.
- **Goal order** (next goal, first to score, comebacks, "race to N", led by two, who
  wins goals 1–3): with the events the order is known. Without them, every order of
  goals the half scores allow is tried, up to 50,000 orders, and the outcome settles
  only if all of them agree.
- **Goal minutes** (goal by minute 15, score at minute 30, goals from 0:00 to 14:59,
  minute of the first goal, team to score in minutes 1–10, ...): with the events the
  minutes are exact (added time counts as 45 or 90). Without them, each goal can lie
  anywhere in its half, and the outcome settles only if every placement agrees.
  `--goals h12,a40,h90+2` gives the minutes by hand.
- **Sub-games**:
  - "1st half" and "2nd half" settle on that half.
  - A titled sub-game ("Corners", "Yellow Cards", "Shots On Target", ...) settles on
    the statistic of the same name, its halves included. With the events, the yellow
    cards' minutes and order are exact, when their count matches the result's.
  - "Players' stats" and "First To Happen" settle on the match's goals, and "Player
    stats (including extra time)" on the score with extra time.
- **Player markets** (outcomes with a `PL`: name, id, team), with the site's rules for
  substitutes (above):
  - With the events: goals, braces, hat-tricks, exact and over/under goals, first and
    last goalscorer, scorer of a team's first or last goal, a goal in the 1st or 2nd
    half or in both, goals in a minute window, scorecasts, scorer and result, score or
    total, score and (or) assist, assists, goals plus assists, "player scores more than
    the other team", yellow cards over or under, first card, sent off, and every
    "Including Substitutions" market on goals and assists.
  - A player in the odds but not in the matchday squad is void. That is known when the
    squad is complete (11 starters and a bench) and every outfield player who played is
    another of the odds' names, so he can't be one of them spelled differently.
  - Without them, a player's goals are at most his team's. So after 0:2 every home
    player's "to score" loses, if he played. A player whose team didn't score first
    can't have scored the first goal. "Player scores and his team wins" loses when the
    team doesn't win. These wait for the lineups (see above).
- **Match events**: own goal; a substitute scored; injury-time goal; goal number N was an
  own goal (and then no header, penalty or free kick); sending off, overall and by
  team; a card in the first 5 minutes; and the penalty-and-sending-off combinations
  that the sending off alone decides. Without the events these stay unsettled, unless
  the score decides them (nothing happens in a goalless match).
- **Order within a statistic** (first or last substitution, offside, shot on target;
  next yellow card or offside, two-way; card from minute to minute): from the halves,
  like the goal order, and exact for yellow cards when the events give their minutes.
  A two-way "next" market is void when that card or offside never came.
- **Penalty markets** ("penalty awarded and scored", "team to take a penalty and win"):
  the events don't mark penalties, so these settle only when the score rules them out:
  a team that scored nothing, or didn't win.
- **Durations** (a team's time in the lead, time level, a team's longest and shortest
  spell without a goal: 10041–10043, 10204):
  - With the events, they are exact: whole minutes of a 90-minute match (rule 77,
    above). A home goal at 23', an away goal at 50' and a home goal at 88' give the
    home side 26 + 2 = 28 minutes in the lead and 22 + 37 = 59 level.
  - Without the events, they settle only when nothing needs the minutes: a team that
    never led, a goalless match, a first goal after half-time.
- **First To Happen: goal before substitution** (881 `T` 1023, 1024): from the events'
  first goal and first substitution. A goalless match with substitutions in the
  results is "substitution first".
- **Accumulators** (2410 corners and cards, 2476 goals and cards, 2478 goals and corners,
  2484 result, corners and cards, 2486 goals, corners and cards):
  - They settle on the result's "Accumulator Outcomes" line, e.g. "Goals: 5 Corners: 8
    Cards: 1". These are the site's own counts.
  - Its cards count red cards too: Manchester City–Bradford had no yellow card and 1
    card.
  - How the lines read:

    | `P` | Means |
    |---|---|
    | 250.1012 | 2.5 goals; 10–12 corners |
    | 1012.0406 | 10–12 corners; 4–6 cards |
    | 1000.04 or 10.004 | 10 corners; 4 cards |
    | 25085.035 | over 2.5 goals, 8.5 corners and 3.5 cards |

  - "Fewer than 10" means at most 9, and "more than 12" means at least 13.
  - The line's goals count extra time and the shoot-out (Antequera–Villarreal: 3 for a
    1:1). So when they differ from the regular-time score, the goal outcomes stay open.
  - Without the line, goals come from the score and corners from "Corners". Cards need
    the line.
- **Performance points** (2390 home, 2392 away, 2480 match): from the result's
  "Alternative Outcomes" line, e.g. "Match total: 84 pts. Performance Team 1: 76 pts.
  Performance Team 2: -7 pts. ...". `P` 11.02 is 11 to 20 points, 0.05 is 0 to 50, and
  51 (the "or more" outcome) is 51 or more. A negative score, below a band that starts
  at 0, is left to the site's rules.
- **Multi-match specials** ("Home vs Away" games, one per league round, day or kickoff
  time: 349, 353, 355, 357, 359, 361, 367, 369, 377, 1091, 2724, 2726, 3081, 8227,
  8753, 9240):
  - The special's own markets (1X2, totals, handicaps) settle on its result, the sum of
    its matches' regular time: League Cup, 28 October, five matches, "9:6(6:4,3:2)".
  - Its count markets (highest-scoring match, draws, home wins, matches with both teams
    scoring, teams that scored exactly N goals, ...) need each match. The odds feed
    lists them (`STD`), and `settle` fetches their results.
  - Snapshots saved before `STD` was kept go by the special's count: "5 Matches",
    "4 Matches, GMT 20:00" or "15th Tour, 10 matches". They take the league's first so
    many matches from the special's kickoff, at that time if given.
  - A "Statistics Round" league's special covers a whole round. Its matches are in the
    league it is named after.
  - Either way, the matches must add up to the special's own score in both halves, or
    the count markets stay unsettled. Ten past specials did: Copa del Rey, League Cup,
    and the Premier League with its Statistics Round.
  - A match's regular time counts, as in the special's score.
  - `P` packs two numbers:
    - 1091: 150.025 is "matches over 1.5 goals: over 2.5";
    - 9240: 100.025 is "teams on exactly 1 goal: over 2.5";
    - 8227: 150201.0102 is "1.5 matches ending 2-1 or 1-2".
- **All goals at one end** (9929 home, 9930 away, 9972 match): the teams change ends at
  half time.
  - So a team's goals are all at one end when it scored in only one half.
  - The home side's first-half goals go in at the end where the away side scores after
    the break.
  - No goals is "No".
- **Smaller statistic markets**:
  - digit P in the figures (1104), e.g. 12:3 has a 3. Whether the 2 of 12 counts isn't
    known, so that case stays open;
  - VAR used (8203): a VAR check in the result;
  - first goal kick or first shot towards goal, each with a "none" outcome (188, 9455);
  - a goal in the same minutes of each half (11582, `P` 1.015 is minutes 1–15 and
    46–60).
  - Settled only when no goal or no card rules them out: goals from the six-yard box
    (9895), a yellow card for simulation or for removing the shirt (9375, 9478), a
    goalkeeper booked (3507).
- **Never settled**:
  - penalties: the events don't mark them;
  - the kind of goal (header, from outside the box, free kick);
  - per-player statistics (shots, fouls, tackles, offsides): the site has no endpoint
    for them in football, only in cricket;
  - corner minutes (a corner in minutes 1–5, corners from minute to minute, corners in
    a minute);
  - "first / last to happen" among throw-ins, fouls and goal kicks;
  - in-play markets (`G` 830, 7807, 9394, 9399, 2750, 3559, 3561, 1032, 10044, 10045);
  - accumulators with conditions the results don't give (906, 8991–8999, 9009);
  - added time shown (311), goalkeepers' touches (8215, 8217), throw-in minutes (9456).

## How much settles

All 2,293 saved matches (1,786,277 options) on the same made-up result, 2:1 (1:0,1:1),
with nine statistics. Each multi-match special gets three made-up matches that add up
to it.

| | Settled | Unsettled |
|---|---|---|
| the results only | 81.4% | 332,856 |
| with match events (made up from each match's own players: 23' home, 50' away, 67' home, two yellow cards, every listed player starting, no substitutions) | **97.2%** | 50,863 |

With the events, the unsettled are:

| Reason | Options |
|---|---|
| per-player statistics (shots, fouls, tackles, offsides, saves) | 29,045 |
| corner minutes | 7,056 |
| players the made-up lineups lack (players listed without a team) | 4,760 |
| penalties, "first / last to happen", other events | 3,860 |
| in-play markets | 2,248 |
| header or from outside the box, how each goal was scored | 1,433 |
| the tie's outcome (other leg or penalties) | 1,065 |
| other (incl. lines the made-up result lacks: "Cards", accumulator, performance points) | 1,396 |

Without events, the main gaps are player figures (146,915), goal minutes (62,097),
player bets that wait for the lineups (53,745: lost or won if the player played, else
void), match events (43,997) and goal order inside a half (14,077). Before the site's
rules were read, results-only settlement called those player bets lost or won outright
(84.3%).

Every market group seen has a rule, or a reason why the results can't decide it.

## Checks

- `tools/test_settle.py`: 42 tests, hand-worked:
  - Manchester City 5:0 Bradford with corners and cards (about 100 outcomes), and its
    real accumulator and performance-points lines;
  - extra time, a cancelled match, goal order, goal minutes, goal intervals;
  - cup ties from real results: Antequera–Villarreal, Rayo Majadahonda–Mallorca and
    Liverpool–Chelsea (shoot-outs), Zamora–Valladolid (extra time won), figures that
    contradict each other, unreadable layouts;
  - comebacks, HT-FT specials, result and both teams to score, yellow cards;
  - players with and without events: bench (void), substitutes, own goals, pairs;
  - durations and the first 5 minutes from goal and card minutes;
  - the League Cup special of 28 October (five matches, two decided on penalties): 35
    count outcomes and two of its own markets; a special whose matches don't add up;
    one with a cancelled match;
  - all goals at one end, digit in the score, VAR, first goal kick, goals in the same
    minutes of each half;
  - finding a special's matches: by its list, by its count, and for a Statistics Round;
  - the site's rules: a replacement's goal for "Including Substitutions", substitutes
    in starting-11 markets, a scorecast player who came on after the first goal or
    scored it into his own net, exact braces and hat-tricks, added time on the clock,
    whole-minute durations (the rules' own examples), goal before substitution, and
    players outside the matchday squad.
- Multi-match specials: on past results, ten specials each add up exactly, half by
  half, from the league's first N matches after their kickoff: Copa del Rey (2–3 and
  15 December), League Cup (27–28 October), Premier League (13 December), and the
  Premier League Statistics Round (10 matches, 12–14 December, run offline through
  `settle`).
- Real results:
  - Man City–Bradford, from the sample `samples/GetGameZip_384802768.json`. The results
    API gives 5:0 (2:0,3:0), with kickoff at 19:45 UTC, 15 minutes before the scheduled
    20:00. The 258 options settle as 52 win, 195 lose, 4 void and 7 unsettled, each
    checked by hand.
  - Six matches with match events (Havadar–Naft Gachsaran 1:1, Persija–Madura 1:0,
    Gamba Osaka–Kashiwa 1:0, Kashima–Machida 1:0, the J-League special of 2 matches
    2:0, Lecce U20–Como U20 1:1), 11,115 options: 3,276 win, 6,372 lose, 1,163 void,
    71 half-win, 71 half-lose, 162 unsettled (98.5% settled). The 162 are corner
    minutes (82), shots figures the result lacks (56), in-play (10), penalties (8) and
    other events (6). Checked by hand on Gamba Osaka: Hummet came on for Tono at 57' and
    scored the only goal at 73'. His "At Any Time" wins, his first-goal and "Including
    Substitutions" bets are void, and Tono's "Including Substitutions" wins. The
    special's two matches were found from its list and add up to it. Kashima played at
    09:45 UTC, 15 minutes before the scheduled 10:00.
  - 22 e-football matches (FC 26, Esoccer Volta), 1,582 options: 339 win, 1,161 lose,
    12 void, 20 half-win, 20 half-lose, 30 unsettled (98.1% settled). The 30 are "next
    goal" outcomes that need the order inside a half. Liverpool (Kray) 2:3 Atlético
    (1:2, 1:1) was checked option by option. 17 more had no result hours after their
    kickoff (see Limits).
- The statistics feed's goals, checked on seven finished Premier League, Europa League
  and League Cup matches: each goal list adds up to the half scores. Own goals are
  listed for the team they helped.
- The odds: 21 Premier League and other big matches.
  - Under each match's fitted goal model, the expected return of every outcome sits at
    0.85–1.0, as a bookmaker's prices should.
  - Readings that the names leave open were decided this way (below).

## Readings decided by the odds

| Group | The site's name | Settled as | Why |
|---|---|---|---|
| 11 (2858, 2859, 3527–3530, 4864–4867) | "HT-FT 1/2 X", "HT-FT W1/W2 X - Yes", ... | Half-time result, then full-time double chance: 2858 is a half-time home win and then a draw or away win | Expected return 0.77–0.80, like the HT-FT outcomes (0.67–0.91, overround 1.20). Reading it as "home wins the 1st half, away the 2nd" gives 0.97–1.15 |
| 3009 | match result & 1st-half total | as named | The prices fit "2nd-half result & 2nd-half total" more tightly (see the endpoints doc) |
| 9429 (10344) | "X2 & away total over - No" | X2 & away total **under** | The site's name repeats "over"; the odds are those of under |
| 11581 | 1X2 (2UP) | Win if the team won, or led by two at some point | Usually paid out early at a two-goal lead |
| 10091, 10092 | win the 1st half and not the match | as named | Fits the odds |
| 9 (178) | Draw 0-0 | the match ends 0:0 | Odds 36–65 in e-football with totals of 4.5–11.5. Live at 0:0 it means "no further goal", which is the same thing |
| 9240 | How Many Teams Will Score Specified Number Of Goals: "Teams To Score () Goals - TO ()" | Teams, two a match, that scored **exactly** N goals (`P` 100.025 = 1 goal, over 2.5 teams) | Premier League special of 5 matches: the lines centre on about 2.4 teams with 0 goals, 3.2 with 1 and 2.2 with 2, as "exactly" gives; "at least 1" would be about 7.5 |
| 9929, 9930, 9972 | "All Goals To Be Scored On One Side Of The Field" | At one end of the pitch: teams change ends at half time. No goals is "No" | A goal model of each match, 269 matches: the match market's odds imply 0.350 against 0.335, home 0.469 against 0.475, away 0.471 against 0.478 (correlation 0.93–0.96). "No goals is void" would put a team near 0.64. The match market's odds can't tell "one end" from "one half"; the name says end |
| 9936, 9126 | "Win In Interval": "1-3 - home", "... - Neither", "Interval 1-4 Will Not Be Completed" | Who scores more of goals a to b (`P` = a + b/1000); "Neither" or "not completed" when fewer than b goals come | "Neither" (goals 1–3) is priced like under 2.5 goals, and "not completed" (goals 1–4) like under 3.5, in the same match. Minutes would price "Neither" near 1.0 |
| 10036 | "home To Score From ():00 To ():59" | `P` 1.01 is from 1:00 to 10:59 | Odds 5–10 fit a 10-minute window, not one minute (that would be about 70) |
| 101 | "Team Wins" (cups) | the match winner with extra time and penalties | Belgrano–River: 2.57 / 1.42 against a 1X2 of 3.99 / 3.15 / 1.85, so the home side's price is its win plus about 45% of the draw |

## Limits

- The results API keys matches by its own `id`. Snapshots are matched by league, by
  team ids (`O1I`/`O2I` = `opp1Ids`/`opp2Ids`), or by team names, and by the kickoff
  closest to `S` within a day.
- A match is "still being played" until its playing time (90 minutes, or the e-football
  format the results give, such as "2x4") has passed since its real kickoff
  (`dateStart`), unless the results already give a status.
- Results are looked up per league and day, in two-day windows that start at midnight
  UTC. The API takes whole hours only.
- Matches already in play can't be saved: they have left the pre-match feed, and live
  odds depend on the score when they were offered.
- Match events need the snapshot's `SGI`. Snapshots saved before 2026-12-16 08:00 UTC
  don't have it; `snapshot --all --skip-existing` adds it from the match list (which
  gives `SGI` too) while the match is still listed. E-football and virtual matches have no statistics id, and some small
  leagues don't either.
- The events are used only when their goals add up to the result's half scores;
  otherwise `settle` says so and settles on the results alone.
- Penalties are not marked in the events. Goal kinds (header, from outside the box) and
  per-player shots, fouls and tackles are not given at all.
- Player bets need the lineups: without match events a player who didn't play (or
  didn't start, where that counts) can't be told apart, so such bets stay unsettled.
- The results API lists e-football matches late or not at all: FC 26 Champions League A
  had results only up to its 02:28 UTC kickoffs hours later, and some Cuba matches
  none.
