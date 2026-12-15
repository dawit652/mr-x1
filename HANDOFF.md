# Handoff: 1xbet.et football endpoint discovery

Status at 2026-12-15 ~17:00 UTC. Branch: `claude/eloquent-meitner-sf9egu`, continued on
`claude/peaceful-bohr-6z1fwb` (second account, 2026-12-15 evening).

## Goal

Discover the 1xbet.et football API endpoints. The work started from the match page
for Manchester City vs Bradford City, England League Cup, event 384802768.

## Done (all verified against the live site)

- The full pipeline works: **leagues → matches → pre-match odds**, and **live
  matches → live odds + score**. Endpoints, params and fields are in
  `docs/1xbet-football-endpoints.md`.
- The required feed params come from the public site config:
  `partner=232`, `gr=658` (`/bff-api/config/group/get?groups=b.core,d.core&lang=en`).
- `tools/football_feed.py`: CLI with `leagues` (207), `matches <leagueId>`, `live`
  and `game <id> [--live] [--json]`. Every command was tested.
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

## Not done

- The JSON list methods (`GetChampsZip`, `Get1x2_VZip`, `GetSportsShortZip`) exist
  but return HTTP 406 even with the site's own params. The HTML pages cover the
  same data, so this is optional. To fix it, ask the user for a browser HAR
  capture. The site serves a JS-free page to automated clients, so use the user's
  own browser capture rather than automating a browser.

## Next steps, in order

1. Name the remaining market codes (list in the doc, "Still unmapped"). Most are
   live-only or time-based (96, 309). The site's market-group
   names are already found (dictionary `v2_betting`, served from 1xbet.et), but
   they are keyed by slug, not by `G`. Map them by comparing odds with the match
   page in the user's browser, or get the betting-app bundle (which has the
   mapping) from a HAR.
2. Many of the remaining groups use minute ranges (`P` = start + end/1000) or a
   score as `P`. Naming them needs a model with goal timing (for example, goals
   spread evenly over 90 minutes) and a score-based check. 104's own goal / free
   kick pair is still open.
3. Optional: live-update WebSocket and the 406 list methods, both via a HAR from
   the user.

## What the next session needs

- Network access to `1xbet.et`. It is now allowed in the "mr-x1" cloud
  environment on both accounts. The CDN
  `v3.traincdn.com` was also allowed, but nothing needs it: the dictionaries are
  served from 1xbet.et.
- GitHub access to `dawit652/mr-x1` and this branch.
- Python 3, standard library only.

## Usage limits

- The user asked to keep working until the weekly limit reaches 98%, then hand over.
- Latest reading (17:01 UTC): 7-day window 95% used (resets 2026-12-18 18:00 UTC),
  5-hour window 13% (resets 2026-12-15 21:40 UTC).

## Prompt to resume

> Read HANDOFF.md on branch claude/eloquent-meitner-sf9egu of dawit652/mr-x1 and
> continue from "Next steps".
