# Handoff: 1xbet.et football endpoint discovery

Status at 2026-12-16. Branch: `claude/eloquent-meitner-sf9egu`, continued on
`claude/peaceful-bohr-6z1fwb` (sessions 2–7).

## Goal

Discover the 1xbet.et football API endpoints. The work started from the match page
for Manchester City vs Bradford City, England League Cup, event 384802768.

Session 7 widened it, at the user's request:
- list every match, with an accurate kickoff time;
- keep every odds option of every match (500+ where the site offers them);
- settle every option from the result.

## Done (all verified against the live site)

- The full pipeline works: **leagues → matches → pre-match odds**, and **live
  matches → live odds + score**. Endpoints, params and fields are in
  `docs/1xbet-football-endpoints.md`.
- The required feed params come from the public site config:
  `partner=232`, `gr=658` (`/bff-api/config/group/get?groups=b.core,d.core&lang=en`).
- `tools/football_feed.py`: CLI with `leagues` (241), `matches [leagueId ...]`, `live`,
  `game <id> [--live] [--json] [--timing] [--tab N] [--all] [--group G,G] [--short]`,
  `names G ...`, `snapshot`, `results` and `settle`. Every command was tested.
- Sample response: `samples/GetGameZip_384802768.json`.
- Market codes mapped from odds patterns: 1X2 (G=1), double chance (8), correct
  score (136, `P` = home + away/1000), goal N scorer (20),
  total goals (17), handicap (2), team totals (15, 62), both teams to score
  (19: 180 Yes, 181 No, confirmed), how goal N is scored (104) and a short
  correct-score list (8863). `P` is the line and `CE=1` flags the main line. The tool's `game`
  command prints 1X2, double chance, both teams to score, totals, handicap, odd/even
  and the Asian lines at their main line.
- Session 2 (`claude/peaceful-bohr-6z1fwb`) named most of the rest by fitting a
  Poisson goal model to each match and checking which candidate market's prices
  agree with it across 21 pre-match and up to 10 live matches: result & BTTS
  (11212), double chance & BTTS (11412), the BTTS `P=N` line (each team N+),
  1X2 at a higher margin (11581), Asian total, Asian handicap and Asian team totals
  (99, 2854, 8427, 8429), odd/even (14, 91, 92), 3-way handicap (27), exact goals
  (87, 88, 89), half-time/full-time (11), another goal (9) and "away scores next"
  (154). Confidence for each code is in the doc's table. The analysis scripts
  weren't committed; the method is described under the table.
- Session 3 found that `countevents=250` cut a game down to 14 market groups;
  `countevents=2000` returns all of them (about 200 pre-match). The tool now uses
  2000. With the full markets, 20 more groups were named (result & total, BTTS &
  total, highest-scoring half, half results, team to score, exact goals, and others).
  The weak readings from session 2 are now confirmed: HT/FT order, "over" in
  87/88/89, and the away side of 27.
- Session 4 named the goal-timing and score markets. The bookmaker's time profile
  was read from G=887 (share of goals per 15-minute interval; the same in every
  match to within 0.006). A simulation then gave each goal a minute. With it, 44
  more groups were named and three probable ones (303, 305, 763) were confirmed:
  goals, team goals and results by minute, time of
  the first / 2nd / last goal, team's first goal, sum of goal minutes, race to N,
  winning margin, goals in a row, and others. The `P` encodings for minutes and
  scores are tabled in the doc. G=154 is now read as "last goal" (probable), not
  "away scores next". Coverage of the 21 pre-match matches: 94 of 212 groups named
  and 9 probable, which is 79% of all outcomes. Of the 167 groups seen in at least
  10 matches, 68 remain, and they don't fit goal-based readings.
  `tools/football_feed.py game <id> --timing` now prints the goal-timing markets
  with `P` decoded (tested live on Brentford vs Newcastle, 398932466).
- Session 5 found that the feed's `marketType` parameter picks one of the site's
  market tabs (ids and names from the match page's server-rendered filter buttons:
  2 Popular, 3 Total, 4 Handicap, 5 Players, 6 Goals, 7 Intervals, 8 Other,
  12 Result + Total, 13 Asian markets). It also found that a few `G` codes come in
  several entries per game, told apart by `GS`, so markets are keyed by (`G`, `GS`).
  With those hints, 18 more groups were named: a "result & team total" family (12
  (`G`, `GS`) markets), the second-half result & total (3009), win to nil (852),
  winning margin either way (275), the sum of each team's goal minutes (9934, 9935),
  and the minutes each team leads or the scores are level (10041, 10042, 10043).
  158 turned out to be a "Players" market, not "team scoring first wins". 281 and
  283 combine the match result with total corners, at the main line of the game's
  Corners sub-game. Coverage: 114 of 212 groups named and 8 probable, 86% of all
  outcomes; 48 of the 167 common groups are left. `game <id> --tab N` passes
  `marketType`.
- Session 6 found the site's own names for every `G` and `T`. They are JSON market
  templates under `/genfiles/betting-admin/market-templates/` (82 files, 5,063 groups
  across all sports), loaded by the betting app whose entry script every page names in
  its server state, even the JS-free page. All 258 groups seen in the samples have names;
  they are listed in `docs/football-market-names.md`. The CLI ports the site's name
  parser: `game <id> --all` prints every market with the site's names (tested live on
  398932466: 198 groups), `--group` picks groups and `names G ...` prints templates.
  Checking the doc against the names showed 12 earlier readings were wrong: 9, 49, 50,
  73, 2740, 2866/2867, 3009, 3309/3311, 6681, 9322, 10161 and 11581. The doc now uses the
  site's meanings and says which rows changed. 33 more goal markets were named from the
  templates and checked against the odds (comebacks, leads, first goal & result, each
  team's longest spell without a goal, and others). "Still unmapped" is gone.
- Session 7: all matches, kickoff times and settlement.
  - **The list methods answer with `country=213`** (Ethiopia, the site's own country).
    The 406 came from the cloud server's geo, 153. `leagues` gives 241 leagues and
    `matches` all 2,289 upcoming matches with 944,375 options, sorted by kickoff and
    shown in EAT and UTC. `Get1x2_VZip` stops at 50 matches and refuses every paging
    parameter. The 10 "Alternative Matches" leagues past 50 are filled from their
    HTML page and a 1 KB `GetGameZip` per missing match.
  - **Results API**: `service-api/result/web/api/v3/games` gives the score by half,
    statistics with halves (corners, yellow cards, shots, ...), the status and the
    real kickoff (`dateStart`). Its windows must be whole hours, at most two days.
    It covers normal, "Alternative Matches", e-football and virtual leagues.
  - **Snapshots**: `snapshot --all` saved 2,293 matches with about 1.79 million
    options (matches 949,124, sub-games 837,082). 882 matches have 500 or more
    options, 212 have 2,000 or more (Crystal Palace–Sunderland 7,100). The rest are
    e-football, virtual, Alternative Matches and small leagues, where the site offers
    fewer. `countevents` is now 10000: 2000 cut the "Players' stats" sub-games of 14
    big matches, which were saved again.
  - **Rate limit**: after about 9,000 requests in 17 minutes the site answered HTTP
    429; later it did so after a few dozen. The tool spaces requests (`--gap`, default
    1 s), backs off on 429 and keeps complete snapshots over failed ones.
  - **Match events**: the odds feed's `SGI` is a statistics id, and
    `service-api/statisticfeed/api/v1/Game?id={SGI}` lists a finished match's goals
    (minute, scorer, assist, own goals), yellow cards and lineups. Snapshots now keep
    `SGI`; `settle` fetches the events and uses them when their goals add up to the
    result.
  - **Settlement**: `tools/settle.py` settles each option as win / lose / void /
    half-win / half-lose, or leaves it unsettled with the reason. Rules cover every
    group seen in the snapshots. With the events, goal minutes and order are exact
    and the goal, assist and card markets of players settle; a player who didn't play
    is void.
    - **Cup scores**: after 90 minutes the score lists extra time as one period, then
      the shoot-out as 1:0 or 0:1 for its winner. "1:0 (0:0,0:0,1:0)" was won in extra
      time; "2:1 (0:1,1:0,0:0,1:0)" is 1:1, a goalless extra time and a home win on
      penalties. A League Cup match (no extra time there) still writes a 0:0 period.
      Copa del Rey and League Cup results show it, with their "Extra-Time" and "Penalty
      Shootout" sub-games. Earlier sessions read periods 3–4 as two extra-time halves;
      that is fixed. "To qualify" and "Team Wins" use the shoot-out's winner.
    - Durations (time in the lead, level, longest spell without a goal) settle from
      the events' goal minutes, allowing for whole minutes and up to 15 minutes of
      added time a half. A card in the first 5 minutes settles from the card minutes.
    - Accumulators (2410, 2476, 2478, 2484, 2486) settle on the result's "Accumulator
      Outcomes" line, and performance points (2390, 2392, 2480) on its "Alternative
      Outcomes" line.
    - **Multi-match specials** ("Home vs Away", 104 of the saved games, 66 leagues):
      their own markets settle on their result, the sum of their matches' regular
      time. Their count markets need each match: the odds feed lists them (`STD`,
      now kept in snapshots), and `settle` fetches each result and checks that they
      add up to the special's score, half by half. Older snapshots go by the count
      ("5 Matches", "4 Matches, GMT 20:00"): the league's first N matches from the
      special's kickoff. That added up on all ten past specials tried. A "Statistics
      Round" league's special covers a round of the league it is named after.
    - "All goals on one side of the field" (9929, 9930, 9972) is read as one end of
      the pitch (teams change ends at half time); the odds of 269 matches fit it.
    - **The site's rules** are a PDF behind the rules page's "Download T&C" link,
      `/agreements-legacy-api/rulespdf` (football: section 8.26). Settlement follows
      them. "To Score A Goal", first goal, a player's over/under and "Player vs Team"
      stand only for the starting 11. "At Any Time" and the other player markets stand
      for substitutes. "Including substitutes" needs the player to start and counts
      whoever replaced him (the events now list substitutions). A scorecast is void
      for a player who came on after the first goal. A brace or hat-trick is exactly
      2 or 3 goals. Added time comes after 44:59 / 89:59 in "a:00 to b:59" intervals.
      Durations are whole minutes of a 90-minute match, so they are now exact.
      Without lineups a player bet is "lose if the player played, else void", left
      unsettled.
    - Coverage on all 2,293 snapshots with a made-up 2:1: 81.4% from the results
      alone (53,745 player bets wait for the lineups), 97.2% with match events.
      What's left needs per-player shots and fouls (the site has no football endpoint
      for them), corner minutes, penalties, goal kinds or in-play timing. Every
      market group seen has a rule or a reason.
    - Checks: 42 hand-worked tests; real results (Man City 5:0 Bradford; 22
      e-football matches, 98.1% settled; six matches with match events, 11,115
      options, 98.5% settled; ten multi-match specials); the statistics feed's goals
      against the half scores of seven matches; expected returns under each match's
      fitted goal model.
    - Readings from the odds: HT-FT 2858/2859 is "half-time result, then full-time
      double chance"; "Win In Interval" (9936, 9126) counts goals a to b; "Team Wins"
      (101) includes extra time and penalties.
    - `docs/settlement.md` has all of it.

## Not done

- Live lists (`LiveFeed/Get1x2_VZip`, `LiveFeed/GetChampsZip`) still return 406 with
  `country=213`; the live HTML page gives the ids.
- Penalties, goal kinds and per-player shots, fouls and tackles: neither the results
  nor the statistics feed's events give them, and the site's scripts call no football
  endpoint with per-player statistics. Red cards are known as counts only.
- Player bets on matches without match events (no `SGI`, e-football, small leagues)
  wait for the lineups: a player who didn't play is void, and that isn't known.
- Where the rules are silent the reading is the plain one: markets the rules don't
  name follow the general rule (a substitute's bets stand).

## Next steps, in order

All optional:

1. Run `snapshot --all --skip-existing` again before matches kick off: it adds new
   matches and writes the listing's `SGI` into kept snapshots, so `settle` can fetch
   their events and settle player bets.
2. Find the statistics feed's event types for penalties and red cards.
   `statisticfeed/api/v1/LineUps?gameId={SGI}` gives each player's events with the
   card's reason, `roles` (Goalkeeper) and the missing players; it could settle
   "yellow card for simulation" (9375) and "goalkeeper booked" (3507).
3. Live-update WebSocket, via a HAR capture from the user's browser (DevTools,
   Network, Preserve log, reload a match page, Save all as HAR). The site serves a
   JS-free page to automated clients, so don't automate a browser.
4. 3009's prices fit "2nd-half result & 2nd-half total" better than its name; it is
   settled by the name. The rules PDF doesn't mention it.

The analysis scripts are not committed; the method is described in the docs.

## What the next session needs

- Network access to `1xbet.et`. It is now allowed in the "mr-x1" cloud
  environment on both accounts. The CDN
  `v3.traincdn.com` was also allowed, but nothing needs it: the dictionaries and
  market templates are served from 1xbet.et.
- GitHub access to `dawit652/mr-x1` and this branch.
- Python 3, standard library only.

## Usage limits

- The user asked to keep working until the weekly limit reaches 98%, then hand over.
- Last reading, on the first account (17:01 UTC): 7-day window 95% used (resets
  2026-12-18 18:00 UTC). Sessions 2–6 couldn't read usage.

## Prompt to resume

> Read HANDOFF.md on branch claude/peaceful-bohr-6z1fwb of dawit652/mr-x1 and
> continue from "Next steps".
