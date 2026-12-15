# 1xbet.et football API endpoints: findings

Last updated 2026-12-15. Starting point: the match page
`https://1xbet.et/en/line/football/119237-england-league-cup/384802768-manchester-city-bradford-city`.

All feed endpoints live under `https://1xbet.et/service-api/`. Responses are JSON
wrapped as `{"Success": bool, "Error": str, "ErrorCode": int, "Value": ...}`.

## Confirmed working

### Match details and all markets: `LineFeed/GetGameZip` (HTTP 200)

```bash
curl -s --compressed -H 'Accept: application/json' \
  'https://1xbet.et/service-api/LineFeed/GetGameZip?id=384802768&lng=en&partner=658&isSubGames=true&GroupEvents=true&countevents=250&grMode=4&marketType=1'
```

| Param | Value | Notes |
|---|---|---|
| `id` | `384802768` | Event id from the page URL (the number before the team slugs). Returned as `CI`. |
| `lng` | `en` | Language. The site's JS defaults to `ru`. |
| `partner` | `658` | **Required.** It is the site's project id, seen in `analytics?projectId=658`. |
| `isSubGames`, `GroupEvents`, `countevents`, `grMode`, `marketType` | `true`, `true`, `250`, `4`, `1` | Sent together and the call worked. I did not test which of them are required. |

A full sample response is in `samples/GetGameZip_384802768.json`, and
`python3 tools/game_odds.py 384802768` prints a summary.

Fields seen on `Value` for match 384802768:

| Field | Seen | Meaning |
|---|---|---|
| `I` | 769097739 | Feed-internal game id |
| `CI` | 384802768 | Constant id, the one used in page URLs and accepted as `id` |
| `SI` / `SN` | 1 / Football | Sport id and name (football = 1) |
| `LI` / `L` | 119237 / England. League Cup | League id (same as in the URL) and name |
| `CN` / `COI` | England / 231 | Country of the league |
| `O1`, `O1I` / `O2`, `O2I` | Manchester City, 1994 / Bradford City, 2126 | Teams and team ids |
| `S` | 1797364800 | Kick-off in Unix seconds, UTC (20:00 UTC, shown as 23:00 on the site, which uses UTC+3) |
| `EC` | 1323 | Number of betting outcomes |
| `MIS` | list of `{K, V}` | Match info: K=1 round, K=2 venue, K=9 temperature, K=11 country |
| `GE` | 15 groups | Markets. Each group is `{G: group id, GS, E: [[outcome, ...], ...]}` |
| `SG` | 34 entries | Sub-games such as 1st half, 2nd half, Corners and player duels. Each has its own `I`/`CI`, `PN` (period name) and `TG` (type). |

Each outcome is `{T: outcome type, C: odds (float), CV: odds (string), G, GS}`.
Totals and handicaps presumably carry the line in another field (often `P`), but I haven't checked that yet.

Market `G = 1` is **1X2**: `T=1` home 1.195, `T=2` draw 9.1, `T=3` away 14.5.
Other group ids on this match are still unmapped: 11581, 8, 100, 19, 11212, 11412, 17, 2, 15, 62, 20, 104, 8863, 136.

Fetching a sub-game should work by passing its `CI` as `id`, but this is untested.

## Exist but not working yet (HTTP 406)

These return `{"type":"feed/NotAcceptableException","status":406,...}`. That error
comes from the feed gateway, not a 404, so the endpoints exist but a required
parameter is missing or wrong. I tried them with `partner=658`, plus `country=1`,
`gr=658`, `virtualSports=true` and `groupChamps=true` in various combinations:

| Endpoint | What it should return |
|---|---|
| `LineFeed/GetSportsShortZip?sports=1&lng=en&partner=658` | Sports or league tree |
| `LineFeed/GetChampsZip?sport=1&lng=en&partner=658` | Football leagues (champs) |
| `LineFeed/Get1x2_VZip?sports=1&count=50&lng=en&mode=4&partner=658&getEmpty=true` | Upcoming football matches with main odds |
| `LineFeed/Get1x2_VZip?champs=119237&...` | Matches in one league |

The missing piece is most likely the numeric `country` id for Ethiopia and/or `gr`.
Read the exact query strings from a browser capture (see below) instead of guessing.

## Parameter names the site's own JS uses

From `/sys-static/shared-assets/Desktop/__shared_base-app_49d1ae0d5b.js` (its
`apiMethodFactory` definitions): `ref`, `partner`, `lng` (default `ru`), `country`,
`fcountry`, `whence`, `gr` (group id), `group`, `groupId`.

The same bundle calls these non-football paths:
`/service-api/gamespreview/GetGamesPreviewLight`, `GetGamesPreviewByGameIds`,
`GetGamesActions` and `getbanner`. The football feed client itself is in the
`/sys-static/sys-betting-app-static/...` JS bundles, which haven't been read yet.

## The three requests in the original screenshot

| Request | What it is |
|---|---|
| `get?groups=b.core,d.core,d.customize,...` | UI text and config groups, not odds |
| `analytics?projectId=658&domain=1xbet.et&country=et` | Analytics. It gave away the partner id `658`. |
| `ab.json` | A/B-test configuration |

The odds requests were missing because they ran before logging started.

## How to capture the remaining endpoints (in your own browser)

The site serves a JS-free SEO page to automated clients, so the reliable source is
a capture from a normal browser:

1. DevTools → **Network** → tick **Keep log** and select **All**, or at least Fetch/XHR and Socket.
2. Reload the match page. Then visit the football league list, one league page,
   the **Live** section and one live match.
3. Right-click the request list → **Save all as HAR (sanitized)**. If your Chrome
   only offers "with content", log out of the site first, because a HAR taken
   while logged in contains your session cookies.
4. Add the `.har` file to `captures/` in this repo, or attach it to the session.

To share a single request instead, right-click it → **Copy → Copy as cURL (bash)**
and paste it into the chat.

## Still to check

- LiveFeed equivalents (`/service-api/LiveFeed/GetGameZip`, `LiveFeed/Get1x2_VZip`)
- Whether live odds updates arrive over a WebSocket (check the Socket tab)
- A map from market group id (`G`) and outcome type (`T`) to names
