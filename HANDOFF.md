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
  command prints 1X2, double chance, totals and handicap at their main line.

## Not done

- The JSON list methods (`GetChampsZip`, `Get1x2_VZip`, `GetSportsShortZip`) exist
  but return HTTP 406 even with the site's own params. The HTML pages cover the
  same data, so this is optional. To fix it, ask the user for a browser HAR
  capture. The site serves a JS-free page to automated clients, so use the user's
  own browser capture rather than automating a browser.

## Next steps, in order

1. Name the remaining market codes (list in the doc). The site's market-group
   names are already found (dictionary `v2_betting`, served from 1xbet.et), but
   they are keyed by slug, not by `G`. Map them by comparing odds with the match
   page in the user's browser, or get the betting-app bundle (which has the
   mapping) from a HAR.
2. Name the second G=19 line (T 11273/11274, `P=2`) and G=11212 / G=11412.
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
