# Handoff: 1xbet.et football endpoint discovery

Status at 2026-12-15 ~17:00 UTC. Branch: `claude/eloquent-meitner-sf9egu`.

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

## Not done

- The JSON list methods (`GetChampsZip`, `Get1x2_VZip`, `GetSportsShortZip`) exist
  but return HTTP 406 even with the site's own params. The HTML pages cover the
  same data, so this is optional. To fix it, ask the user for a browser HAR
  capture. The site serves a JS-free page to automated clients, so use the user's
  own browser capture rather than automating a browser.

## Next steps, in order

1. Map market group ids (`GE[].G`) and outcome types (`T`) to names. Try the UI
   dictionaries listed in config `-1005`, which are probably on the CDN in config
   `669`, `v3.traincdn.com`. That host is not in the environment's allowlist yet.
2. Add totals and handicap lines to the tool's output once their field is
   confirmed (probably `P`).
3. Optional: live-update WebSocket and the 406 list methods, both via a HAR from
   the user.

## What the next session needs

- Network access to `1xbet.et`. It is allowed in this account's "mr-x1" cloud
  environment; an environment on another account needs it added. Market-name
  dictionaries may also need `v3.traincdn.com`.
- GitHub access to `dawit652/mr-x1` and this branch.
- Python 3, standard library only.

## Usage limits

- The user asked to keep working until the weekly limit reaches 98%, then hand over.
- At 16:56 UTC: 7-day window 95% used (resets 2026-12-18 18:00 UTC), 5-hour
  window 8% (resets 2026-12-15 21:40 UTC).

## Prompt to resume

> Read HANDOFF.md on branch claude/eloquent-meitner-sf9egu of dawit652/mr-x1 and
> continue from "Next steps".
