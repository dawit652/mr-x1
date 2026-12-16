# Settling every option of every match

Last updated 2026-12-16. The rules are in `tools/settle.py`. `tools/football_feed.py`
saves the odds and fetches the results. Feed details are in
[1xbet-football-endpoints.md](1xbet-football-endpoints.md).

## How to run it

```bash
python3 tools/football_feed.py matches                              # every upcoming match, kickoff in EAT and UTC
python3 tools/football_feed.py snapshot --all --out snaps           # save every option of every match, sub-games too
python3 tools/football_feed.py snapshot --all --hours 6 --out snaps # only matches kicking off in the next 6 hours
python3 tools/football_feed.py settle snaps                         # once the matches are over
python3 tools/football_feed.py settle snaps --show open             # list what stayed unsettled, and why
python3 tools/football_feed.py settle snaps --json settled.json     # every option: name, odds, status, payout
python3 tools/football_feed.py settle snaps/398932466.json.gz --goals h12,a40,h90+2   # with goal minutes
python3 tools/football_feed.py settle FILE --score "2:1 (1:0,1:1)" --stat "Corners=7:3 (4:1,3:2)"
python3 tools/test_settle.py
```

Save the odds before kickoff. At kickoff a match leaves the pre-match feed, and the
results carry no odds. A snapshot (`{CI}.json.gz`) keeps every option of the match and
of each of its sub-games (halves, corners, cards, players, ...):
- the market group `G`, the outcome `T`, the line `P` and the odds `C`,
- the scheduled kickoff `S`,
- the team ids, used to find the result.

`settle` looks the result up for each snapshot. A match that has no result yet is
reported as "not started", "no result yet" or "still being played"; run it again later.
`--skip-existing` keeps snapshots already saved, so a second `snapshot --all` run only
adds the new matches.

## What "all matches" covers (2026-12-16)

`matches` lists **2,289 upcoming matches in 241 leagues**: every league of
`GetChampsZip`. That includes the 10 "Alternative Matches" leagues that pass the list's
50-match cap: they hold 867 matches, and the 367 past the cap come from the league pages.
The matches carry **944,375 options** in themselves. 2,174 of them have 6,222 sub-games
on top.

The site prices some matches far more than others. Options in the match alone:

| Options | Matches |
|---|---|
| 1,000 or more (max 1,392) | 296 |
| 500 or more | 763 |
| 100 or more | 1,936 |
| 1–99 (e-football, virtual and small leagues: 56–73 is typical) | 343 |
| none yet (betting not open, e.g. Liverpool–Bournemouth, PSG–Mamelodi Sundowns) | 10 |

Sub-games add more. Brentford–Newcastle (Premier League) has 1,230 options in the match
and 1,369 in 12 sub-games: 2,599 in all. `snapshot` saves all of them. Matches with fewer
than 500 options have fewer because the site offers fewer, not because any are dropped.
`countevents=2000` is above the largest match (1,392), and every sub-game's saved count
equals its `EC`.

One full listing takes about 620 requests: 241 lists, 10 league pages and 367
one-kilobyte headers for the matches past the cap. Saving a match takes one request,
plus one per sub-game. Listing everything and saving the 29 matches of the next three
hours took 1.5 minutes with 4 workers.

## Statuses and payouts

| Status | When | Payout per unit staked |
|---|---|---|
| win | | odds `C` |
| lose | | 0 |
| void | the line was hit exactly (whole lines), or the match was cancelled | 1 |
| half-win | quarter line: one half won, the other void | (C + 1) / 2 |
| half-lose | quarter line: one half lost, the other void | 0.5 |
| unsettled | the result can't decide it; the reason is given | none |

Rules:
- Bets settle on regular time, the first two periods of the score. "2:1 (0:1,1:0,0:0,1:0)"
  was 1:1 after 90 minutes.
- Only "to qualify" (`G` 100) uses extra time, and only when extra time decided the tie.
  Two-leg ties and penalty shoot-outs stay unsettled.
- Quarter lines (2.25, 2.75) split the stake in two (2 and 2.5, 2.5 and 3).
- A match with status "Match canceled" makes every option void.

## How the result decides each market

The results give the final score, each half's score and statistics with halves
("Corners", "Yellow Cards", "Shots On Target", "Offsides", "Fouls", "Substitutions",
"Throw-ins", "Goal kicks", ...). They give no goal minutes, no scorers and no red cards.

- **Result, totals, handicaps, team totals, odd/even, both teams to score, correct
  score, their combinations, half markets, HT-FT**: decided by the half scores.
- **Goal order** (next goal, first to score, comebacks, "race to N", led by two): every
  order of goals the half scores allow is tried, up to 50,000 orders. The outcome is
  settled only if all of them agree. Who scored first in a half that ended 1:1 is
  unknown, for example, but "a third goal" is decided.
- **Goal minutes** (goal by minute 15, score at minute 30, goals from 0:00 to 14:59,
  minute of the first goal, ...): each goal can lie anywhere in its half (1–45, 46–90;
  added time counts as 45 or 90). The outcome is settled only if every placement agrees.
  0:0 at half-time decides "a goal in minutes 1–15", for example. `--goals h12,a40,h90+2`
  gives the real minutes (the home team at 12, the away team at 40 and at 90+2), and
  then all these markets settle.
- **Sub-games**:
  - "1st half" and "2nd half" settle on that half.
  - A titled sub-game ("Corners", "Shots On Target", ...) settles on the statistic of
    the same name, its halves included.
  - "Players' stats" and "First To Happen" settle on the match's goals, and "Player
    stats (including extra time)" on the score with extra time.
- **Player markets**: the results name no scorers. Each player option has a `PL` field
  whose `T` gives the player's team (1 home, 2 away), and a player's goals are at most
  his team's. That decides many player options:
  - after 0:2 every home player's "to score" loses, as does a hat-trick by an away player;
  - "player to score first" loses when his team didn't score the first goal (known from
    the half scores);
  - "player scores and his team wins", or "... and the score is 2-1", loses when the
    team doesn't win, or the score differs;
  - "player over 1.5 goals" loses, and the under wins, when his team scored once.

  The rest need the scorers and stay unsettled with "needs player figures". So do
  shots, tackles and fouls by player.
  - "Cards" has no figures in the results (they count yellow cards only), so it stays
    unsettled.
- **Never settled from results**:
  - player events, penalties, red cards, own goals, goal types;
  - in-play markets (`G` 830, 7807, 9394, 9399, 2750, 3559, 3561, 1032, 10044, 10045);
  - multi-match specials (367, 369, 2724, 2726, 1091, 9240).

## How much settles

Brentford–Newcastle, all 2,599 options. The results were made up, with five statistics:

| Result | Settled | Win / lose / void / half-win / half-lose | Unsettled |
|---|---|---|---|
| 2:1 (1:0,1:1) | 72.0% | 683 / 1,107 / 34 / 24 / 24 | 727 |
| 2:1, goal minutes given | 78.6% | 763 / 1,198 / 34 / 24 / 24 | 556 |
| 0:2 (0:1,0:1) | 78.7% | 731 / 1,252 / 28 / 17 / 17 | 554 |
| 0:0 (0:0,0:0) | 95.4% | 793 / 1,650 / 18 / 9 / 9 | 120 |

At 2:1 the 727 unsettled are:
- 501 need match events: 401 player markets, and 100 on penalties, cards, goal types or
  events in the first 5 minutes;
- 187 need goal minutes;
- 21 need the goal order inside a half;
- 9 are in-play markets;
- 9 are the "Cards" sub-game.

The 50 e-football, virtual and small-league snapshots (56–147 options each) settle
**99.3%** over four made-up scores. The rest is "next goal" inside a half.

## Checks

- `tools/test_settle.py`: 13 tests, hand-worked. Manchester City 5:0 Bradford with
  corners and cards (~100 outcomes), extra time, a cancelled match, goal order, goal
  minutes, comebacks, the HT-FT specials, result & both teams to score, first-goal
  position.
- A real result: the sample `samples/GetGameZip_384802768.json` (Man City–Bradford).
  - The results API gives 5:0 (2:0,3:0). Kickoff was 19:45 UTC, 15 minutes before the
    scheduled 20:00.
  - The 258 options settle as 52 win, 195 lose, 4 void and 7 unsettled; each was checked
    by hand.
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

## Limits

- The results API keys matches by its own `id`. Snapshots are matched by league, by
  team ids (`O1I`/`O2I` = `opp1Ids`/`opp2Ids`), or by team names, and by the kickoff
  closest to `S` within a day.
- A match is "still being played" until 110 minutes after its real kickoff (`dateStart`),
  unless the results already give a status.
- Results are looked up per league and day, in two-day windows that start at midnight
  UTC. The API takes whole hours only.
- Matches already in play can't be saved: they have left the pre-match feed, and live
  odds depend on the score when they were offered.
