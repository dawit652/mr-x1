# Handoff: 1xbet.et football endpoint discovery

Status at 2026-12-16. Branch: `claude/eloquent-meitner-sf9egu`, continued on
`claude/peaceful-bohr-6z1fwb` (sessions 2–6).

## Goal

Discover the 1xbet.et football API endpoints. The work started from the match page
for Manchester City vs Bradford City, England League Cup, event 384802768.

## Done (all verified against the live site)

- The full pipeline works: **leagues → matches → pre-match odds**, and **live
  matches → live odds + score**. Endpoints, params and fields are in
  `docs/1xbet-football-endpoints.md`.
- The required feed params come from the public site config:
  `partner=232`, `gr=658` (`/bff-api/config/group/get?groups=b.core,d.core&lang=en`).
- `tools/football_feed.py`: CLI with `leagues` (207), `matches <leagueId>`, `live`,
  `game <id> [--live] [--json] [--timing] [--tab N] [--all] [--group G,G] [--short]`
  and `names G ...`. Every command was tested.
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

## Not done

- The JSON list methods (`GetChampsZip`, `Get1x2_VZip`, `GetSportsShortZip`) exist
  but return HTTP 406 even with the site's own params. The HTML pages cover the
  same data, so this is optional. To fix it, ask the user for a browser HAR
  capture. The site serves a JS-free page to automated clients, so use the user's
  own browser capture rather than automating a browser.

## Next steps, in order

Naming is done: every group in the samples has the site's name. What is left is optional.

1. Live-update WebSocket and the 406 list methods, both via a HAR capture from the
   user's browser (DevTools, Network, Preserve log, reload a match page, Save all as
   HAR). The site serves a JS-free page to automated clients, so don't automate a
   browser.
2. Two names that the odds don't follow cleanly: 11's 2858 / 2859 ("HT-FT 1/2 X",
   "HT-FT 2/1 X") and 3009, whose prices fit "2nd-half result & 2nd-half total" better
   than its name. The site's betting rules may settle them.
3. The 103 groups named only in `docs/football-market-names.md` are mostly cards,
   corners, penalties and players. The Corners and Cards sub-games (fetched by their `I`) give those events'
   odds, as 281/283 showed, if anyone wants them checked.

The analysis scripts are not committed; the method is described in the doc.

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
