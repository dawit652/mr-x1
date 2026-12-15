# Handoff: 1xbet.et football endpoint discovery

Status at 2026-12-15 ~16:50 UTC. Branch: `claude/eloquent-meitner-sf9egu`.

## Goal

Discover the 1xbet.et football API endpoints. The work started from the match page
for Manchester City vs Bradford City, England League Cup, event id 384802768.

## Done

- One confirmed endpoint, `service-api/LineFeed/GetGameZip`, which returns a match
  with all markets. The required `partner=658` is now known.
  Details: `docs/1xbet-football-endpoints.md`.
- Sample response: `samples/GetGameZip_384802768.json`.
- `tools/game_odds.py <event_id>` prints teams, kick-off, 1X2 odds, market groups
  and sub-games. Tested and working.
- The list endpoints (`GetSportsShortZip`, `GetChampsZip`, `Get1x2_VZip`) are
  identified but return HTTP 406. A parameter is missing, probably the numeric
  `country` and/or `gr`.

## Next steps, in order

1. Ask the user for a browser capture (HAR) of the site's own requests. Steps are
   in the doc under "How to capture the remaining endpoints". The site serves a
   JS-free page to automated clients, so use the user's own browser capture rather
   than automating a browser. Parse it to list every `/service-api/` URL with its
   params.
2. Fix the list endpoints with the captured params (sports → leagues → matches per
   league) and record them in the doc.
3. Check the LiveFeed equivalents, and whether live odds come over a WebSocket.
4. Map market group ids (`GE[].G`) and outcome types (`T`) to names.
5. Grow `tools/game_odds.py` into a small client: list leagues → list matches →
   match odds.

## What the next session needs

- Network access to host `1xbet.et`. It is allowed in the "mr-x1" cloud
  environment of the account that started this work. An environment on another
  account needs it added.
- GitHub access to `dawit652/mr-x1` and this branch.
- Python 3, standard library only.

## Usage limits when this was written (16:42 UTC)

- 5-hour window: 2% used, resets 2026-12-15 21:40 UTC.
- 7-day window: 94% used, resets 2026-12-18 18:00 UTC. This is the limit that was
  close to running out.

## Prompt to resume

> Read HANDOFF.md on branch claude/eloquent-meitner-sf9egu of dawit652/mr-x1 and
> continue from "Next steps".
