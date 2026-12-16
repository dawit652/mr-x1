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
run only adds new matches and refetches failed ones.

## What "all matches" covers (2026-12-16)

`matches` listed **2,289 upcoming matches in 241 leagues**: every league of
`GetChampsZip`. That includes the 10 "Alternative Matches" leagues that pass the list's
50-match cap. They hold 867 matches; the 367 past the cap come from the league pages.

`snapshot --all` saved **2,293 matches with about 1.78 million options**: 949,198 in the
matches themselves and 829,873 in their 6,225 sub-games. It took 17 minutes with 4
workers and about 9,000 requests. Options per match, sub-games included:

| Options | Matches |
|---|---|
| 2,000 or more (max 5,333: Napoli–Fiorentina) | 212 |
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
now asks for 10000.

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
  - Extra time is played only at a level tie, so the team that scores more in extra
    time (periods 3 and 4) goes through, first leg or not. This decides "to qualify"
    (`G` 100) and the "to qualify and ..." combinations (10534–10540).
  - "Team Wins" (101) counts extra time and penalties. It is decided by the
    regular-time winner when no extra time was played, else by extra time.
  - "Extra Time" (8587) is yes when the score has four periods.
  - Penalty shoot-outs, and ties decided over two legs, stay unsettled.
- Players, when the match events are known:
  - A player who sat on the bench all match is void.
  - A player who came on as a substitute is settled in the groups named "... Including
    Substitutions" (11142, 11143, 11296, 11566–11571, 11586, 11587, 11591). Elsewhere he
    is left unsettled, because the site's rules decide whether a substitute counts.
  - A player not found in the lineups is left unsettled.
  - An own goal never counts for a player. "First (last) goalscorer" is left unsettled
    when that goal was an own goal.
  - Two-player outcomes ("A/B": either to score, either to score first, at least one to
    assist, to score or assist) settle when both played. Both on the bench is void; one
    of them is left unsettled.

## How the result decides each market

The results API gives the final score, each half's score, and statistics with halves:
"Corners", "Yellow Cards", "Shots On Target", "Offsides", "Fouls", "Substitutions",
"Throw-ins", "Goal kicks", and so on. The statistics feed adds the match events. They
are used when the match has a statistics id and its goals add up to the result:
- every goal with its minute, scorer and assist, and own goals;
- yellow cards with minute and player;
- each team's red-card count;
- the lineups: starters, substitutes who came on, and the unused bench.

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
- **Player markets** (outcomes with a `PL`: name, id, team):
  - With the events: goals, braces, hat-tricks, exact and over/under goals, first and
    last goalscorer, scorer of a team's first or last goal, both halves, goals in a
    minute window, scorecasts, scorer and result or total, assists, yellow cards over
    or under, first card, sent off.
  - Without them, a player's goals are at most his team's. So after 0:2 every home
    player's "to score" loses. A player whose team didn't score first can't have scored
    the first goal. "Player scores and his team wins" loses when the team doesn't win.
    This assumes the player played; the rest stays unsettled.
- **Match events**: own goal; a substitute scored; injury-time goal; goal number N was an
  own goal (and then no header, penalty or free kick); sending off, overall and by
  team; and the penalty-and-sending-off combinations that the sending off alone
  decides. Without the events these stay unsettled, unless the score decides them
  (nothing happens in a goalless match).
- **Never settled**:
  - penalties: the events don't mark them;
  - the kind of goal (header, from outside the box, free kick);
  - per-player statistics (shots, fouls, tackles, offsides);
  - corner minutes, and time in the lead or level;
  - "first / last to happen" among throw-ins, fouls and goal kicks;
  - in-play markets (`G` 830, 7807, 9394, 9399, 2750, 3559, 3561, 1032, 10044, 10045);
  - multi-match specials (367, 369, 2724, 2726, 1091, 9240, 3081, 361, 377, 8227);
  - the site's performance points (2390, 2392, 2480).

## How much settles

All 2,293 saved matches (1,775,325 options) on the same made-up result, 2:1 (1:0,1:1),
with nine statistics:

| | Settled | Unsettled |
|---|---|---|
| the results only | 84.1% | 282,324 |
| with match events (made up from each match's own players: 23' home, 50' away, 67' home, two yellow cards, every listed player starting) | **96.5%** | 62,091 |

With the events, the unsettled are:

| Reason | Options |
|---|---|
| per-player statistics (shots, fouls, tackles, offsides) | 28,593 |
| corner minutes, time in the lead or level | 9,512 |
| multi-match specials | 6,816 |
| penalties, goal kinds, "first / last to happen" | 5,955 |
| players the made-up lineups lack (players listed without a team) | 4,886 |
| in-play markets | 2,201 |
| header or from outside the box | 1,166 |
| the tie's outcome (other leg or penalties) | 1,061 |
| other | 1,901 |

Without events, the main gaps were player figures (136,327), goal minutes (68,997),
match events (51,463) and goal order inside a half (14,088).

## Checks

- `tools/test_settle.py`: 23 tests, hand-worked:
  - Manchester City 5:0 Bradford with corners and cards (about 100 outcomes);
  - extra time, a cancelled match, cup ties, goal order, goal minutes, goal intervals;
  - comebacks, HT-FT specials, result and both teams to score, yellow cards;
  - players with and without events: bench (void), substitutes, own goals, pairs.
- Real results:
  - Man City–Bradford, from the sample `samples/GetGameZip_384802768.json`. The results
    API gives 5:0 (2:0,3:0), with kickoff at 19:45 UTC, 15 minutes before the scheduled
    20:00. The 258 options settle as 52 win, 195 lose, 4 void and 7 unsettled, each
    checked by hand.
  - 11 e-football matches (FC 26, Esoccer Volta): 153 win, 559 lose, 2 void, 9 half-win,
    9 half-lose, 12 unsettled. Liverpool (Kray) 2:3 Atlético (1:2, 1:1) was checked
    option by option.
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
| 9240 | (unnamed special) | unsettled | Its odds fit only the multi-match "Home - Away" special |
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
  don't have it. E-football and virtual matches have no statistics id, and some small
  leagues don't either.
- The events are used only when their goals add up to the result's half scores;
  otherwise `settle` says so and settles on the results alone.
- Penalties are not marked in the events. Goal kinds (header, from outside the box) and
  per-player shots, fouls and tackles are not given at all.
