#!/usr/bin/env python3
"""Settle 1xbet.et football outcomes from a finished match's result. No network here:
tools/football_feed.py fetches the odds and the results and calls settle_snapshot().

A result item (service-api/result/web/api/v3/games) gives the score as "2:1 (1:0,1:1)":
the final score, then one score per period. Periods 1-2 are the halves and 3-4 extra time,
so "2:1 (0:1,1:0,0:0,1:0)" was 1:1 after 90 minutes. Its subGame list gives statistics
the same way ("Corners", "Yellow Cards", ...), and a cancelled match has status
"Match canceled". Bets settle on regular time, the two halves, as the site's rules say.

Each outcome gets one status:
    win, lose, void (stake back), half-win, half-lose (quarter lines), or
    unsettled, with the reason: the result doesn't decide it (goal minutes, goal order
    inside a half, players, penalties, cards) or the market has no rule here.
payout(status, odds) is what one unit staked returns.

The results give each half's score but no goal minutes. So a market that depends on
when goals came, or in which order within a half, is settled only when every order and
every minute consistent with the half scores gives the same answer; otherwise it is
left unsettled with the reason. A goal in a half's added time counts as minute 45 or 90.

The site's statistics feed adds the match events when it covers the match (see
football_feed.match_events): every goal and card with its minute and player, and the
lineups. With them the goal minutes and order are exact, and the goal, assist and card
markets of players settle: a player who sat on the bench all match is void.
"""
import collections
import itertools
import math
import re
import unicodedata

WIN, LOSE, VOID, HALF_WIN, HALF_LOSE, OPEN = "win", "lose", "void", "half-win", "half-lose", "unsettled"
SETTLED = (WIN, LOSE, VOID, HALF_WIN, HALF_LOSE)
HALVES = [(1, 45), (46, 90)]
CLOCK_END = {45: 46, 90: 91}   # added time on the clock: after 44:59 and 89:59
NO_MINUTES = "needs goal minutes, which the results don't give"
NO_ORDER = "needs the order of goals inside a half, which the results don't give"
NO_EVENTS = "needs match events (scorers, penalties, cards, goal types) the results don't give"
NO_PLAYERS = "needs player figures (who scored, shots, cards, ...), which the results don't give"
MAX_PATHS = 50000


def payout(status, odds):
    """What one unit staked returns."""
    return {WIN: odds, LOSE: 0.0, VOID: 1.0, HALF_WIN: (odds + 1) / 2, HALF_LOSE: 0.5}.get(status)


class Unsettled(Exception):
    """The result can't decide this outcome; the message says why."""


class Void(Exception):
    """The outcome is void whatever happened (a player who didn't play); the message says why."""


def known(value, why=NO_MINUTES):
    if value is None:
        raise Unsettled(why)
    return value


# ---------------------------------------------------------------- scores and periods

SCORE = re.compile(r"\s*(\d+)\s*:\s*(\d+)\s*(?:\(([^)]*)\))?")


def parse_score(text):
    """'2:1 (1:0,1:1)' -> ((2, 1), [(1, 0), (1, 1)]). The period list is None when the
    text has none; the whole return is None when the text isn't a score."""
    m = SCORE.match(text or "")
    if not m:
        return None
    total, periods = (int(m[1]), int(m[2])), None
    if m[3] is not None:
        periods = []
        for part in m[3].split(","):
            pm = re.fullmatch(r"\s*(\d+)\s*:\s*(\d+)\s*", part)
            if not pm:
                return total, None
            periods.append((int(pm[1]), int(pm[2])))
    return total, periods


class Period:
    """What a market group settles on: the match, one half, or a statistic (corners,
    cards, ...) of either. blocks are (home, away, first minute, last minute, half):
    one per half when only the half scores are known, one per goal when the minutes are."""

    def __init__(self, label, blocks, halves=None, clock=None):
        self.label, self.blocks, self.halves = label, blocks, halves
        self.h, self.a = sum(b[0] for b in blocks), sum(b[1] for b in blocks)
        self._paths = None
        # Each block's minutes on the clock, for the "from a:00 to b:59" markets: the
        # site counts a goal in added time after 44:59 or 89:59 (rule 8.26.21), so there
        # added time is minute 46 or 91. A block that may hold added time reaches it.
        self.clock = clock or [(s, CLOCK_END.get(e, e)) for _, _, s, e, _ in blocks]

    def __repr__(self):
        return f"Period({self.label!r}, {self.h}:{self.a}, halves={self.halves})"

    @classmethod
    def from_halves(cls, label, halves):
        (h1, a1), (h2, a2) = halves
        return cls(label, [(h1, a1, 1, 45, 0), (h2, a2, 46, 90, 1)], [(h1, a1), (h2, a2)])

    @classmethod
    def from_total(cls, label, total):
        return cls(label, [(total[0], total[1], 1, 90, None)])

    @classmethod
    def from_goals(cls, label, goals):
        """goals: (team, minute) or (team, minute, added) in the order scored; team 0
        home, 1 away; added time counts as minute 45 or 90, and added says whether the
        goal came in it (unknown when left out)."""
        blocks = [(1 - g[0], g[0], g[1], g[1], 0 if g[1] <= 45 else 1) for g in goals]

        def on_clock(g):
            m = g[1]
            if m not in CLOCK_END:
                return m, m
            if len(g) < 3:                     # in added time or not: either
                return m, CLOCK_END[m]
            return (CLOCK_END[m],) * 2 if g[2] else (m, m)
        halves = [(sum(b[0] for b in blocks if b[4] == i), sum(b[1] for b in blocks if b[4] == i)) for i in (0, 1)]
        return cls(label, blocks, halves, [on_clock(g) for g in goals])

    def half(self, i):
        """The same figures for one half only."""
        if self.halves is None:
            return None
        keep = [k for k, b in enumerate(self.blocks) if b[4] == i]
        if not keep:
            return Period(self.label, [(0, 0, *HALVES[i], i)])
        return Period(self.label, [self.blocks[k] for k in keep], clock=[self.clock[k] for k in keep])

    def need_halves(self):
        return known(self.halves, "needs the score of each half")

    def count(self, team):
        return self.h if team == 0 else self.a if team == 1 else self.h + self.a

    # -- goal order: every sequence of goals the blocks allow
    def paths(self):
        if self._paths is None:
            n = 1
            for h, a, *_ in self.blocks:
                n *= math.comb(h + a, h)
            if n > MAX_PATHS:
                raise Unsettled("too many goals to go through every order")
            seqs = [()]
            for i, (h, a, *_) in enumerate(self.blocks):
                arrangements = []
                for home_at in itertools.combinations(range(h + a), h):
                    home = set(home_at)
                    arrangements.append(tuple((0 if k in home else 1, i) for k in range(h + a)))
                seqs = [q + arr for q in seqs for arr in arrangements]
            self._paths = seqs
        return self._paths

    def agree(self, fn, why=NO_ORDER):
        """fn(path) for every goal order; the answer if they all agree."""
        values = {fn(p) for p in self.paths()}
        if len(values) != 1:
            raise Unsettled(why)
        return values.pop()

    # -- goal minutes: each goal lies somewhere in its block's minutes
    def _kth(self, k, team):
        seen = 0
        for i, b in enumerate(self.blocks):
            n = b[0] if team == 0 else b[1] if team == 1 else b[0] + b[1]
            if seen + n >= k:
                return i
            seen += n
        return None

    def kth_index(self, k, team=None):
        """The block of the k-th goal (of team, or of the match); None if there's none."""
        return self._kth(k, team)

    def kth_range(self, k, team=None):
        i = self._kth(k, team)
        return None if i is None else self.blocks[i][2:4]

    def kth_half(self, k, team=None):
        """The half (0 or 1) of the k-th goal; None if there's no such goal."""
        i = self._kth(k, team)
        return None if i is None else self.blocks[i][4]

    def last_range(self, team=None):
        for h, a, s, e, _ in reversed(self.blocks):
            if (h if team == 0 else a if team == 1 else h + a):
                return s, e
        return None

    def window(self, team, lo, hi, clock=False):
        """(fewest, most) goals of team (None: both) that can lie in minutes lo..hi; on
        the clock (see self.clock) for the "from a:00 to b:59" markets."""
        least = most = 0
        for (h, a, *_), (s, e) in zip(self.blocks, self.clock if clock else ((b[2], b[3]) for b in self.blocks)):
            n = h if team == 0 else a if team == 1 else h + a
            if not n or hi < s or lo > e:
                continue
            most += n
            if lo <= s and hi >= e:
                least += n
        return least, most

    def states(self, minute):
        """Every (home, away) score possible at the end of a minute."""
        fh = fa = ph = pa = 0
        for h, a, s, e, _ in self.blocks:
            if e <= minute:
                fh, fa = fh + h, fa + a
            elif s <= minute:
                ph, pa = ph + h, pa + a
        return {(fh + i, fa + j) for i in range(ph + 1) for j in range(pa + 1)}

    def minute_sum(self, team=None):
        """(least, most) sum of goal minutes."""
        least = most = 0
        for h, a, s, e, _ in self.blocks:
            n = h if team == 0 else a if team == 1 else h + a
            least, most = least + n * s, most + n * e
        return least, most


TOO_CLOSE = "too close to the line for whole goal minutes"


def goal_minutes(period):
    """[(minute, team)] of every goal in the order scored, when the match events give
    them; else None. Only for the whole match."""
    if period.label != "match":
        return None
    goals = []
    for h, a, first, last, _ in period.blocks:
        if h + a and first != last:
            return None
        goals += [(first, 0)] * h + [(first, 1)] * a
    return goals


def gaps(minutes):
    """The whole minutes between goals in minutes [m1, m2, ...] of a 90-minute match, as
    the site counts them (rule 8.26.77): added time isn't counted, a goal in it is in
    minute 45 or 90, and only completed minutes count. A goal in minute m (m-1:00 to
    m-1:59) leaves m - 1 minutes before it, then m' - m - 1 up to the next goal in minute
    m', and 90 - m after the last: goals at 11:01 and 15:59 leave 3 minutes between them."""
    out, prev = [], None
    for m in minutes:
        out.append(m - 1 if prev is None else max(0, m - prev - 1))
        prev = m
    out.append(90 if prev is None else 90 - prev)
    return out


def spells(period):
    """The match as spells between goals, (score, fewest minutes, most minutes), when
    every goal's minute is known (from the match events); else None. The minutes are
    whole minutes of a 90-minute match (see gaps), so fewest and most are the same."""
    goals = goal_minutes(period)
    if goals is None:
        return None
    out, score = [], (0, 0)
    for (minute, team), length in zip(goals + [(None, None)], gaps([m for m, _ in goals])):
        out.append((score, length, length))
        if minute is not None:
            score = (score[0] + 1, score[1]) if team == 0 else (score[0], score[1] + 1)
    return out


def time_under(least, most, p):
    """Whether a time of least to most minutes is under p."""
    if most < p:
        return True
    if least > p:
        return False
    raise Unsettled(TOO_CLOSE)


def inside(rng, lo, hi):
    """Whether minutes rng lie in lo..hi: True, False, or None when they straddle it."""
    if rng is None:
        return False
    s, e = rng
    if lo <= s and e <= hi:
        return True
    if e < lo or s > hi:
        return False
    return None


def by_states(period, minute, fn):
    values = {fn(h, a) for h, a in period.states(minute)}
    if len(values) != 1:
        raise Unsettled(NO_MINUTES)
    return values.pop()


# -- goal orders
def running(path):
    h = a = 0
    yield 0, 0
    for team, _ in path:
        h, a = (h + 1, a) if team == 0 else (h, a + 1)
        yield h, a


def nth_team(path, n):
    return path[n - 1][0] if 0 < n <= len(path) else None


def max_lead(path, team):
    return max((h - a if team == 0 else a - h) for h, a in running(path))


def max_run(path, team):
    best = run = 0
    for t, _ in path:
        run = run + 1 if t == team else 0
        best = max(best, run)
    return best


def race(period, n):
    """The team that reaches n first, or None. Only the block each team got there in
    matters: the same block for both can go either way."""
    home, away = period.kth_index(n, 0), period.kth_index(n, 1)
    if home is None or away is None:
        return None if home == away else 0 if away is None else 1
    if home == away:
        raise Unsettled(NO_ORDER)
    return 0 if home < away else 1


def passes(path, score):
    return any(s == score for s in running(path))


def after(path, n):
    """The score after the first n goals."""
    return list(running(path))[n] if n <= len(path) else None


# ---------------------------------------------------------------- lines and P decoding

def line(x, p):
    """Settle 'x over p': above wins, equal is void; a quarter line splits the stake in two."""
    q = round(p * 4)
    if q % 2:
        return combine(line(x, (q - 1) / 4), line(x, (q + 1) / 4))
    return WIN if x > p else VOID if x == p else LOSE


def combine(a, b):
    if a == b:
        return a
    pair = {a, b}
    if pair == {WIN, VOID}:
        return HALF_WIN
    if pair == {LOSE, VOID}:
        return HALF_LOSE
    raise Unsettled("inconsistent quarter line")


def over(x, p):
    if x == p:
        raise Unsettled("the result lands on the line")
    return x > p


def under(x, p):
    return not over(x, p)


def split(p, scale):
    """p = whole + part/scale, both whole numbers; the sign stays on the whole part."""
    whole = int(p)
    return whole, abs(round((p - whole) * scale))


def score(p):                       # h + a/1000
    return split(p or 0, 1000)


def span(p):                        # a + b/1000: from a to b (minutes, goals, a margin)
    a, b = split(p or 0, 1000)
    return a, b if b else 90


def goal_range(p):                  # a + b/1000: from a to b goals
    return split(p or 0, 1000)


def two_lines(p):                   # L1*100 + L2/100
    whole = int(p)
    return whole / 100, round(abs(p - whole) * 100, 6)


def line_by_minute(p):              # L*100 + M/1000
    whole = int(p)
    return whole / 100, abs(round((p - whole) * 1000))


def line_by_clock(p):               # L*100 + a/100 + b/10^4: from a:00 to b:59
    whole = int(p)
    f = abs(p - whole) * 100
    a = int(round(f, 6))
    b = round((f - a) * 100)
    return whole / 100, a + 1, b + 1


def two_scores(p):                  # x1*100 + y1 + x2/100 + y2/10^4
    whole = int(p)
    f = round((p - whole) * 100, 6)
    return {(whole // 100, whole % 100), (int(f), round((f - int(f)) * 100))}


def three_scores(p):                # h1*10^6 + a1*10^4 + h2*100 + a2 + h3/100 + a3/10^4
    whole = int(p)
    f = round((p - whole) * 100, 6)
    return {(whole // 10 ** 6, whole // 10 ** 4 % 100), (whole // 100 % 100, whole % 100),
            (int(f), round((f - int(f)) * 100))}


def hcap_total(p):                  # handicap*1000 + total/1000
    whole = int(p)
    return whole / 1000, round(abs(p - whole) * 1000, 6)


# ---------------------------------------------------------------- the rules

FLIP = {WIN: LOSE, LOSE: WIN, HALF_WIN: HALF_LOSE, HALF_LOSE: HALF_WIN, VOID: VOID}


def NO(f):
    """The "No" side of a Yes/No pair."""
    def no(x, p):
        r = f(x, p)
        return (not r) if isinstance(r, bool) else FLIP[r]
    return no


def res(h, a):
    return 1 if h > a else 2 if h < a else 0


def btts(x):
    return x.h > 0 and x.a > 0


def team_count(x, team):
    return x.h if team == 0 else x.a


def first_in(x, team, lo, hi):
    """The team's (or the match's) first goal is in minutes lo..hi."""
    return known(inside(x.s.kth_range(1, team), lo, hi))


def last_in(x, team, lo, hi):
    return known(inside(x.s.last_range(team), lo, hi))


def in_window(x, team, lo, hi, n=1, clock=False):
    """At least n goals of team (None: both) in minutes lo..hi (on the clock: see Period)."""
    least, most = x.s.window(team, lo, hi, clock)
    if least >= n:
        return True
    if most < n:
        return False
    raise Unsettled(NO_MINUTES)


def first_team(x):
    return x.s.agree(lambda p: nth_team(p, 1))


def scores_goal(x, team, n):
    """The team scores the match's n-th goal."""
    return x.h + x.a >= n and x.s.agree(lambda q: nth_team(q, int(n)) == team)


def half_of_goal(x, k, team=None):
    """The half (0 or 1) of the k-th goal of team (None: the match); None if there's none."""
    x.s.need_halves()
    return x.s.kth_half(k, team)


def trailed_by(x, team, n=1):
    """The team was n or more goals behind at some point."""
    return x.s.agree(lambda p: max_lead(p, 1 - team) >= n)


def led_by(x, team, n=1):
    return x.s.agree(lambda p: max_lead(p, team) >= n)


def halves_of(x, team=None):
    return [h if team == 0 else a if team == 1 else h + a for h, a in x.s.need_halves()]


def one_end(x, team=None):
    """All the goals went in at one end. The teams change ends at half time, so a team's
    goals of both halves are at different ends, and the home side's first-half goals go
    in at the end where the away side scores after the break. No goals: no."""
    (h1, a1), (h2, a2) = x.s.need_halves()
    ends = (h1, h2) if team == 0 else (a1, a2) if team == 1 else (h1 + a2, a1 + h2)
    return sum(ends) > 0 and min(ends) == 0


# -- multi-match specials: their markets count over the matches the special adds up, on
#    each match's regular time, as its own score does.
def matches_of(x):
    return x.result.member_scores()


def count_of(x, test):
    return sum(1 for h, a in matches_of(x) if test(h, a))


def over_under(over_t, under_t, figure):
    """Rules for an Over/Under pair on figure(x)."""
    return {over_t: lambda x, p: line(figure(x), p), under_t: lambda x, p: line(-figure(x), -p)}


def matches_past(x, p, more):
    """Matches whose total is over (more) or under the first of P's two lines, and P's
    second line: 150.025 = over 1.5 goals, 2.5 matches."""
    goals, count = two_lines(p)
    totals = [h + a for h, a in matches_of(x)]
    if goals in totals:
        raise Unsettled("a match's total lands on the line")
    return sum(1 for t in totals if (t > goals) == more), count


def teams_on(x, p):
    """Teams that scored exactly N goals, and the line: 100.025 = 1 goal, 2.5 teams."""
    goals, count = two_lines(p)
    return sum((h == goals) + (a == goals) for h, a in matches_of(x)), count


def matches_with_scores(x, p):
    """Matches that ended a-b or b-a, and the line: 150201.0102 = 1.5 matches, 2-1 or 1-2."""
    whole = int(p)
    scores = two_scores(whole % 1000 + (p - whole))
    return sum(1 for m in matches_of(x) if m in scores), whole // 1000 / 100


def all_matches(x, test):
    return all(test(h, a) for h, a in matches_of(x))


def each_total(x, p, more):
    totals = [h + a for h, a in matches_of(x)]
    if p in totals:
        raise Unsettled("a match's total lands on the line")
    return all((t > p) == more for t in totals)


def with_overtime(x, shootout):
    """Matches of the special that went to extra time, or to a shoot-out."""
    n = 0
    for m in x.result.members or []:
        n += (m.overtime()[1] is not None) if shootout else m.extra_time_played()
    matches_of(x)   # the matches are all there and add up
    return n


def half_results(x):
    return [res(h, a) for h, a in x.s.need_halves()]


def first_half(x):
    """(home, away) in the first half: a 1st-half sub-game's own figures, else its period's."""
    if x.s.label.startswith("1st half"):
        return x.h, x.a
    return x.s.need_halves()[0]


def stat(x, title):
    s = x.stats.get(title)
    if s is None:
        raise Unsettled(f"no '{title}' figure in the result")
    return s


# -- player markets: a player's goals are at most his team's, and his team is the
#    outcome's PL.T (1 home, 2 away). Decided only when the score rules the player out.
#    Without a team, the match's goals bound the player's.
def player_team(x):
    """0 for a home player, 1 for an away player, None when the outcome doesn't say."""
    t = (x.pl or {}).get("T")
    return t - 1 if t in (1, 2) else None


def team_goals(x):
    team = player_team(x)
    return x.h + x.a if team is None else (x.h, x.a)[team]


# How the site's football rules (section 8.26 of its rules, /agreements-legacy-api/rulespdf)
# treat a player who didn't start. A player who didn't play at all is void everywhere
# (general rule 13). Then:
# - "To Score A Goal", "To Score First Goal", "Player Will Score Over/Under" (rules 24, 25,
#   27) and "Player vs Team" (66): bets stand only on the starting 11, a substitute's are void;
STARTERS_ONLY = {(119, 832), (117, 833), (117, 4874), (117, 4875), (737, 1444), (737, 1445),
                 (3247, 4478), (3247, 4479), (3249, 4480), (3249, 4481)}
# - "Including substitutes" (rule 81): void unless the player started; the bet then counts
#   him and whoever replaced him, down the whole chain of substitutions (chain_record);
INCLUDING_SUBSTITUTES = {11142, 11143, 11144, 11296, 11566, 11567, 11568, 11570, 11571, 11586,
                         11587, 11588, 11591}
# - any other player bet stands once the player has played, as a substitute too ("To Score
#   A Goal At Any Time", rule 26); a "Scorecast" (rule 42) is void when he came on after
#   the first goal (first_goal_rules).


def starters_only(x):
    return (x.group.get("G"), getattr(x, "t", None)) in STARTERS_ONLY or x.group.get("G") in INCLUDING_SUBSTITUTES


def who_played(x, team=None):
    """The outcome's players in the match events, [(team, name in the lineups)]: one, or
    two for "A/B" outcomes; None when there are no events (then x.lineups_unknown says
    what the bet needs: the player "started" or "played"). The team is the outcome's PL.T
    (or the market's), else whichever squad has the name. Void when they all sat on the
    bench all match or weren't in the squad, or when the player came on as a substitute
    in a market for the starting 11 only; unsettled when the lineups don't have one or
    when only some of the players played."""
    ev = x.result.events if x.result else None
    if ev is None:
        x.lineups_unknown = getattr(x, "lineups_unknown", None) or ("started" if starters_only(x) else "played")
        return None
    names = [n.strip() for n in (x.pl or {}).get("N", "").split("/") if n.strip()]
    if team is None and len(names) == 1:
        team = player_team(x)
    people = []
    for n in names:
        teams = (team,) if team is not None else (0, 1)
        found = [(t, *ev.find(t, n)) for t in teams]
        found = [f for f in found if f[1]]
        if len(found) == 1:
            people.append(found[0])
        elif not found and all(ev.absent(t, n) for t in teams):
            people.append((teams[0], "absent", n))
        else:
            raise Unsettled("the player isn't in the match's lineups (or his name is spelled differently)")
    if not people:
        raise Unsettled("the outcome doesn't name its player")
    roles = {role for _, role, _ in people}
    if roles <= {"bench", "absent"}:
        why = "wasn't in the squad" if roles == {"absent"} else "didn't play"
        raise Void(f"the player {why}" if len(people) == 1 else f"the players {why}")
    if roles & {"bench", "absent"}:
        raise Unsettled("one of the players didn't play: the site's rules decide")
    if "came on" in roles and starters_only(x):
        raise Void("the player came on as a substitute: this market stands only for the starting 11")
    return [(t, n) for t, _, n in people]


def chain_record(x):
    """An "Including substitutes" outcome (rule 8.26.81): (goals, goals assisted) of the
    player, who must have started, and of every player who replaced him down the chain of
    substitutions, in regular time, own goals aside; None when there are no events."""
    people = who_played(x)
    if people is None:
        return None
    if len(people) != 1:
        raise Unsettled("an outcome on several players")
    team, name = people[0]
    names = set(x.result.events.chain(team, name))
    goals = [g for g in x.result.events.goals if g["team"] == team and not g["own"]]
    return [g for g in goals if g["player"] in names], [g for g in goals if names & set(g.get("assists") or [])]


def chain_any(pick):
    """Yes when pick((goals, assists)) of the chain isn't empty; without events, lost when
    the player's team didn't score."""
    def f(x, p):
        rec = chain_record(x)
        if rec is not None:
            return bool(pick(rec))
        if team_goals(x) == 0:
            return False
        raise Unsettled(NO_PLAYERS)
    return f


def chain_goal(x, last=False):
    """The chain scored the match's first (last) goal."""
    rec = chain_record(x)
    if rec is None:
        return player_goal(x, first=not last, last=last)
    goals = x.result.events.goals
    if not goals:
        return False
    g = goals[-1] if last else goals[0]
    if g["own"]:
        raise Unsettled("an own goal was that goal: the site's rules decide")
    return any(g is mine for mine in rec[0])


def chain_total(x, p):
    """The chain's goals over P. When its players scored apart, the rules don't say
    whether their goals add up: decided only when both readings agree."""
    rec = chain_record(x)
    if rec is None:
        return player_total(True)(x, p)
    together = line(len(rec[0]), p)
    apart = line(max(collections.Counter(g["player"] for g in rec[0]).values(), default=0), p)
    if together != apart:
        raise Unsettled("the player and his replacement scored apart: the rules don't say whether that adds up")
    return together


def chain_goal_kind(x, p):
    """A header, a goal from outside the box by the chain: lost when it didn't score."""
    if not chain_any(lambda rec: rec[0])(x, p):
        return False
    raise Unsettled("needs the kind of each goal, which the match events don't give")


def record_of(ev, team, name):
    """(goals, goals assisted) of one player in regular time, own goals aside."""
    goals = [g for g in ev.goals if g["team"] == team and not g["own"]]
    return [g for g in goals if g["player"] == name], [g for g in goals if name in (g.get("assists") or [])]


def player_record(x, team=None):
    """The outcome's player in the match events: (his goals, the goals he assisted) in
    regular time, own goals aside; None when there are no events (see who_played)."""
    people = who_played(x, team)
    if people is None:
        return None
    if len(people) != 1:
        raise Unsettled("an outcome on several players")
    return record_of(x.result.events, *people[0])


def pair_market(fn, none_if_goalless=True):
    """An "A/B" outcome: fn(x, [(goals, assists) of each]) with the events; without them,
    lost when nobody scored, else unknown."""
    def f(x, p):
        people = who_played(x)
        if people is None:
            if none_if_goalless and TOTAL(x) == 0:
                return False
            raise Unsettled(NO_PLAYERS)
        return fn(x, [record_of(x.result.events, t, n) for t, n in people])
    return f


def pair_first_goal(x, records):
    goals = x.result.events.goals
    if not goals:
        return False
    if goals[0]["own"]:
        raise Unsettled("an own goal was the first goal: the site's rules decide")
    return any(goals[0] is g for rec in records for g in rec[0])


def player_scores(x, n=1):
    """The player scored n goals or more: lost when his team scored fewer."""
    rec = player_record(x)
    if rec is not None:
        return len(rec[0]) >= n
    if team_goals(x) < n:
        return False
    raise Unsettled(NO_PLAYERS)


def player_total(over):
    """The player's goals over/under P: decided when his team scored fewer than P."""
    def f(x, p):
        rec = player_record(x)
        if rec is not None:
            n = len(rec[0])
            return line(n, p) if over else line(-n, -p)
        if team_goals(x) < p:
            return not over
        raise Unsettled(NO_PLAYERS)
    return f


def player_exactly(x, p):
    n = int(p)
    rec = player_record(x)
    if rec is not None:
        return len(rec[0]) == n
    if team_goals(x) < n:
        return False
    if team_goals(x) == 0:
        return True
    raise Unsettled(NO_PLAYERS)


def player_and(cond):
    """The player scores and cond(x, p): lost when cond fails or his team didn't score."""
    def f(x, p):
        player_record(x)            # a player who didn't play makes it void, whatever cond says
        if not cond(x, p):
            return False
        return player_scores(x)
    return f


def player_assists(x, p):
    rec = player_record(x)
    if rec is not None:
        return len(rec[1]) > 0
    if team_goals(x) == 0:
        return False
    raise Unsettled(NO_PLAYERS)


def player_goal_kind(x, p):
    """A header, a goal from outside the box: lost when the player didn't score."""
    rec = player_record(x)
    if rec is not None:
        if not rec[0]:
            return False
        raise Unsettled("needs the kind of each goal, which the match events don't give")
    return player_scores(x)


def player_cards(x):
    """The player's (yellow, red) cards in regular time from the match events."""
    team, name = who_played(x)[0]
    ev = x.result.events
    if ev.cards is None:
        raise Unsettled("needs the match's cards")
    mine = [c for c in ev.cards if c["team"] == team and c["player"] == name]
    return sum(1 for c in mine if not c["red"]), sum(1 for c in mine if c["red"])


def player_yellow_cards(over):
    def f(x, p):
        if x.result.events is None:
            raise Unsettled(NO_PLAYERS)
        n = player_cards(x)[0]
        return line(n, p) if over else line(-n, -p)
    return f


def player_sent_off(x, p):
    ev = x.result.events
    if ev is None:
        raise Unsettled(NO_PLAYERS)
    team, _ = who_played(x)[0]
    if ev.red_cards is not None and ev.red_cards[team] == 0:
        return False
    return player_cards(x)[1] > 0


def no_sending_off(x, p):
    ev = x.result.events
    if ev is None or ev.red_cards is None:
        raise Unsettled(NO_EVENTS)
    return sum(ev.red_cards) == 0


def first_card(x, p):
    """The player got the match's first card."""
    if x.result.events is None:
        raise Unsettled(NO_PLAYERS)
    player_record(x)
    ev = x.result.events
    if ev.cards is None:
        raise Unsettled("needs the match's cards")
    if not ev.cards:
        return False
    first = ev.cards[0]
    if len(ev.cards) > 1 and ev.cards[1]["minute"] == first["minute"]:
        raise Unsettled("two cards in the same minute")
    team, name = who_played(x)[0]
    return first["team"] == team and first["player"] == name


def anyone_scores(n, exactly=False):
    """Some player scored n goals or more (own goals aside). exactly: a brace is exactly
    two goals and a hat-trick exactly three (rule 8.26.29: "A Player To Score Two Goals -
    Yes" loses once a hat-trick is scored), so a player who scored more makes it lose."""
    def f(x, p):
        if max(x.h, x.a) < n:
            return False
        ev = x.result.events if x.result else None
        if ev is None:
            raise Unsettled(NO_PLAYERS)
        counts = collections.Counter((g["team"], g["player"]) for g in ev.goals if not g["own"]).values()
        if exactly:
            return n in counts and max(counts) == n
        return max(counts, default=0) >= n
    return f


def or_events(fn, fallback):
    """fn(x, p, events) when the match events are known, else fallback(x, p)."""
    def f(x, p):
        ev = x.result.events if x.result else None
        return fallback(x, p) if ev is None else fn(x, p, ev)
    return f


def no_events(x, p):
    raise Unsettled(NO_EVENTS)


def card_in_first5(x):
    """A card (yellow or red) in minutes 1-5, from the match events' card minutes."""
    ev = x.result.events if x.result else None
    if ev is None or ev.cards is None:
        raise Unsettled(NO_EVENTS)
    return any(c["minute"] <= 5 for c in ev.cards)


def sent_off(x, team=None):
    """A player (of team 0 home, 1 away) was sent off in regular time, from the events'
    red card count."""
    ev = x.result.events if x.result else None
    if ev is None or ev.red_cards is None:
        raise Unsettled(NO_EVENTS)
    n = sum(ev.red_cards) if team is None else ev.red_cards[team]
    if n and x.result.periods and len(x.result.periods) > 2:
        raise Unsettled("the sending off may have come in extra time")
    return n > 0


def unless_sent_off(value, when):
    """Penalty-and-sending-off combinations: value when sent_off(x) == when, else they
    need the penalties, which the events don't mark."""
    def f(x, p):
        if sent_off(x) == when:
            return value
        raise Unsettled("needs the penalties, which the match events don't mark")
    return f


def injury_time_goal(second_half_only=False):
    def f(x, p, ev):
        if any("added" not in g for g in ev.goals):
            raise Unsettled(NO_MINUTES)
        return any(g["added"] > 0 and (g["half"] == 1 or not second_half_only) for g in ev.goals)
    return f


def substitute_scored(x, p, ev):
    """A player who came on scored (own goals aside)."""
    for g in ev.goals:
        if g["own"]:
            continue
        role, _ = ev.find(g["team"], g["player"])
        if role is None:
            raise Unsettled("a scorer isn't in the lineups")
        if role == "came on":
            return True
    return False


def nth_goal_kind(own):
    """Goal number P is an own goal (own=True), or of another kind (header, penalty, ...):
    those lose when it was an own goal and are unknown otherwise."""
    def f(x, p):
        n = int(p)
        if TOTAL(x) < n:
            return False
        ev = x.result.events if x.result else None
        if ev is None:
            raise Unsettled(NO_EVENTS)
        g = ev.goals[n - 1]
        if own or g["own"]:
            return g["own"] == own
        raise Unsettled("needs how each goal was scored, which the match events don't give")
    return f


def team_scorer(team, last=False):
    """The player scored his team's first (last) goal."""
    def f(x, p):
        rec = player_record(x, team)
        if rec is None:
            return zero_goals(lambda x: (x.h, x.a)[team], True)(x, p)
        theirs = [g for g in x.result.events.goals if g["team"] == team]
        if not theirs:
            return False
        g = theirs[-1] if last else theirs[0]
        if g["own"]:
            raise Unsettled("that goal was an own goal: the site's rules decide")
        return any(g is mine for mine in rec[0])
    return f


def player_goal(x, first=True, last=False, both=False):
    """The player scored the match's first and/or last goal: lost when nobody scored, his
    team didn't, or the goal is known to be the other team's. both: first and last."""
    rec = player_record(x)
    if rec is not None:
        goals = x.result.events.goals
        if not goals:
            return False
        picks = ([goals[0]] if first else []) + ([goals[-1]] if last else [])
        if any(g["own"] for g in picks):
            raise Unsettled("an own goal was the first or last goal: the site's rules decide")
        hits = [any(g is mine for mine in rec[0]) for g in picks]
        return all(hits) if both else any(hits)
    team = player_team(x)
    if team_goals(x) == 0:
        return False
    if team is None:
        raise Unsettled(NO_PLAYERS)

    def theirs(pick):
        try:
            return x.s.agree(lambda q: pick(q)[0] != team)
        except Unsettled:
            return False
    out = [theirs(lambda q: q[0])] if first else []
    out += [theirs(lambda q: q[-1])] if last else []
    if (any(out) if both or len(out) == 1 else all(out)):
        return False
    raise Unsettled(NO_PLAYERS)


def player_both_halves(x, p):
    rec = player_record(x)
    if rec is not None:
        return {g["half"] for g in rec[0]} == {0, 1}
    team = player_team(x)
    if any((sum(half) if team is None else half[team]) == 0 for half in x.s.need_halves()):
        return False
    raise Unsettled(NO_PLAYERS)


def player_in_window(x, p):
    """The player scored from a:00 to b:00 (P = a + b/1000): lost when his team can't have."""
    a, b = span(p)
    rec = player_record(x)
    if rec is not None:
        return any(a + 1 <= g["minute"] <= b for g in rec[0])
    if x.s.window(player_team(x), a + 1, b)[1] == 0:
        return False
    raise Unsettled(NO_PLAYERS)


def first_goal_rules(x):
    """Rule 8.26.42 ("Player To Score First Goal And ..."): void when the player came on
    after the first goal, or put it into his own net."""
    people = who_played(x)
    if people is None:
        x.lineups_unknown = "played from before the first goal"
        return
    ev = x.result.events
    if not ev.goals:
        return
    (team, name), first = people[0], ev.goals[0]
    if first["own"] and first["player"] == name and first["team"] != team:
        raise Void("the player scored the first goal into his own net")
    if ev.find(team, name)[0] == "came on":
        on, goal = ev.came_on_at(team, name), (first["half"], first["minute"], first.get("added", 0))
        if on[:2] == goal[:2]:
            raise Unsettled("the player came on in the minute of the first goal")
        if on > goal:
            raise Void("the player came on after the first goal")


def scored_first(x):
    """The player scored the match's first goal; an own goal first is nobody's."""
    rec = player_record(x)
    if rec is None:
        return player_goal(x)
    goals = x.result.events.goals
    return bool(goals) and not goals[0]["own"] and any(goals[0] is g for g in rec[0])


def first_and(cond):
    """The player scores the first goal and cond(x) (the match result)."""
    def f(x, p):
        first_goal_rules(x)
        if TOTAL(x) == 0 or not cond(x):
            return False
        return scored_first(x)
    return f


def scorecast(x, p):
    """The player scores the first goal and the match ends P (h + a/1000)."""
    first_goal_rules(x)
    if (x.h, x.a) != score(p):
        return False
    return scored_first(x)


def scorecast_other(x, p):
    """The player scores the first goal and the match ends in a score his scorecast list
    doesn't offer."""
    first_goal_rules(x)
    if TOTAL(x) == 0:
        return False
    me = (x.pl or {}).get("I")
    offered = {score(o.get("P", 0)) for col in x.group.get("E", []) for o in col
               if o["T"] == 1505 and (o.get("PL") or {}).get("I") == me}
    if (x.h, x.a) in offered:
        return False
    if x.result.events is None:
        raise Unsettled(NO_PLAYERS)
    return scored_first(x)


def other_score(t):
    """The match ends in a score the outcomes T of this player don't offer."""
    def cond(x, p):
        me = (x.pl or {}).get("I")
        return (x.h, x.a) not in {score(o.get("P", 0)) for col in x.group.get("E", []) for o in col
                                  if o["T"] == t and (o.get("PL") or {}).get("I") == me}
    return cond


def player_half_goal(half):
    """The player scored in the half: lost when his team didn't."""
    def f(x, p):
        rec = player_record(x)
        if rec is not None:
            return any(g["half"] == half for g in rec[0])
        team, h = player_team(x), x.s.need_halves()[half]
        if (sum(h) if team is None else h[team]) == 0:
            return False
        raise Unsettled(NO_PLAYERS)
    return f


def player_goal_assist(both):
    """The player scored and (or) assisted: a goal and an assist take two of his team's goals."""
    def f(x, p):
        rec = player_record(x)
        if rec is not None:
            return bool(rec[0]) and bool(rec[1]) if both else bool(rec[0]) or bool(rec[1])
        if team_goals(x) < (2 if both else 1):
            return False
        raise Unsettled(NO_PLAYERS)
    return f


def player_count(what):
    """The player's goals, assists or both over P: at most his team's goals."""
    def f(x, p):
        rec = player_record(x)
        if rec is not None:
            return line(sum(len(rec[i]) for i in what), p)
        if team_goals(x) < p:
            return False
        raise Unsettled(NO_PLAYERS)
    return f


def player_beats_team(other):
    """The player scores more goals than the other team ("Player vs Team", rule 8.26.66)."""
    def f(x, p):
        theirs = (x.h, x.a)[other]
        rec = player_record(x)
        if rec is not None:
            return len(rec[0]) > theirs
        if team_goals(x) <= theirs:
            return False
        raise Unsettled(NO_PLAYERS)
    return f


def through(team, cond, qualify=True):
    """cond(x, p) in regular time, and team (0 home, 1 away) goes through (or doesn't).
    Lost as soon as cond fails; otherwise it needs to know who went through."""
    def f(x, p):
        if not cond(x, p):
            return False
        return (x.qualifier() == team) == qualify
    return f


def interval_winner(x, p):
    """Who scored more of the match's goals a..b (P = a + b/1000): 0 home, 1 away, None
    level; "incomplete" when fewer than b goals were scored."""
    a, b = goal_range(p)
    if x.h + x.a < b:
        return "incomplete"

    def winner(q):
        home = sum(1 for team, _ in q[a - 1:b] if team == 0)
        away = b - a + 1 - home
        return 0 if home > away else 1 if away > home else None
    return x.s.agree(winner)


def clock_window(p):                # a + b/1000: from a:00 to b:59, i.e. minutes a+1..b+1
    a, b = split(p or 0, 1000)
    return a + 1, b + 1


def won_half(team):
    return lambda x, p: half_results(x)[int(p) - 1] == (1 if team == 0 else 2)


def zero_goals(count, yes):
    """Yes/No markets on a kind of goal: with no goals at all, Yes loses and No wins."""
    def f(x, p):
        if count(x) == 0:
            return not yes
        raise Unsettled(NO_EVENTS)
    return f


def order_market(fn):
    """fn(x, path) -> bool, over every goal order."""
    return lambda x, p: x.s.agree(lambda path: fn(x, p, path))


TOTAL = lambda x: x.h + x.a  # noqa: E731

# -- the result's text lines: accumulator figures and performance points
def text_figures(x, title):
    """The figures of one of the result's text lines, e.g. "Goals: 5 Corners: 8 Cards: 1"
    or "Match total: 84 pts. Performance Team 1: 76 pts. ..." -> {"goals": 5, ...}."""
    text = (x.result.texts if x.result else {}).get(title)
    if not text:
        raise Unsettled(f"the result has no '{title}' figures")
    return {k.strip().lower(): int(v) for k, v in re.findall(r"([A-Za-z][A-Za-z0-9 ]*?)\s*:\s*(-?\d+)", text)}


def accumulator_figure(x, what):
    """Goals, corners or cards as the result's "Accumulator Outcomes" line counts them
    (its cards count red ones too). Without that line, goals are the score's and corners
    the Corners figures'; the line's goals count extra time and the shoot-out, so a match
    that went beyond 90 minutes is only settled when they agree with the score."""
    try:
        figures = text_figures(x, "accumulator outcomes")
    except Unsettled:
        figures = {}
    goals = x.match.h + x.match.a
    if what in figures:
        if what == "goals" and figures[what] != goals:
            raise Unsettled("the accumulator's goals count extra time, which the bands may not")
        return figures[what]
    if what == "goals":
        return goals
    if what == "corners" and "corners" in x.stats:
        return x.stats["corners"].h + x.stats["corners"].a
    raise Unsettled("needs the result's accumulator figures (its cards count red ones too)")


def accumulator_band(code, kind):
    """One band of an accumulator line from its digits: "1012" -> (10, 12) for a range;
    "1000" -> (10,), "10" -> (10,) and "0040" -> (4,) (tenths) for fewer or more than."""
    if kind == "-":
        if len(code) == 4 and 0 < int(code[2:]) and int(code[:2]) <= int(code[2:]):
            return int(code[:2]), int(code[2:])
    elif len(code) <= 2:
        return (int(code),)
    elif len(code) == 4 and code[2:] == "00":
        return (int(code[:2]),)
    elif len(code) == 4 and code[:2] == "00" and int(code[2:]) % 10 == 0:
        return (int(code[2:]) // 10,)
    raise Unsettled(f"can't read the line {code!r}")


def accumulator_market(what, kinds, result=None):
    """Two figures (goals, corners, cards) each fewer than (<), within (-) or more than
    (>) their band, after a 1X2 result if given. A line 250.1012 is under/over 2.5 goals
    and 10-12 corners; 1012.0406 is 10-12 corners and 4-6 cards; 10.004 is 10 corners,
    4 cards."""
    def f(x, p):
        if result is not None and (0 if x.h > x.a else 1 if x.h == x.a else 2) != result:
            return False
        whole, frac = f"{p:.4f}".split(".")
        bands = [(int(whole) / 100,) if what[0] == "goals" else accumulator_band(whole, kinds[0]),
                 accumulator_band(frac, kinds[1])]
        if what[0] == "goals" and bands[0][0] % 1 != 0.5:
            raise Unsettled(f"can't read the goal line {p}")
        held = []
        for name, kind, band in zip(what, kinds, bands):
            n = accumulator_figure(x, name)
            held.append(n < band[0] if kind == "<" else n > band[-1] if kind == ">" else band[0] <= n <= band[1])
        return all(held)
    return f


def accumulator_over3(x, p):
    """More than G goals, C corners and K cards: 25085.035 is 2.5, 8.5 and 3.5."""
    whole, frac = f"{p:.3f}".split(".")
    lines = (int(whole[:-3]) / 10, int(whole[-3:]) / 10, int(frac) / 10)
    if any(v % 1 != 0.5 for v in lines):
        raise Unsettled(f"can't read the lines {p}")
    return all(accumulator_figure(x, k) > v for k, v in zip(("goals", "corners", "cards"), lines))


def performance(key, more=False):
    """The site's performance points (its "Alternative Outcomes" line) in a band: from
    11.02 is 11 to 20 points, 0.05 is 0 to 50; with more, P or more."""
    def f(x, p):
        figures = text_figures(x, "alternative outcomes")
        if key not in figures:
            raise Unsettled(f"the result's performance points have no '{key}'")
        n = figures[key]
        if more:
            return n >= round(p)
        lo, hi = int(p), round((p - int(p)) * 1000)
        if n < 0 and lo == 0:
            raise Unsettled("a negative score below the lowest band: the site's rules decide")
        return lo <= n <= hi
    return f


ORDER_2484 = ["<<", "<>", "--", "><", ">>", "<-", "-<", "->", ">-"]   # T 2903.. after W1, X, W2


def two_way_nth(team):
    """A two-way "next" market on a statistic (yellow cards, offsides): number P is the
    team's; void when there are fewer than P."""
    def f(x, p):
        n = int(p) or 1
        if x.h + x.a < n:
            raise Void(f"no {x.s.label} number {n}")
        return x.s.agree(lambda q: nth_team(q, n) == team)
    return f


def first_of(team):
    """The team has the first of a statistic (shots on target, ...)."""
    def f(x, p):
        if x.h + x.a == 0:
            raise Unsettled(f"no {x.s.label} at all: the site's rules decide")
        return x.s.agree(lambda q: nth_team(q, 1) == team)
    return f


def last_of(team):
    """The team has the last of a statistic (substitution, offside, shot on target)."""
    def f(x, p):
        if x.h + x.a == 0:
            raise Unsettled(f"no {x.s.label} at all: the site's rules decide")
        return x.s.agree(lambda q: q[-1][0] == team)
    return f


def first_or_none(team):
    """The team has the first of a statistic, in a market with its own "none at all" outcome."""
    def f(x, p):
        return x.h + x.a > 0 and first_of(team)(x, p)
    return f


def digit_in(x, d):
    """Digit d shows in the figures h:a. In a figure of 10 or more ("12:3") it isn't known
    whether the site counts the digits inside it; settled only when that doesn't matter."""
    d = int(d)
    plain, literal = d in (x.h, x.a), str(d) in f"{x.h}{x.a}"
    if plain != literal:
        raise Unsettled(f"{x.h}:{x.a}: whether digit {d} inside a figure of 10 or more counts isn't known")
    return plain


def window_each_half(x, lo, hi):
    """A goal in minutes lo..hi of each half (the second half's minutes 45 + lo..45 + hi)."""
    answers = []
    for a, b in ((lo, hi), (45 + lo, 45 + hi)):
        try:
            answers.append(in_window(x, None, a, b))
        except Unsettled:
            answers.append(None)
    if False in answers:
        return False
    if None in answers:
        raise Unsettled(NO_MINUTES)
    return True


NO_HOW = "needs how each goal was scored, which the match events don't give"


def some_goals(x, p, over_side):
    """Goals of one kind (from the six-yard box, ...) over p: known when the match's goals
    are too few to reach the line."""
    if TOTAL(x) < p:
        return not over_side
    raise Unsettled(NO_HOW)


def card_for(why):
    """A yellow card shown for a reason (simulation, ...): no when there was none at all."""
    def f(x, p):
        cards = x.stats.get("yellow cards") if x.s is None or x.s.label != "yellow cards" else x.s
        if cards is None:
            raise Unsettled("the result has no 'Yellow Cards' figures")
        if cards.h + cards.a == 0:
            return False
        raise Unsettled(f"needs {why}, which the results don't give")
    return f


def red_count(x, team):
    """The team's sendings off in regular time, from the match events."""
    ev = x.result.events if x.result else None
    if ev is None or ev.red_cards is None:
        raise Unsettled(NO_EVENTS)
    n = ev.red_cards[team]
    if n and x.result.periods and len(x.result.periods) > 2:
        raise Unsettled("the sending off may have come in extra time")
    return n


def first_to_happen(what):
    """"First to happen: X - Yes": lost when X never happened; else it needs the order of
    the match's first events."""
    def f(x, p):
        figures = x.match if what == "goals" else stat(x, what)
        if figures.h + figures.a == 0:
            return False
        raise Unsettled("needs the order of the match's first events, which the results don't give")
    return f


def win_and_unknown(team):
    """"Team wins and X" where X is a penalty: lost unless the team won."""
    def f(x, p):
        if res(x.h, x.a) != team + 1:
            return False
        raise Unsettled(NO_EVENTS)
    return f


RULES = {
    # ---- result, totals, handicaps
    1: {1: lambda x, p: x.h > x.a, 2: lambda x, p: x.h == x.a, 3: lambda x, p: x.h < x.a},
    8: {4: lambda x, p: x.h >= x.a, 5: lambda x, p: x.h != x.a, 6: lambda x, p: x.h <= x.a},
    17: {9: lambda x, p: line(TOTAL(x), p), 10: lambda x, p: line(-TOTAL(x), -p)},
    99: {3827: lambda x, p: line(TOTAL(x), p), 3828: lambda x, p: line(-TOTAL(x), -p)},
    15: {11: lambda x, p: line(x.h, p), 12: lambda x, p: line(-x.h, -p)},
    62: {13: lambda x, p: line(x.a, p), 14: lambda x, p: line(-x.a, -p)},
    8427: {7778: lambda x, p: line(x.h, p), 7779: lambda x, p: line(-x.h, -p)},
    8429: {7780: lambda x, p: line(x.a, p), 7781: lambda x, p: line(-x.a, -p)},
    2: {7: lambda x, p: line(x.h - x.a, -p), 8: lambda x, p: line(x.a - x.h, -p)},
    2854: {3829: lambda x, p: line(x.h - x.a, -p), 3830: lambda x, p: line(x.a - x.h, -p)},
    27: {424: lambda x, p: x.h + p > x.a, 425: lambda x, p: x.h + p == x.a, 426: lambda x, p: x.h + p < x.a},
    87: {739: lambda x, p: TOTAL(x) > p, 741: lambda x, p: TOTAL(x) == p, 743: lambda x, p: TOTAL(x) < p},
    88: {749: lambda x, p: x.h > p, 751: lambda x, p: x.h == p, 753: lambda x, p: x.h < p},
    89: {763: lambda x, p: x.a > p, 764: lambda x, p: x.a == p, 765: lambda x, p: x.a < p},
    14: {182: lambda x, p: TOTAL(x) % 2 == 0, 183: lambda x, p: TOTAL(x) % 2 == 1},
    91: {755: lambda x, p: x.h % 2 == 0, 757: lambda x, p: x.h % 2 == 1},
    92: {766: lambda x, p: x.a % 2 == 0, 767: lambda x, p: x.a % 2 == 1},
    19: {180: lambda x, p: btts(x), 181: lambda x, p: not btts(x),
         11273: lambda x, p: min(x.h, x.a) >= p, 11274: lambda x, p: min(x.h, x.a) < p},
    136: {731: lambda x, p: (x.h, x.a) == score(p), 3786: lambda x, p: (x.h, x.a) not in x.listed(731)},
    8863: {8617: lambda x, p: (x.h, x.a) == score(p), 8618: lambda x, p: (x.h, x.a) not in x.listed(8617)},
    9939: {4548: lambda x, p: TOTAL(x) == p, 4549: lambda x, p: TOTAL(x) != p,
           4550: lambda x, p: goal_range(p)[0] <= TOTAL(x) <= goal_range(p)[1],
           4551: lambda x, p: not goal_range(p)[0] <= TOTAL(x) <= goal_range(p)[1],
           4546: lambda x, p: TOTAL(x) <= p, 4547: lambda x, p: TOTAL(x) > p,
           4552: lambda x, p: TOTAL(x) >= p, 4553: lambda x, p: TOTAL(x) < p},
    28: {1709: lambda x, p: TOTAL(x) >= p,
         1737: lambda x, p: goal_range(p)[0] <= TOTAL(x) <= goal_range(p)[1]},
    7961: {6947: lambda x, p: goal_range(p)[0] <= TOTAL(x) <= goal_range(p)[1]},
    8801: {8535: lambda x, p: goal_range(p)[0] <= x.h <= goal_range(p)[1]},
    8803: {8536: lambda x, p: goal_range(p)[0] <= x.a <= goal_range(p)[1]},
    3309: {4554: lambda x, p: x.h <= p, 4555: lambda x, p: x.h == p, 4556: lambda x, p: x.h >= p},
    3311: {4563: lambda x, p: x.a == p, 4564: lambda x, p: x.a >= p},
    2876: {1747: lambda x, p: goal_range(p)[0] <= x.h <= goal_range(p)[1],
           1748: lambda x, p: not goal_range(p)[0] <= x.h <= goal_range(p)[1]},
    2878: {1749: lambda x, p: goal_range(p)[0] <= x.a <= goal_range(p)[1],
           1750: lambda x, p: not goal_range(p)[0] <= x.a <= goal_range(p)[1]},
    864: {1828: lambda x, p: x.h - x.a == p, 1829: lambda x, p: x.h - x.a != p,
          1830: lambda x, p: goal_range(p)[0] <= x.h - x.a <= goal_range(p)[1],
          1831: lambda x, p: not goal_range(p)[0] <= x.h - x.a <= goal_range(p)[1],
          1834: lambda x, p: x.a - x.h == p, 1835: lambda x, p: x.a - x.h != p,
          1836: lambda x, p: goal_range(p)[0] <= x.a - x.h <= goal_range(p)[1],
          1837: lambda x, p: not goal_range(p)[0] <= x.a - x.h <= goal_range(p)[1],
          2450: lambda x, p: x.h == x.a, 2832: lambda x, p: x.h - x.a == p,
          2833: lambda x, p: x.a - x.h == p, 2834: lambda x, p: x.h - x.a >= p,
          2835: lambda x, p: x.a - x.h >= p},
    275: {4850: lambda x, p: abs(x.h - x.a) == p, 4851: lambda x, p: abs(x.h - x.a) != p,
          4918: lambda x, p: abs(x.h - x.a) >= p, 4919: lambda x, p: abs(x.h - x.a) < p},
    10039: {500: lambda x, p: x.h - x.a in (0, 1), 501: lambda x, p: x.h - x.a not in (0, 1)},
    10040: {502: lambda x, p: x.a - x.h in (0, 1), 503: lambda x, p: x.a - x.h not in (0, 1)},
    852: {1808: lambda x, p: min(x.h, x.a) == 0 and x.h != x.a,
          1809: lambda x, p: not (min(x.h, x.a) == 0 and x.h != x.a)},
    2418: {2803: lambda x, p: x.a == 0, 2804: lambda x, p: x.h == 0},
    2440: {2828: lambda x, p: x.h > 0 == x.a, 2829: lambda x, p: x.a > 0 == x.h,
           2831: lambda x, p: TOTAL(x) == 0},
    2866: {200: lambda x, p: x.h > x.a == 0, 205: lambda x, p: not x.h > x.a == 0},
    2867: {195: lambda x, p: x.a > x.h == 0, 210: lambda x, p: not x.a > x.h == 0},
    10161: {179: lambda x, p: x.h == x.a > 0, 216: lambda x, p: not x.h == x.a > 0},
    285: {1145: lambda x, p: over(x.h, p) and over(x.a, p), 1146: lambda x, p: not (over(x.h, p) and over(x.a, p)),
          1143: lambda x, p: under(x.h, p) and under(x.a, p), 1144: lambda x, p: not (under(x.h, p) and under(x.a, p))},
    8931: {8788: lambda x, p: over(max(x.h, x.a), p), 8789: lambda x, p: not over(max(x.h, x.a), p)},
    # ---- result & total / both teams to score combinations
    2663: {196: lambda x, p: x.h > x.a and under(TOTAL(x), p), 197: lambda x, p: x.h > x.a and over(TOTAL(x), p),
           198: lambda x, p: x.h >= x.a and under(TOTAL(x), p), 199: lambda x, p: x.h >= x.a and over(TOTAL(x), p)},
    2665: {191: lambda x, p: x.a > x.h and under(TOTAL(x), p), 192: lambda x, p: x.a > x.h and over(TOTAL(x), p),
           193: lambda x, p: x.a >= x.h and under(TOTAL(x), p), 194: lambda x, p: x.a >= x.h and over(TOTAL(x), p)},
    2667: {201: lambda x, p: x.h == x.a and under(TOTAL(x), p), 203: lambda x, p: x.h == x.a and over(TOTAL(x), p)},
    2444: {3523: lambda x, p: btts(x) and over(TOTAL(x), p), 3525: lambda x, p: btts(x) and under(TOTAL(x), p)},
    880: {1855: lambda x, p: x.h > x.a and btts(x), 1856: lambda x, p: x.h < x.a and btts(x),
          1857: lambda x, p: x.h == x.a and btts(x),
          **{t: (lambda ok: lambda x, p: ok(res(x.h, x.a)) and btts(x))(ok)
             for t, ok in {2341: lambda r: r == 1, 2343: lambda r: r == 2, 2345: lambda r: r == 0,
                           2347: lambda r: r != 2, 2349: lambda r: r != 1, 2351: lambda r: r != 0}.items()}},
    # "Draw 0-0": pre-match it is a goalless match. Live at 0:0 it means no further goal, the same thing
    9: {178: lambda x, p: TOTAL(x) == 0, 2185: lambda x, p: x.h == x.a},
    858: {1820: lambda x, p: not btts(x) and under(TOTAL(x), p), 1822: lambda x, p: not btts(x) and over(TOTAL(x), p)},
    854: {1812: lambda x, p: btts(x) and under(TOTAL(x), p), 1814: lambda x, p: btts(x) and over(TOTAL(x), p)},
    2851: {2837: lambda x, p: btts(x) and over(TOTAL(x), p), 2838: lambda x, p: not btts(x) and over(TOTAL(x), p),
           2839: lambda x, p: btts(x) and under(TOTAL(x), p), 2840: lambda x, p: not btts(x) and under(TOTAL(x), p)},
    2668: {1558: lambda x, p: x.h != x.a and under(TOTAL(x), p), 1559: lambda x, p: x.h != x.a and over(TOTAL(x), p)},
    11212: {15770: lambda x, p: x.h > x.a and btts(x), 15771: lambda x, p: x.a > x.h and btts(x),
            15772: lambda x, p: x.h == x.a and btts(x),
            15776: lambda x, p: x.h > x.a and min(x.h, x.a) >= p, 15777: lambda x, p: x.a > x.h and min(x.h, x.a) >= p,
            15778: lambda x, p: x.h == x.a and min(x.h, x.a) >= p},
    11412: {16258: lambda x, p: x.h != x.a and btts(x), 16259: lambda x, p: x.h >= x.a and btts(x),
            16260: lambda x, p: x.a >= x.h and btts(x),
            16264: lambda x, p: x.h != x.a and min(x.h, x.a) >= p, 16265: lambda x, p: x.h >= x.a and min(x.h, x.a) >= p,
            16266: lambda x, p: x.a >= x.h and min(x.h, x.a) >= p},
    9322: {9954: lambda x, p: not btts(x) and x.h >= x.a, 9956: lambda x, p: not btts(x) and x.a >= x.h},
    2987: {3973: lambda x, p: x.h > x.a and over(x.h, p), 10334: lambda x, p: x.h > x.a and under(x.h, p)},
    2989: {3975: lambda x, p: x.a > x.h and over(x.a, p), 10336: lambda x, p: x.a > x.h and under(x.a, p)},
    10106: {10338: lambda x, p: x.h >= x.a and over(x.h, p), 10340: lambda x, p: x.h >= x.a and under(x.h, p)},
    # 9429: the site names 10344 "over" too, but its odds are X2 & away under (see the docs)
    9429: {10342: lambda x, p: x.a >= x.h and over(x.a, p), 10344: lambda x, p: x.a >= x.h and under(x.a, p),
           10370: lambda x, p: x.h >= x.a and over(x.a, p), 10386: lambda x, p: x.h != x.a and over(x.a, p)},
    9430: {10346: lambda x, p: x.h == x.a and over(x.h, p)},
    9431: {10350: lambda x, p: x.h == x.a and over(x.a, p)},
    9432: {10358: lambda x, p: x.h > x.a and over(x.a, p)},
    9433: {10362: lambda x, p: x.a > x.h and over(x.h, p)},
    10107: {10366: lambda x, p: x.a >= x.h and over(x.h, p)},
    10108: {10382: lambda x, p: x.h != x.a and over(x.h, p)},
    3005: {3984: lambda x, p: x.h > x.a and goal_range(p)[0] <= TOTAL(x) <= goal_range(p)[1],
           3988: lambda x, p: x.a > x.h and goal_range(p)[0] <= TOTAL(x) <= goal_range(p)[1]},
    9898: {12033: lambda x, p: x.h > x.a or (x.h, x.a) == score(p), 12035: lambda x, p: x.a > x.h or (x.h, x.a) == score(p),
           12037: lambda x, p: x.h > x.a or (x.h, x.a) in two_scores(p),
           12039: lambda x, p: x.a > x.h or (x.h, x.a) in two_scores(p)},
    3265: {7197: lambda x, p: (x.h, x.a) in three_scores(p)},
    9913: {12068: lambda x, p: x.h > x.a or over(TOTAL(x), p), 12069: lambda x, p: x.h > x.a or under(TOTAL(x), p),
           12070: lambda x, p: x.a > x.h or over(TOTAL(x), p), 12071: lambda x, p: x.a > x.h or under(TOTAL(x), p)},
    9914: {12074: lambda x, p: x.h > x.a or btts(x), 12075: lambda x, p: x.h > x.a or not btts(x),
           12076: lambda x, p: x.a > x.h or btts(x), 12077: lambda x, p: x.a > x.h or not btts(x),
           12078: lambda x, p: x.h == x.a or btts(x), 12079: lambda x, p: x.h == x.a or not btts(x)},
    7733: {6644: lambda x, p: over(x.h + hcap_total(p)[0], x.a) and over(TOTAL(x), hcap_total(p)[1]),
           6645: lambda x, p: over(x.h + hcap_total(p)[0], x.a) and under(TOTAL(x), hcap_total(p)[1])},
    7735: {6646: lambda x, p: over(x.a + hcap_total(p)[0], x.h) and over(TOTAL(x), hcap_total(p)[1]),
           6647: lambda x, p: over(x.a + hcap_total(p)[0], x.h) and under(TOTAL(x), hcap_total(p)[1])},
    # ---- halves
    11: {**{15 + i: (lambda ht, ft: lambda x, p: (half_results(x)[0], res(x.h, x.a)) == (ht, ft))(ht, ft)
            for i, (ht, ft) in enumerate(itertools.product((1, 0, 2), repeat=2))},
         # "HT-FT W1/W2 X" is a half-time home win, then a draw or away win at full time
         # (2858 and 3527 Yes), "W1/W1 X" a half-time home win, then a home win or draw
         **{t: (lambda ht, ft: lambda x, p: half_results(x)[0] == ht and res(x.h, x.a) in ft)(ht, ft)
            for t, (ht, ft) in {2858: (1, (0, 2)), 3527: (1, (0, 2)), 2859: (2, (0, 1)), 3529: (2, (0, 1)),
                                4864: (1, (1, 0)), 4866: (2, (2, 0))}.items()}},
    8099: {7173: lambda x, p: (lambda h, a: h - a == int(p))(*first_half(x))},
    8101: {7175: lambda x, p: (lambda h, a: a - h == int(p))(*first_half(x))},
    71: {t: (lambda r1, r2: lambda x, p: half_results(x) == [r1, r2])(r1, r2)
         for t, (r1, r2) in {669: (1, 1), 668: (1, 0), 667: (1, 2), 666: (0, 1), 665: (0, 0), 673: (0, 2),
                             671: (2, 1), 672: (2, 0), 670: (2, 2)}.items()},
    18: {188: lambda x, p: halves_of(x)[0] > halves_of(x)[1], 189: lambda x, p: halves_of(x)[0] == halves_of(x)[1],
         190: lambda x, p: halves_of(x)[0] < halves_of(x)[1]},
    2422: {2808: lambda x, p: halves_of(x, 0)[0] > halves_of(x, 0)[1],
           2809: lambda x, p: halves_of(x, 0)[0] == halves_of(x, 0)[1],
           2810: lambda x, p: halves_of(x, 0)[0] < halves_of(x, 0)[1]},
    2424: {2811: lambda x, p: halves_of(x, 1)[0] > halves_of(x, 1)[1],
           2812: lambda x, p: halves_of(x, 1)[0] == halves_of(x, 1)[1],
           2813: lambda x, p: halves_of(x, 1)[0] < halves_of(x, 1)[1]},
    32: {478: lambda x, p: min(halves_of(x)) > 0},
    43: {504: lambda x, p: 1 in half_results(x)},
    44: {506: lambda x, p: 2 in half_results(x)},
    49: {516: lambda x, p: 0 in half_results(x)},
    3007: {3990: lambda x, p: half_results(x)[0] == 1 or x.h > x.a, 3992: lambda x, p: half_results(x)[0] == 0 or x.h == x.a,
           3994: lambda x, p: half_results(x)[0] == 2 or x.a > x.h},
    3009: {3996: lambda x, p: x.h > x.a and over(halves_of(x)[0], p), 4000: lambda x, p: x.a > x.h and over(halves_of(x)[0], p)},
    3011: {4002: lambda x, p: over(halves_of(x)[0], two_lines(p)[0]) and over(halves_of(x)[1], two_lines(p)[1])},
    3239: {4466: lambda x, p: sorted(half_results(x)) == [1, 2]},
    10046: {508: lambda x, p: half_results(x) == [1, 1]},
    10047: {510: lambda x, p: half_results(x) == [2, 2]},
    10048: {2353: lambda x, p: half_results(x) == [0, 0]},
    860: {1824: lambda x, p: all(h and a for h, a in x.s.need_halves())},
    9897: {12031: lambda x, p: any(h and a for h, a in x.s.need_halves())},
    9404: {10209: lambda x, p: min(halves_of(x, 0)) > 0 and min(halves_of(x, 1)) == 0,
           10211: lambda x, p: min(halves_of(x, 1)) > 0 and min(halves_of(x, 0)) == 0,
           10213: lambda x, p: (min(halves_of(x, 0)) > 0) != (min(halves_of(x, 1)) > 0)},
    10096: {10215: lambda x, p: min(halves_of(x, 0)) == 0 and min(halves_of(x, 1)) == 0},
    367: over_under(1323, 1324, lambda x: max(h + a for h, a in matches_of(x))),
    369: over_under(1325, 1326, lambda x: max(max(h, a) for h, a in matches_of(x))),
    2724: over_under(3533, 3534, lambda x: max(h for h, a in matches_of(x))),
    2726: over_under(3535, 3536, lambda x: max(a for h, a in matches_of(x))),
    1091: {2200: lambda x, p: line(*matches_past(x, p, True)),
           2201: lambda x, p: line(*(-n for n in matches_past(x, p, True))),
           2202: lambda x, p: line(*matches_past(x, p, False)),
           2203: lambda x, p: line(*(-n for n in matches_past(x, p, False)))},
    9240: {9724: lambda x, p: line(*teams_on(x, p)), 9725: lambda x, p: line(*(-n for n in teams_on(x, p)))},
    8227: {7446: lambda x, p: line(*matches_with_scores(x, p)),
           7447: lambda x, p: line(*(-n for n in matches_with_scores(x, p)))},
    3081: {**over_under(4187, 4188, lambda x: count_of(x, lambda h, a: h == a)),
           **over_under(4189, 4190, lambda x: count_of(x, lambda h, a: h == a == 0)),
           **over_under(4294, 4295, lambda x: count_of(x, lambda h, a: h == a == 1)),
           **over_under(4296, 4297, lambda x: count_of(x, lambda h, a: h == a == 2)),
           **over_under(4298, 4299, lambda x: count_of(x, lambda h, a: h == a == 3)),
           **over_under(4300, 4301, lambda x: count_of(x, lambda h, a: abs(h - a) >= 3)),
           **over_under(4191, 4192, lambda x: with_overtime(x, False)),
           **over_under(4193, 4194, lambda x: with_overtime(x, True))},
    361: {**over_under(1317, 1318, lambda x: count_of(x, lambda h, a: h > a)),
          **over_under(1319, 1320, lambda x: count_of(x, lambda h, a: h == a)),
          **over_under(1321, 1322, lambda x: count_of(x, lambda h, a: h < a)),
          **over_under(2008, 2009, lambda x: count_of(x, lambda h, a: h != a))},
    377: over_under(1333, 1334, lambda x: count_of(x, lambda h, a: h > 0 and a > 0)),
    349: {1303: lambda x, p: all_matches(x, lambda h, a: h >= a)},
    353: {1307: lambda x, p: all_matches(x, lambda h, a: h > 0 and a > 0)},
    355: {1309: lambda x, p: all_matches(x, lambda h, a: h > 0)},
    8753: {8466: lambda x, p: all_matches(x, lambda h, a: a > 0)},
    359: {1315: lambda x, p: all_matches(x, lambda h, a: h == 0 or a == 0)},
    357: {1311: lambda x, p: each_total(x, p, True), 1313: lambda x, p: each_total(x, p, False)},
    9929: {12143: lambda x, p: one_end(x, 0)}, 9930: {12145: lambda x, p: one_end(x, 1)},
    9972: {12580: lambda x, p: one_end(x)},
    6681: {5194: lambda x, p: min(halves_of(x, 0)) > 0, 5195: lambda x, p: min(halves_of(x, 1)) > 0},
    10037: {486: lambda x, p: min(halves_of(x, 0)) > 0},
    10038: {488: lambda x, p: min(halves_of(x, 1)) > 0},
    901: {512: lambda x, p: all(over(n, p) for n in halves_of(x)), 514: lambda x, p: all(under(n, p) for n in halves_of(x))},
    829: {1652: lambda x, p: half_results(x)[0] == 1 and x.h > x.a and over(TOTAL(x), p),
          1668: lambda x, p: half_results(x)[0] == 2 and x.a > x.h and over(TOTAL(x), p)},
    10091: {10274: lambda x, p: half_results(x)[0] == 1 and not x.h > x.a},
    10092: {10282: lambda x, p: half_results(x)[0] == 2 and not x.a > x.h},
    75: {651: lambda x, p: half_of_goal(x, 1) == 0, 652: lambda x, p: half_of_goal(x, 1) == 1,
         653: lambda x, p: TOTAL(x) == 0},
    2452: {2850: lambda x, p: half_of_goal(x, 1, 0) == int(p) - 1, 2851: lambda x, p: x.h == 0},
    2454: {2852: lambda x, p: half_of_goal(x, 1, 1) == int(p) - 1, 2853: lambda x, p: x.a == 0},
    11396: {1147: lambda x, p: half_of_goal(x, 1, 0) == int(p) - 1},
    11397: {1149: lambda x, p: half_of_goal(x, 1, 1) == int(p) - 1},
    2888: {4406: lambda x, p: half_of_goal(x, score(p)[0], 0) == score(p)[1] - 1, 4408: lambda x, p: x.h < int(p)},
    2890: {4407: lambda x, p: half_of_goal(x, score(p)[0], 1) == score(p)[1] - 1, 4409: lambda x, p: x.a < int(p)},
    100: {794: lambda x, p: x.qualifier() == 0, 795: lambda x, p: x.qualifier() == 1},
    # ---- goal order (settled when every order inside the halves agrees)
    20: {388: lambda x, p: scores_goal(x, 0, p), 389: lambda x, p: scores_goal(x, 1, p), 390: lambda x, p: TOTAL(x) < p},
    154: {475: lambda x, p: TOTAL(x) > 0 and x.s.agree(lambda q: q[-1][0] == 0), 476: lambda x, p: TOTAL(x) == 0,
          477: lambda x, p: TOTAL(x) > 0 and x.s.agree(lambda q: q[-1][0] == 1)},
    60: {578: lambda x, p: race(x.s, p) == 0, 579: lambda x, p: race(x.s, p) == 1, 580: lambda x, p: max(x.h, x.a) < p,
         2172: lambda x, p: race(x.s, p) == 0, 2173: lambda x, p: race(x.s, p) == 1, 2174: lambda x, p: max(x.h, x.a) < p},
    2880: {1125: lambda x, p: x.h >= p and x.s.agree(lambda q: max_run(q, 0) >= p)},
    2882: {1127: lambda x, p: x.a >= p and x.s.agree(lambda q: max_run(q, 1) >= p)},
    3493: {4852: lambda x, p: max(x.h, x.a) >= p and x.s.agree(lambda q: max(max_run(q, 0), max_run(q, 1)) >= p)},
    10032: {496: lambda x, p: x.h > x.a and trailed_by(x, 0)},
    10033: {498: lambda x, p: x.a > x.h and trailed_by(x, 1)},
    10034: {1810: lambda x, p: (x.h > x.a and trailed_by(x, 0)) or (x.a > x.h and trailed_by(x, 1))},
    2474: {5209: lambda x, p: x.h >= x.a and trailed_by(x, 0), 5211: lambda x, p: x.a >= x.h and trailed_by(x, 1)},
    10060: {4854: lambda x, p: x.h >= x.a and led_by(x, 0)},
    10061: {4856: lambda x, p: x.a >= x.h and led_by(x, 1)},
    10577: {14173: lambda x, p: (x.h >= x.a and trailed_by(x, 0)) or (x.a >= x.h and trailed_by(x, 1))},
    11619: {16797: lambda x, p: x.h > 0 and x.a > 0 and led_by(x, 0) and led_by(x, 1)},
    10085: {10268: lambda x, p: x.h >= x.a and x.a >= p and trailed_by(x, 0, p)},
    10086: {10276: lambda x, p: x.a >= x.h and x.h >= p and trailed_by(x, 1, p)},
    9555: {10320: lambda x, p: x.h > x.a and x.a >= p and trailed_by(x, 0, p)},
    10094: {12584: lambda x, p: (x.h > x.a and x.a >= p and trailed_by(x, 0, p))
            or (x.a > x.h and x.h >= p and trailed_by(x, 1, p))},
    10095: {12586: lambda x, p: (x.h >= x.a and x.a >= p and trailed_by(x, 0, p))
            or (x.a >= x.h and x.h >= p and trailed_by(x, 1, p))},
    11581: {16684: lambda x, p: x.h > x.a or (x.h >= 2 and led_by(x, 0, 2)), 16685: lambda x, p: x.h == x.a,
            16686: lambda x, p: x.a > x.h or (x.a >= 2 and led_by(x, 1, 2))},
    7875: {6844: lambda x, p: x.h > x.a and first_team(x) == 0, 6846: lambda x, p: x.a > x.h and first_team(x) == 1},
    7877: {6848: lambda x, p: x.h > 0 and x.h <= x.a and first_team(x) == 0,
           6850: lambda x, p: x.a > 0 and x.a <= x.h and first_team(x) == 1},
    7879: {6852: lambda x, p: x.h == x.a > 0 and first_team(x) == 0, 6854: lambda x, p: x.h == x.a > 0 and first_team(x) == 1},
    7881: {6856: lambda x, p: 0 < x.h < x.a and first_team(x) == 0, 6858: lambda x, p: 0 < x.a < x.h and first_team(x) == 1},
    9406: {**{t: (lambda sc: lambda x, p: TOTAL(x) >= 2 and x.s.agree(lambda q: after(q, 2) == sc))(sc)
              for t, sc in {10217: (2, 0), 10218: (1, 1), 10219: (0, 2)}.items()},
           10220: lambda x, p: TOTAL(x) < 2},
    9407: {**{t: (lambda sc: lambda x, p: TOTAL(x) >= 3 and x.s.agree(lambda q: after(q, 3) == sc))(sc)
              for t, sc in {10221: (3, 0), 10222: (2, 1), 10223: (1, 2), 10224: (0, 3)}.items()},
           10225: lambda x, p: TOTAL(x) < 3},
    9408: {**{t: (lambda sc: lambda x, p: TOTAL(x) >= 4 and x.s.agree(lambda q: after(q, 4) == sc))(sc)
              for t, sc in {10226: (4, 0), 10227: (3, 1), 10228: (2, 2), 10229: (1, 3), 10230: (0, 4)}.items()},
           10231: lambda x, p: TOTAL(x) < 4},
    10190: {t: (lambda code: lambda x, p: x.after_goals(int(p), lambda h, a: res(h, a) == code))(code)
            for t, code in {13061: 1, 13062: 0, 13063: 2}.items()},
    9313: {t: (lambda ok: lambda x, p: ok(x.h, x.a) and scores_goal(x, 0, p))(ok)
           for t, ok in {9918: lambda h, a: h > a, 9920: lambda h, a: h == a, 9922: lambda h, a: h < a}.items()},
    9314: {t: (lambda ok: lambda x, p: ok(x.h, x.a) and scores_goal(x, 1, p))(ok)
           for t, ok in {9924: lambda h, a: h > a, 9926: lambda h, a: h == a, 9928: lambda h, a: h < a}.items()},
    9315: {t: (lambda ok: lambda x, p: ok(x.h, x.a) and scores_goal(x, 0, p))(ok)
           for t, ok in {9930: lambda h, a: h >= a, 9932: lambda h, a: h != a, 9934: lambda h, a: h <= a}.items()},
    9316: {t: (lambda ok: lambda x, p: ok(x.h, x.a) and scores_goal(x, 1, p))(ok)
           for t, ok in {9936: lambda h, a: h >= a, 9938: lambda h, a: h != a, 9940: lambda h, a: h <= a}.items()},
    9107: {9250: lambda x, p: x.s.agree(lambda q: passes(q, score(p)))},
    8097: {7171: lambda x, p: x.s.agree(lambda q: any(passes(q, sc) for sc in two_scores(p)))},
    # ---- goal minutes (settled when the halves decide it)
    887: {2949: lambda x, p: in_window(x, None, *span(p))},
    12: {2951: lambda x, p: in_window(x, 0, *span(p)), 2952: lambda x, p: in_window(x, 1, *span(p))},
    13: {2953: lambda x, p: not in_window(x, 0, *span(p)), 2954: lambda x, p: not in_window(x, 1, *span(p))},
    130: {1781: lambda x, p: first_in(x, None, *span(p)), 1720: lambda x, p: first_in(x, None, int(p), 90),
          2948: lambda x, p: TOTAL(x) == 0},
    8015: {480: lambda x, p: first_in(x, None, *span(p)), 481: lambda x, p: first_in(x, None, *span(p)),
           482: lambda x, p: TOTAL(x) == 0},
    73: {**{t: (lambda m: lambda x, p: first_in(x, None, 1, m))(m)
            for t, m in {654: 15, 656: 30, 658: 45, 660: 60, 662: 75}.items()},
         **{t: (lambda m: lambda x, p: first_in(x, None, m, 90))(m)
            for t, m in {655: 16, 657: 31, 659: 46, 661: 61, 663: 76}.items()},
         664: lambda x, p: TOTAL(x) == 0},
    34: {483: lambda x, p: known(inside(x.s.kth_range(2), *span(p))),
         484: lambda x, p: known(inside(x.s.kth_range(2), *span(p))), 485: lambda x, p: TOTAL(x) < 2},
    10035: {837: lambda x, p: last_in(x, None, *span(p)), 962: lambda x, p: TOTAL(x) == 0},
    2412: {2791: lambda x, p: first_in(x, 0, 1, int(p)), 2792: lambda x, p: first_in(x, 0, int(p), 90)},
    2414: {2793: lambda x, p: first_in(x, 1, 1, int(p)), 2794: lambda x, p: first_in(x, 1, int(p), 90)},
    2416: {2795: lambda x, p: first_in(x, None, 1, int(p)) and first_team(x) == 0,
           2796: lambda x, p: first_in(x, None, int(p), 90) and first_team(x) == 0,
           2797: lambda x, p: first_in(x, None, 1, int(p)) and first_team(x) == 1,
           2798: lambda x, p: first_in(x, None, int(p), 90) and first_team(x) == 1,
           2799: lambda x, p: TOTAL(x) == 0},
    2456: {2854: lambda x, p: first_in(x, 0, *span(p)), 2855: lambda x, p: x.h == 0},
    2458: {2856: lambda x, p: first_in(x, 1, *span(p)), 2857: lambda x, p: x.a == 0},
    10049: {2557: lambda x, p: first_in(x, 0, *span(p))},
    10050: {2559: lambda x, p: first_in(x, 1, *span(p))},
    10051: {2561: lambda x, p: last_in(x, 0, *span(p))},
    10052: {2563: lambda x, p: last_in(x, 1, *span(p))},
    2884: {814: lambda x, p: known(inside(x.s.kth_range(score(p)[1] or 1, 0), 1, score(p)[0]))},
    2886: {816: lambda x, p: known(inside(x.s.kth_range(score(p)[1] or 1, 1), 1, score(p)[0]))},
    96: {812: lambda x, p: known(inside(x.s.kth_range(score(p)[1] or 1), 1, score(p)[0]))},
    763: {1503: lambda x, p: by_states(x.s, int(p), lambda h, a: h > 0 and a > 0)},
    303: {1189: lambda x, p: by_states(x.s, int(p), lambda h, a: h > a),
          1190: lambda x, p: by_states(x.s, int(p), lambda h, a: h == a),
          1191: lambda x, p: by_states(x.s, int(p), lambda h, a: h < a)},
    305: {1192: lambda x, p: by_states(x.s, int(p), lambda h, a: h >= a),
          1193: lambda x, p: by_states(x.s, int(p), lambda h, a: h != a),
          1194: lambda x, p: by_states(x.s, int(p), lambda h, a: h <= a)},
    307: {1195: lambda x, p: by_states(x.s, line_by_minute(p)[1], lambda h, a: line(h - a, -line_by_minute(p)[0])),
          1196: lambda x, p: by_states(x.s, line_by_minute(p)[1], lambda h, a: line(a - h, -line_by_minute(p)[0]))},
    309: {1197: lambda x, p: by_states(x.s, line_by_minute(p)[1], lambda h, a: line(h + a, line_by_minute(p)[0])),
          1198: lambda x, p: by_states(x.s, line_by_minute(p)[1], lambda h, a: line(-h - a, -line_by_minute(p)[0]))},
    9151: {9436: lambda x, p: by_states(x.s, line_by_minute(p)[1], lambda h, a: line(h, line_by_minute(p)[0])),
           9437: lambda x, p: by_states(x.s, line_by_minute(p)[1], lambda h, a: line(-h, -line_by_minute(p)[0]))},
    9152: {9438: lambda x, p: by_states(x.s, line_by_minute(p)[1], lambda h, a: line(a, line_by_minute(p)[0])),
           9439: lambda x, p: by_states(x.s, line_by_minute(p)[1], lambda h, a: line(-a, -line_by_minute(p)[0]))},
    9380: {13538: lambda x, p: x.clock(0, p, over=True), 13539: lambda x, p: x.clock(0, p, over=False)},
    9381: {13542: lambda x, p: x.clock(1, p, over=True), 13543: lambda x, p: x.clock(1, p, over=False)},
    2839: {3808: lambda x, p: x.clock(None, p, over=True), 3809: lambda x, p: x.clock(None, p, over=False)},
    9346: {13546: lambda x, p: x.each_clock(p)},
    9348: {10010: lambda x, p: x.minute_line(None, p), 10011: lambda x, p: x.minute_line(None, p, flip=True)},
    9934: {12158: lambda x, p: x.minute_line(0, p), 12159: lambda x, p: x.minute_line(0, p, flip=True)},
    9935: {12160: lambda x, p: x.minute_line(1, p), 12161: lambda x, p: x.minute_line(1, p, flip=True)},
    108: {1802: lambda x, p: x.minute_band(0, p), 827: lambda x, p: x.minute_band(*span(p)),
          1803: lambda x, p: x.minute_band(p, 10 ** 6)},
    10041: {1029: lambda x, p: not x.never_leads(0, p), 1030: lambda x, p: x.never_leads(0, p)},
    10042: {1031: lambda x, p: not x.never_leads(1, p), 1032: lambda x, p: x.never_leads(1, p)},
    10043: {1033: lambda x, p: x.level_long(p), 1034: lambda x, p: not x.level_long(p)},
    10204: {13109: lambda x, p: x.spell_under(0, p), 13113: lambda x, p: x.spell_under(1, p),
            13111: lambda x, p: x.spell_under(0, p, longest=False),
            13115: lambda x, p: x.spell_under(1, p, longest=False)},
    # ---- statistics from the result (corners, yellow cards) inside goal markets
    281: {1133: lambda x, p: x.h == x.a and over(stat(x, "corners").count(None), p),
          1131: lambda x, p: x.h == x.a and under(stat(x, "corners").count(None), p)},
    283: {1137: lambda x, p: x.h > x.a and over(stat(x, "corners").count(None), p),
          1135: lambda x, p: x.h > x.a and under(stat(x, "corners").count(None), p),
          1141: lambda x, p: x.a > x.h and over(stat(x, "corners").count(None), p),
          1139: lambda x, p: x.a > x.h and under(stat(x, "corners").count(None), p)},
    9418: {10284: lambda x, p: x.h > x.a and over(stat(x, "corners").h, p),
           10286: lambda x, p: x.h > x.a and under(stat(x, "corners").h, p),
           10288: lambda x, p: x.h > x.a and over(stat(x, "yellow cards").count(None), p),
           10290: lambda x, p: x.h > x.a and under(stat(x, "yellow cards").count(None), p),
           10292: lambda x, p: x.h > x.a and over(stat(x, "yellow cards").a, p),
           10294: lambda x, p: x.h > x.a and under(stat(x, "yellow cards").a, p),
           10296: lambda x, p: x.a > x.h and over(stat(x, "corners").a, p),
           10298: lambda x, p: x.a > x.h and under(stat(x, "corners").a, p),
           10300: lambda x, p: x.a > x.h and over(stat(x, "yellow cards").count(None), p),
           10302: lambda x, p: x.a > x.h and under(stat(x, "yellow cards").count(None), p),
           10304: lambda x, p: x.a > x.h and over(stat(x, "yellow cards").h, p),
           10306: lambda x, p: x.a > x.h and under(stat(x, "yellow cards").h, p)},
    9427: {10354: lambda x, p: x.h == x.a and over(stat(x, "yellow cards").count(None), p),
           10356: lambda x, p: x.h == x.a and under(stat(x, "yellow cards").count(None), p)},
    # ---- corners sub-games: their own figures, in the same shapes
    132: {850: lambda x, p: line(x.product(None), p), 851: lambda x, p: line(-x.product(None), -p)},
    7225: {5974: lambda x, p: line(x.product(0), p), 5975: lambda x, p: line(-x.product(0), -p)},
    7227: {5976: lambda x, p: line(x.product(1), p), 5977: lambda x, p: line(-x.product(1), -p)},
    279: {1129: lambda x, p: first_in(x, None, *span(p))},
    914: {1889: lambda x, p: last_in(x, None, *span(p))},
    2460: {2860: lambda x, p: in_window(x, None, *span(p))},
    2428: {2815: lambda x, p: in_window(x, 0, *span(p))},
    2430: {2817: lambda x, p: in_window(x, 1, *span(p))},
    9886: {11990: lambda x, p: btts(x), 12006: lambda x, p: min(x.h, x.a) >= p},
    2382: {2741: lambda x, p: x.first5(x.match), 2743: lambda x, p: x.first5(stat(x, "corners")),
           2745: lambda x, p: card_in_first5(x),
           **dict.fromkeys((2747, 2748), lambda x, p: known(None, NO_EVENTS)),
           3601: lambda x, p: x.none_in_first5()},
    # ---- goal kinds and players: decided only when nobody (or too few) scored
    61: {576: or_events(lambda x, p, ev: any(g["own"] for g in ev.goals), zero_goals(TOTAL, True))},
    8201: {3560: zero_goals(TOTAL, True), 3561: zero_goals(TOTAL, False)},
    8213: {7428: zero_goals(TOTAL, True), 7429: zero_goals(TOTAL, False)},
    10082: {3558: zero_goals(TOTAL, True), 3559: zero_goals(TOTAL, False)},
    10083: {3562: zero_goals(TOTAL, True), 3563: zero_goals(TOTAL, False)},
    9440: {10404: zero_goals(TOTAL, True), 10405: zero_goals(TOTAL, False)},
    2740: {3572: zero_goals(TOTAL, True), 3573: zero_goals(TOTAL, False)},
    158: {965: or_events(substitute_scored, zero_goals(TOTAL, True))},
    119: {832: lambda x, p: player_scores(x), 5869: lambda x, p: player_scores(x)},
    220: {1041: zero_goals(TOTAL, True)},
    2659: {4464: zero_goals(TOTAL, True)},
    11142: {15619: chain_any(lambda rec: rec[0])},
    11566: {16646: lambda x, p: chain_goal(x)},
    11567: {16648: lambda x, p: chain_goal(x, last=True)},
    11570: {16656: chain_goal_kind},
    11571: {16658: chain_goal_kind},
    # ---- cups: "to qualify and ..." (qualifier(): known when extra time decided it)
    10535: {14035: through(0, lambda x, p: over(min(x.h, x.a), p)),
            14037: through(1, lambda x, p: over(min(x.h, x.a), p))},
    10536: {14039: through(0, lambda x, p: over(x.h, p)), 14041: through(0, lambda x, p: under(x.h, p)),
            14043: through(1, lambda x, p: over(x.a, p)), 14045: through(1, lambda x, p: under(x.a, p))},
    10537: {14047: through(0, lambda x, p: x.h == x.a), 14049: through(1, lambda x, p: x.h == x.a)},
    10538: {14051: through(0, won_half(0)), 14053: through(1, won_half(1)),
            14055: through(0, won_half(0), qualify=False), 14057: through(1, won_half(1), qualify=False)},
    10539: {14059: through(0, lambda x, p: trailed_by(x, 0)), 14061: through(1, lambda x, p: trailed_by(x, 1))},
    10540: {14063: through(0, lambda x, p: scores_goal(x, 0, 1)), 14065: through(1, lambda x, p: scores_goal(x, 1, 1)),
            14067: through(0, lambda x, p: scores_goal(x, 0, 1), qualify=False),
            14069: through(1, lambda x, p: scores_goal(x, 1, 1), qualify=False)},
    8587: {4722: lambda x, p: known(None if not x.result.periods else x.result.extra_time_played(),
                                    "needs the score of each half")},
    # "Team Wins" (single-match cups): its odds are the regular-time win plus a share of
    # the draw, so it counts extra time and penalties
    101: {401: lambda x, p: x.match_winner() == 0, 402: lambda x, p: x.match_winner() == 1},
    # ---- more result and goal markets
    # ---- accumulators on the result's own goals, corners and cards
    2478: {t: accumulator_market(("goals", "corners"), k) for t, k in
           zip(range(2888, 2894), ("<<", "<-", "<>", "><", ">-", ">>"))},
    2476: {t: accumulator_market(("goals", "cards"), k) for t, k in
           zip(range(2879, 2885), ("<<", "<-", "<>", "><", ">-", ">>"))},
    2410: {t: accumulator_market(("corners", "cards"), k) for t, k in
           zip((2783, 2784, 2785, 2786, 2787, 2788, 2800, 2801, 2802),
               ("<<", "<-", "<>", "><", ">-", ">>", "-<", "--", "->"))},
    2484: {2903 + 9 * r + i: accumulator_market(("corners", "cards"), k, r)
           for r in range(3) for i, k in enumerate(ORDER_2484)},
    2486: {6140: accumulator_over3},
    # ---- the site's performance points
    2390: {2759: performance("performance team 1"), 2760: performance("performance team 1", True)},
    2392: {2762: performance("performance team 2"), 2763: performance("performance team 2", True)},
    2480: {2898: performance("match total"), 2899: performance("match total", True)},
    2280: {2537: lambda x, p: x.h > x.a and x.a == 0, 2538: lambda x, p: x.h > x.a and x.a > 0,
           2539: lambda x, p: x.a > x.h and x.h == 0, 2540: lambda x, p: x.a > x.h and x.h > 0,
           2541: lambda x, p: TOTAL(x) == 0, 2542: lambda x, p: x.h == x.a and btts(x)},
    681: {1376: lambda x, p: (half_results(x)[0], res(x.h, x.a)) in ((2, 1), (1, 2))},
    371: {1327: lambda x, p: line(max(halves_of(x)), p), 1328: lambda x, p: line(-max(halves_of(x)), -p)},
    176: {989: lambda x, p: (lambda a, b: a > b if int(p) == 1 else b > a)(*halves_of(x)),
          12131: lambda x, p: (lambda a, b: a > b if int(p) == 1 else b > a)(*halves_of(x)),
          990: lambda x, p: halves_of(x)[0] == halves_of(x)[1], 12133: lambda x, p: halves_of(x)[0] == halves_of(x)[1]},
    33: {979: lambda x, p: first_in(x, None, *span(p)), 1882: lambda x, p: first_in(x, None, *span(p)),
         1884: lambda x, p: first_in(x, None, int(p), 90),
         1858: lambda x, p: first_team(x) == 0, 1859: lambda x, p: first_team(x) == 1, 4415: lambda x, p: TOTAL(x) == 0},
    10036: {2533: lambda x, p: in_window(x, 0, *clock_window(p), clock=True),
            2535: lambda x, p: in_window(x, 1, *clock_window(p), clock=True)},
    # "Win In Interval": who scores more of goals a..b (P = a + b/1000); the odds of
    # "Neither" and "not completed" match the under 2.5 / 3.5 goals of the same match
    9936: {12162: lambda x, p: interval_winner(x, p) == 0, 12163: lambda x, p: interval_winner(x, p) == 1,
           12164: lambda x, p: interval_winner(x, p) not in (0, 1)},
    9126: {9303: lambda x, p: interval_winner(x, p) == 0, 9304: lambda x, p: interval_winner(x, p) is None,
           9305: lambda x, p: interval_winner(x, p) == 1, 9306: lambda x, p: interval_winner(x, p) == "incomplete"},
    # ---- the Yellow Cards sub-game: the same as goal markets, on the cards
    832: {1693: lambda x, p: scores_goal(x, 0, p), 1694: lambda x, p: scores_goal(x, 1, p),
          1695: lambda x, p: TOTAL(x) < p, 6001: lambda x, p: TOTAL(x) == 0,
          1696: lambda x, p: TOTAL(x) > 0 and x.s.agree(lambda q: q[-1][0] == 0),
          1697: lambda x, p: TOTAL(x) > 0 and x.s.agree(lambda q: q[-1][0] == 1)},
    9400: {10177: lambda x, p: known(inside(x.s.kth_range(score(p)[0]), 1, score(p)[1]))},
    # ---- players (PL.T is the player's team)
    117: {833: lambda x, p: player_goal(x), 4874: lambda x, p: player_goal(x), 2960: lambda x, p: TOTAL(x) == 0,
          5447: lambda x, p: known(None, NO_PLAYERS)},
    118: {834: lambda x, p: player_goal(x, first=False, last=True), 2961: lambda x, p: TOTAL(x) == 0},
    2464: {2865: lambda x, p: player_goal(x, last=True), 8776: lambda x, p: player_goal(x, last=True),
           2963: lambda x, p: TOTAL(x) == 0},
    2462: {2864: lambda x, p: player_goal(x, last=True, both=True), 8774: lambda x, p: player_goal(x, last=True, both=True),
           2962: lambda x, p: TOTAL(x) == 0},
    3275: {4519: player_and(lambda x, p: x.h > x.a), 4520: player_and(lambda x, p: (x.h, x.a) == score(p)),
           **{t: (lambda ok: player_and(lambda x, p: (x.h, x.a) in ok))(ok) for t, ok in {
               4868: {(1, 0), (2, 0), (2, 1)}, 4869: {(1, 0), (2, 1), (3, 1)}, 4870: {(2, 0), (2, 1), (3, 1)},
               5837: {(2, 0), (3, 0), (4, 0)}}.items()}},
    3277: {4521: player_and(lambda x, p: x.h < x.a), 4522: player_and(lambda x, p: (x.h, x.a) == score(p)),
           **{t: (lambda ok: player_and(lambda x, p: (x.h, x.a) in ok))(ok) for t, ok in {
               4871: {(0, 1), (0, 2), (1, 2)}, 4872: {(0, 1), (1, 2), (1, 3)}, 4873: {(0, 2), (1, 2), (1, 3)},
               5838: {(0, 2), (0, 3), (0, 4)}}.items()}},
    3287: {4531: player_and(lambda x, p: x.h > x.a and btts(x))},
    3289: {4532: player_and(lambda x, p: x.h < x.a and btts(x))},
    737: {1444: player_total(True), 1445: player_total(False)},
    1156: {855: lambda x, p: player_exactly(x, 2)},                 # exactly two (rule 29)
    1158: {856: lambda x, p: player_exactly(x, 3)},
    11085: {15468: player_exactly},
    2466: {2869: player_both_halves, 4474: player_both_halves},
    2487: {2267: player_in_window},
    765: {1505: scorecast, 4920: scorecast_other},
    7169: {5901: player_and(lambda x, p: over(TOTAL(x), p)), 5902: player_and(lambda x, p: under(TOTAL(x), p))},
    11049: {15382: player_and(lambda x, p: x.h > x.a), 15383: player_and(lambda x, p: x.h < x.a),
            15384: player_and(lambda x, p: x.h == x.a)},
    2732: {3545: player_assists, 5591: player_assists},
    11143: {15621: chain_any(lambda rec: rec[1])},
    11144: {15623: chain_any(lambda rec: rec[0] or rec[1])},
    3201: {4365: player_yellow_cards(True), 4366: player_yellow_cards(False)},
    6887: {5457: player_sent_off, 10116: no_sending_off},
    3349: {4640: first_card},
    # two players ("A/B")
    9224: {9686: pair_market(lambda x, recs: any(goals for goals, _ in recs))},
    11558: {16617: pair_market(pair_first_goal)},
    11116: {16614: pair_market(lambda x, recs: any(assists for _, assists in recs))},
    11557: {16616: pair_market(lambda x, recs: any(goals or assists for goals, assists in recs))},
    10534: {14027: lambda x, p: over(TOTAL(x), p) and x.qualifier() == 0,
            14029: lambda x, p: under(TOTAL(x), p) and x.qualifier() == 0,
            14031: lambda x, p: over(TOTAL(x), p) and x.qualifier() == 1,
            14033: lambda x, p: under(TOTAL(x), p) and x.qualifier() == 1},
    # position of the first goalscorer: every Yes loses, every No wins, when nobody scores
    8103: {t: zero_goals(TOTAL, t in (7177, 7179, 7181, 7183, 7185, 7187, 8486))
           for t in (*range(7177, 7189), 8486, 8487)},
    11568: {16650: chain_total},
    # a brace or hat-trick by anyone needs a team to score that many
    160: {967: anyone_scores(2, exactly=True), 968: NO(anyone_scores(2, exactly=True))},
    162: {969: anyone_scores(3, exactly=True), 970: NO(anyone_scores(3, exactly=True))},
    104: {2488: lambda x, p: TOTAL(x) < p, 822: nth_goal_kind(True),
          **{t: nth_goal_kind(False) for t in (818, 819, 820, 821)}},
    9894: {12024: lambda x, p: False if TOTAL(x) < p else known(None, NO_EVENTS),
           12025: lambda x, p: True if TOTAL(x) < p else known(None, NO_EVENTS)},
    2468: {2870: team_scorer(0), 3034: lambda x, p: x.h == 0, 5237: team_scorer(0)},
    2470: {2871: team_scorer(1), 3035: lambda x, p: x.a == 0, 5239: team_scorer(1)},
    8029: {7073: team_scorer(0, last=True), 15617: lambda x, p: x.h == 0},
    8031: {7074: team_scorer(1, last=True), 15618: lambda x, p: x.a == 0},
    # ---- from the match events: injury time, sendings off
    800: {1552: or_events(injury_time_goal(), zero_goals(TOTAL, True)),
          2789: or_events(injury_time_goal(True), zero_goals(lambda x: halves_of(x)[1], True))},
    10103: {520: lambda x, p: sent_off(x)},
    10062: {1082: lambda x, p: sent_off(x, 0)}, 10063: {1084: lambda x, p: sent_off(x, 1)},
    156: {963: unless_sent_off(False, False)},                 # penalty and sending off
    3505: {4880: unless_sent_off(False, False)},               # goalkeeper sent off
    10098: {10390: unless_sent_off(False, True)},              # penalty and no sending off
    10099: {10392: unless_sent_off(False, False)},             # sending off and no penalty
    10100: {10394: unless_sent_off(False, True)},              # no penalty and no sending off
    10101: {10396: unless_sent_off(True, True)},               # penalty or sending off
}

# "No" sides: each is the opposite of the "Yes" outcome named here.
# More single markets (added to groups that have rules already, or new ones).
RULES[864].update({1832: lambda x, p: x.h - x.a >= p, 1838: lambda x, p: x.a - x.h >= p})
RULES[2440][2830] = lambda x, p: btts(x)
RULES[10035].update({7382: lambda x, p: last_in(x, None, int(p), int(p))})
RULES.update({
    2738: {3570: lambda x, p: x.h + x.a > 0},                       # post or crossbar
    918: {1895: lambda x, p: first_in(x, None, *span(p)), 1897: lambda x, p: last_in(x, None, *span(p)),
          2204: lambda x, p: in_window(x, None, *span(p)),
          6014: lambda x, p: first_in(x, None, *span(p)), 6016: lambda x, p: last_in(x, None, *span(p)),
          6015: lambda x, p: TOTAL(x) == 0, 6017: lambda x, p: TOTAL(x) == 0},
    7: {3537: lambda x, p: (x.h, x.a) in two_scores(p)},              # 3:2 or 2:3
    1104: {2235: lambda x, p: digit_in(x, p)},                        # digit P in the score
    11582: {16687: lambda x, p: window_each_half(x, *span(p))},       # 1.015: minutes 1-15 of each half
    9895: {12026: lambda x, p: some_goals(x, p, True), 12027: lambda x, p: some_goals(x, p, False)},
    9375: {10531: card_for("why each card was shown")}, 9478: {10529: card_for("why each card was shown")},
    3507: {4882: card_for("who was booked and where he plays")},
    188: {1007: first_or_none(0), 1008: first_or_none(1), 1009: lambda x, p: x.h + x.a == 0},
    9455: {10449: first_or_none(0), 10450: first_or_none(1), 10451: lambda x, p: x.h + x.a == 0},
    8203: {7416: lambda x, p: x.h + x.a > 0, 10043: lambda x, p: x.h + x.a > 0},   # VAR checks
    9556: {10322: lambda x, p: x.a > x.h and x.h >= p and trailed_by(x, 1, p)},
    7809: {6758: two_way_nth(0), 6759: two_way_nth(1)},               # next yellow card (2-way)
    10744: {14589: two_way_nth(0), 14590: two_way_nth(1)},            # next offside (2-way)
    769: {1508: first_of(0), 1509: first_of(1)},                      # first shot on target
    9198: {9594: lambda x, p: anyone_scores(int(p))(x, p)},           # one player scores P or more
    10104: {10314: lambda x, p: line(red_count(x, 0), p)},
    10105: {10316: lambda x, p: line(red_count(x, 1), p)},
    # penalties: decided only when nobody scored (a missed penalty is possible)
    10065: {2862: zero_goals(TOTAL, True), 2863: no_events},
    10066: {4151: zero_goals(lambda x: x.h, True), 4152: no_events},
    10067: {4153: zero_goals(lambda x: x.a, True), 4154: no_events},
    11609: {16776: zero_goals(TOTAL, True), 16777: no_events},
    10087: {10270: win_and_unknown(0)},
    10088: {10278: win_and_unknown(1)},
    9403: {7422: lambda x, p: x.h + x.a > 0, 8218: lambda x, p: x.h + x.a >= p},   # medical team
    787: {4027: first_to_happen("goals"), 4029: first_to_happen("offsides"), 4031: first_to_happen("corners"),
          4033: first_to_happen("throw-ins"), 4035: first_to_happen("goal kicks"), 4037: first_to_happen("fouls")},
    # first and last of a statistic, in its sub-game
    184: {1001: lambda x, p: x.h + x.a > 0 and first_of(0)(x, p), 1003: lambda x, p: x.h + x.a == 0,
          1002: lambda x, p: x.h + x.a > 0 and first_of(1)(x, p)},
    3475: {4822: last_of(0), 4823: last_of(1)},
    3619: {5128: last_of(0), 5129: last_of(1), 10054: lambda x, p: last_in(x, None, *span(p))},
    3621: {5130: last_of(0), 5131: last_of(1)},
    375: {1331: lambda x, p: line(red_count(x, 0) + red_count(x, 1), p)},
    # two-legged ties: regular time, and who went through
    10551: {14105: through(0, lambda x, p: x.h > x.a), 14107: through(1, lambda x, p: x.a > x.h)},
    10552: {14109: through(0, lambda x, p: x.h > x.a, qualify=False),
            14111: through(1, lambda x, p: x.a > x.h, qualify=False)},
    10553: {14113: through(0, lambda x, p: not x.h > x.a, qualify=False),
            14115: through(1, lambda x, p: not x.a > x.h, qualify=False)},
    10554: {14117: through(0, lambda x, p: x.h >= x.a), 14119: through(1, lambda x, p: x.a >= x.h)},
    10555: {14121: through(0, lambda x, p: x.h >= x.a, qualify=False),
            14123: through(1, lambda x, p: x.a >= x.h, qualify=False)},
    10556: {14125: through(0, lambda x, p: not x.h > x.a), 14127: through(1, lambda x, p: not x.a > x.h)},
})

def goal_before_substitution(x, p):
    """First To Happen: the first goal came before the first substitution (a substitution
    in minute 46 is a half-time one, rule 8.26.15)."""
    ev = x.result.events if x.result else None
    if ev is None or ev.subs is None:
        changes = x.stats.get("substitutions")
        if TOTAL(x) == 0 and changes is not None and changes.h + changes.a > 0:
            return False
        raise Unsettled(NO_EVENTS)
    goal = next(((g["half"], g["minute"], g.get("added", 0)) for g in ev.goals), None)
    change = next(((c["half"], c["minute"], c.get("added", 0)) for c in ev.subs), None)
    if goal is None or change is None:
        if goal is None and change is None:
            raise Unsettled("no goal and no substitution: the site's rules decide")
        return change is None
    if goal[:2] == change[:2]:
        raise Unsettled("a goal and a substitution in the same minute")
    return goal < change


RULES[881] = {1023: goal_before_substitution, 1024: NO(goal_before_substitution)}

# More player markets, by the site's rules (8.26: own goals aside, see who_played for
# substitutes)
RULES.update({
    3241: {4469: player_half_goal(0)}, 3243: {4472: player_half_goal(1)},
    8579: {8149: player_goal_assist(True)}, 10069: {12792: player_goal_assist(False)},
    3091: {1428: player_and(lambda x, p: x.h > x.a)}, 3093: {1432: player_and(lambda x, p: x.h < x.a)},
    3095: {3541: player_and(lambda x, p: x.h >= x.a)}, 3097: {3543: player_and(lambda x, p: x.h <= x.a)},
    3279: {4523: player_and(lambda x, p: x.h == x.a)},
    2728: {3539: player_and(lambda x, p: (x.h, x.a) == score(p)), 12176: player_and(other_score(3539))},
    3269: {4513: first_and(lambda x: x.h > x.a)}, 3271: {4515: first_and(lambda x: x.h < x.a)},
    3273: {4517: first_and(lambda x: x.h == x.a)},
    7041: {5677: player_count((1,))},
    3247: {4478: player_beats_team(1)}, 3249: {4480: player_beats_team(0)},
    3245: {4476: player_goal_kind}, 2496: {2989: player_goal_kind, 3549: player_goal_kind},
    3259: {4490: player_goal_kind}, 2734: {3547: player_goal_kind},
    8601: {8202: player_goal_kind}, 8603: {8204: player_goal_kind},
})
RULES[3201][16680] = player_count((0, 1))

NO_SIDES = {
    3241: {4470: 4469}, 3243: {4473: 4472}, 8579: {8150: 8149}, 10069: {12793: 12792},
    3091: {1429: 1428}, 3093: {1433: 1432}, 3095: {3542: 3541}, 3097: {3544: 3543},
    3247: {4479: 4478}, 3249: {4481: 4480}, 3245: {4477: 4476}, 2496: {3550: 3549},
    3259: {4491: 4490}, 2734: {3548: 3547}, 8601: {8203: 8202}, 8603: {8205: 8204},
    11144: {15624: 15623},
    2663: {206: 196, 207: 197, 208: 198, 209: 199}, 2665: {211: 191, 212: 192, 213: 193, 214: 194},
    2667: {202: 201, 204: 203}, 2444: {3524: 3523, 3526: 3525}, 858: {1821: 1820, 1823: 1822},
    854: {1813: 1812, 1815: 1814}, 2668: {1635: 1558, 1636: 1559},
    11212: {15773: 15770, 15774: 15771, 15775: 15772, 15779: 15776, 15780: 15777, 15781: 15778},
    11412: {16261: 16258, 16262: 16259, 16263: 16260, 16267: 16264, 16268: 16265, 16269: 16266},
    9322: {9955: 9954, 9957: 9956}, 2987: {3974: 3973, 10335: 10334}, 2989: {3976: 3975, 10337: 10336},
    10106: {10339: 10338, 10341: 10340}, 9429: {10343: 10342, 10345: 10344, 10371: 10370, 10387: 10386},
    9430: {10347: 10346}, 9431: {10351: 10350}, 9432: {10359: 10358}, 9433: {10363: 10362},
    10107: {10367: 10366}, 10108: {10383: 10382},
    32: {479: 478}, 43: {505: 504}, 44: {507: 506}, 49: {517: 516},
    3007: {3991: 3990, 3993: 3992, 3995: 3994}, 3009: {3997: 3996, 4001: 4000}, 3011: {4003: 4002},
    3239: {4467: 4466}, 10046: {509: 508}, 10047: {511: 510}, 10048: {2354: 2353}, 860: {1825: 1824},
    9897: {12032: 12031}, 9404: {10210: 10209, 10212: 10211, 10214: 10213}, 10096: {10216: 10215},
    10037: {487: 486}, 10038: {489: 488}, 901: {513: 512, 515: 514}, 829: {1653: 1652, 1669: 1668},
    10091: {10275: 10274}, 10092: {10283: 10282}, 11396: {1148: 1147}, 11397: {1150: 1149},
    2880: {1126: 1125}, 2882: {1128: 1127}, 3493: {4853: 4852}, 10032: {497: 496}, 10033: {499: 498},
    10034: {1811: 1810}, 2474: {5210: 5209, 5212: 5211}, 10060: {4855: 4854}, 10061: {4857: 4856},
    10577: {14174: 14173}, 11619: {16798: 16797},
    9313: {9919: 9918, 9921: 9920, 9923: 9922}, 9314: {9925: 9924, 9927: 9926, 9929: 9928},
    9315: {9931: 9930, 9933: 9932, 9935: 9934}, 9316: {9937: 9936, 9939: 9938, 9941: 9940}, 10085: {10269: 10268}, 10086: {10277: 10276},
    9555: {10321: 10320}, 10094: {12585: 12584}, 10095: {12587: 12586},
    7875: {6845: 6844, 6847: 6846}, 7877: {6849: 6848, 6851: 6850}, 7879: {6853: 6852, 6855: 6854},
    7881: {6857: 6856, 6859: 6858}, 9107: {9251: 9250}, 887: {2950: 2949},
    10049: {2558: 2557}, 10050: {2560: 2559}, 10051: {2562: 2561}, 10052: {2564: 2563},
    2884: {815: 814}, 2886: {817: 816}, 96: {813: 812}, 763: {1504: 1503}, 9346: {13547: 13546},
    10204: {13110: 13109, 13114: 13113, 13112: 13111, 13116: 13115}, 281: {1134: 1133, 1132: 1131},
    283: {1138: 1137, 1136: 1135, 1142: 1141, 1140: 1139},
    9418: {10285: 10284, 10287: 10286, 10289: 10288, 10291: 10290, 10293: 10292, 10295: 10294,
           10297: 10296, 10299: 10298, 10301: 10300, 10303: 10302, 10305: 10304, 10307: 10306},
    9427: {10355: 10354, 10357: 10356}, 2460: {2861: 2860}, 2428: {2816: 2815}, 2430: {2818: 2817},
    9886: {11991: 11990, 12007: 12006}, 2382: {2742: 2741, 2744: 2743, 2746: 2745},
    11: {3528: 3527, 3530: 3529, 4865: 4864, 4867: 4866}, 8099: {7174: 7173}, 8101: {7176: 7175},
    880: {2342: 2341, 2344: 2343, 2346: 2345, 2348: 2347, 2350: 2349, 2352: 2351}, 9: {215: 178},
    2468: {5238: 5237}, 2470: {5240: 5239}, 117: {4875: 4874, 5448: 5447}, 2464: {8777: 8776},
    2462: {8775: 8774}, 2466: {4475: 4474}, 2487: {2268: 2267},
    10535: {14036: 14035, 14038: 14037}, 10536: {14040: 14039, 14042: 14041, 14044: 14043, 14046: 14045},
    10537: {14048: 14047, 14050: 14049}, 10538: {14052: 14051, 14054: 14053, 14056: 14055, 14058: 14057},
    10539: {14060: 14059, 14062: 14061}, 10540: {14064: 14063, 14066: 14065, 14068: 14067, 14070: 14069},
    8587: {4723: 4722}, 681: {1377: 1376}, 176: {12132: 12131, 12134: 12133},
    33: {980: 979, 1883: 1882, 1885: 1884}, 10036: {2534: 2533, 2536: 2535}, 9400: {10178: 10177},
    10534: {14028: 14027, 14030: 14029, 14032: 14031, 14034: 14033}, 11142: {15620: 15619}, 11566: {16647: 16646},
    11567: {16649: 16648}, 11568: {16651: 16650}, 11570: {16657: 16656}, 11571: {16659: 16658},
    119: {5870: 5869}, 2732: {3546: 3545, 5592: 5591}, 11143: {15622: 15621}, 6887: {5458: 5457},
    61: {577: 576}, 158: {966: 965}, 9224: {9687: 9686}, 800: {1553: 1552, 2790: 2789}, 10103: {521: 520},
    10062: {1083: 1082}, 10063: {1085: 1084}, 156: {964: 963}, 3505: {4881: 4880},
    10098: {10391: 10390}, 10099: {10393: 10392}, 10100: {10395: 10394}, 10101: {10397: 10396},
    864: {1833: 1832, 1839: 1838}, 2738: {3571: 3570}, 918: {1896: 1895, 1898: 1897, 2205: 2204},
    7: {3538: 3537}, 9556: {10323: 10322}, 9198: {9595: 9594}, 10035: {838: 837, 7383: 7382},
    10104: {10315: 10314}, 10105: {10317: 10316}, 10087: {10271: 10270}, 10088: {10279: 10278},
    9403: {7423: 7422, 8219: 8218},
    787: {4028: 4027, 4030: 4029, 4032: 4031, 4034: 4033, 4036: 4035, 4038: 4037}, 375: {1332: 1331},
    9929: {12144: 12143}, 9930: {12146: 12145}, 9972: {12581: 12580},
    1104: {2236: 2235}, 11582: {16688: 16687}, 9375: {10532: 10531}, 9478: {10530: 10529}, 3507: {4883: 4882},
    8203: {7417: 7416, 10044: 10043},
    349: {1304: 1303}, 353: {1308: 1307}, 355: {1310: 1309}, 8753: {8467: 8466}, 359: {1316: 1315},
    357: {1312: 1311, 1314: 1313},
    10551: {14106: 14105, 14108: 14107}, 10552: {14110: 14109, 14112: 14111},
    10553: {14114: 14113, 14116: 14115}, 10554: {14118: 14117, 14120: 14119},
    10555: {14122: 14121, 14124: 14123}, 10556: {14126: 14125, 14128: 14127},
}
for _g, _pairs in NO_SIDES.items():
    for _no, _yes in _pairs.items():
        RULES[_g][_no] = NO(RULES[_g][_yes])

# Groups the result can't decide at all, and why.
NOT_SETTLEABLE = {
    **dict.fromkeys((50, 883, 9422, 10084, 10262, 11607, 11608, 9423, 9242, 317, 881, 9405),
                    NO_EVENTS),
    **dict.fromkeys((8113, 2983), "needs the competition's winner, which one match doesn't give"),
    10843: NO_EVENTS, 373: NO_EVENTS,
    **dict.fromkeys((8215, 8217), "needs the goalkeepers' touches, which the results don't give"),
    311: "needs the added time shown, which the results don't give",
    9456: "needs the minutes of the throw-ins, which the results don't give",
    **dict.fromkeys((2398, 2402, 2404, 2406), "needs card minutes, which the results don't give"),
    **dict.fromkeys((8991, 8993, 8995, 8997, 8999, 9009, 906),
                    "a combination with cards, players or events the results don't give"),
    **dict.fromkeys((830, 7807, 9394, 9399, 2750, 3559, 3561, 1032, 10044, 10045),
                    "an in-play market: needs the moment it was offered"),
}


class Context:
    """What one outcome is settled against: x.h and x.a are the figures of x.s, the period
    its sub-game covers; x.match is the whole match and x.stats the result's statistics."""

    def __init__(self, s, match, stats, result, group):
        self.s, self.match, self.stats, self.result, self.group = s, match, stats, result, group
        self.h, self.a = (s.h, s.a) if s else (None, None)
        self.pl = None  # the outcome's player, {N: name, I: id, T: team 1 or 2}, if it has one

    def listed(self, t):
        return {score(o.get("P", 0)) for col in self.group.get("E", []) for o in col if o["T"] == t}

    def extra_time(self):
        """(home, away) goals in extra time; None when none was played."""
        return self.result.overtime()[0]

    def qualifier(self):
        """Who went through: known when extra time was played (only at a level tie, first
        leg or not): its winner, or at a level extra time the shoot-out's; else unknown."""
        et, pens = self.result.overtime()
        if et is not None and et[0] != et[1]:
            return 0 if et[0] > et[1] else 1
        if et is not None and pens is not None:
            return pens
        raise Unsettled("needs the tie's outcome (other leg or penalties)")

    def match_winner(self):
        """Who won the match with extra time and penalties: the regular-time winner when no
        extra time was played; else, for a single match level after 90 minutes, the
        extra-time winner or the shoot-out's. Extra time after a decided 90 minutes is a
        second leg's, where who won is left to the tie."""
        if not self.result.periods:
            raise Unsettled("needs the score of each half")
        et, pens = self.result.overtime()
        h, a = self.match.h, self.match.a
        if et is None and h != a:
            return 0 if h > a else 1
        if et is not None and h != a:
            raise Unsettled("a second leg's extra time: needs the tie's outcome")
        if et is not None and et[0] != et[1]:
            return 0 if et[0] > et[1] else 1
        if et is not None and pens is not None:
            return pens
        raise Unsettled("needs the penalty shoot-out")

    def clock(self, team, p, over):
        """Team (None: both) goals from a:00 to b:59 over/under L."""
        L, lo, hi = line_by_clock(p)
        least, most = self.s.window(team, lo, hi, clock=True)
        outcomes = {line(n if over else -n, L if over else -L) for n in range(least, most + 1)}
        if len(outcomes) != 1:
            raise Unsettled(NO_MINUTES)
        return outcomes.pop()

    def each_clock(self, p):
        """Both teams over L from a:00 to b:59."""
        known_fail, open_side = False, False
        for team in (0, 1):
            try:
                if self.clock(team, p, over=True) != WIN:
                    known_fail = True
            except Unsettled:
                open_side = True
        if known_fail:
            return False
        if open_side:
            raise Unsettled(NO_MINUTES)
        return True

    def after_goals(self, n, ok):
        """ok(home, away) for the score after the match's first n goals."""
        if self.h + self.a < n:
            raise Unsettled("fewer goals than that were scored")
        return self.s.agree(lambda q: ok(*after(q, n)))

    def minute_line(self, team, p, flip=False):
        least, most = self.s.minute_sum(team)
        outcomes = {line(-n if flip else n, -p if flip else p) for n in (least, most)}
        if len(outcomes) != 1 or (least != most and VOID in outcomes):
            raise Unsettled(NO_MINUTES)
        return outcomes.pop()

    def minute_band(self, lo, hi):
        least, most = self.s.minute_sum(None)
        if lo <= least and most <= hi:
            return True
        if most < lo or least > hi:
            return False
        raise Unsettled(NO_MINUTES)

    def never_leads(self, team, p):
        """Minutes in the lead under p: 0 when the team never leads; else from the goal
        minutes, when the match events give them."""
        if p > 0 and not led_by(self, team):
            return True
        sp = spells(self.s)
        if sp is None:
            raise Unsettled(NO_MINUTES)
        ahead = [(least, most) for (h, a), least, most in sp if (h - a if team == 0 else a - h) > 0]
        return time_under(sum(t[0] for t in ahead), sum(t[1] for t in ahead), p)

    def level_long(self, p):
        """Minutes level over p: 90 at 0:0; at least 45 when the first goal is after
        half-time; else from the goal minutes, when the match events give them."""
        if self.h + self.a == 0:
            return over(90, p)
        if self.s.halves and self.s.kth_half(1) == 1 and p < 45:
            return True
        sp = spells(self.s)
        if sp is None:
            raise Unsettled(NO_MINUTES)
        level = [(least, most) for (h, a), least, most in sp if h == a]
        return not time_under(sum(t[0] for t in level), sum(t[1] for t in level), p)

    def spell_under(self, team, p, longest=True):
        """The team's longest (shortest) time without a goal under p minutes: 90 when it
        never scores; else from its goal minutes, when the match events give them (see
        gaps)."""
        if self.s.count(team) == 0:
            return over(p, 90)
        goals = goal_minutes(self.s)
        if goals is None:
            raise Unsettled(NO_MINUTES)
        spans = gaps([m for m, t in goals if t == team])
        n = max(spans) if longest else min(spans)
        return time_under(n, n, p)

    def product(self, team):
        """Multi corner: the 1st half's count times the 2nd half's."""
        h1, h2 = halves_of(self, team)
        return h1 * h2

    def first5(self, period):
        """Something happened in minutes 1-5."""
        least, most = period.window(None, 1, 5)
        if least or not most:
            return bool(least)
        raise Unsettled(NO_MINUTES if period.label in MATCH_LABELS else
                        f"needs the minutes of the {period.label}, which the results don't give")

    def none_in_first5(self):
        """No goal, corner, card or penalty in minutes 1-5: lost once a goal, a corner or
        a card is known to have come, else it needs the penalties."""
        for figures in (lambda: self.match, lambda: stat(self, "corners")):
            try:
                if self.first5(figures()):
                    return False
            except Unsettled:
                pass
        try:
            if card_in_first5(self):
                return False
        except Unsettled:
            pass
        raise Unsettled(NO_EVENTS)


def settle_outcome(g, t, p, x):
    """(status, reason) for outcome T of group G with line P."""
    x.t, x.lineups_unknown = t, None
    rules = RULES.get(g)
    rule = rules.get(t) if rules else None
    if rule is None and g in NOT_SETTLEABLE:
        return OPEN, NOT_SETTLEABLE[g]
    if rule is None and x.pl:
        if x.result and x.result.events is not None:
            try:
                player_record(x)
            except Void as e:
                return VOID, str(e)
            except Unsettled as e:
                return OPEN, str(e)
            return OPEN, "needs the player's statistics (shots, fouls, ...), which the match events don't give"
        return OPEN, NO_PLAYERS
    if rules is None:
        return OPEN, f"no settlement rule for market group {g}"
    if rule is None:
        return OPEN, f"no settlement rule for outcome {t} of group {g}"
    if x.s is None and g not in (2382,):
        return OPEN, x.why_no_period
    try:
        r = rule(x, p or 0)
    except Unsettled as e:
        why = str(e)
        if x.s is not None and x.s.label not in MATCH_LABELS and why in (NO_MINUTES, TOO_CLOSE, NO_ORDER):
            what = x.s.label.lower()   # a statistic: its minutes, not the goals'
            why = f"needs the minutes of the {what}, which the results don't give" if why != NO_ORDER else \
                f"needs the order of the {what} inside a half, which the results don't give"
        return OPEN, why
    except Void as e:
        return VOID, str(e)
    status = (WIN if r else LOSE) if isinstance(r, bool) else r
    if x.lineups_unknown:   # a player bet without lineups: void if he didn't play (start)
        who = "players" if "/" in (x.pl or {}).get("N", "") else "player"
        return OPEN, f"{status} if the {who} {x.lineups_unknown}, else void: needs the lineups (match events)"
    return status, ""


MATCH_LABELS = {"match", "1st half", "2nd half", "match with extra time"}


# ---------------------------------------------------------------- results

# Sub-games whose markets are on the match's own goals (who scores, what comes first), or
# on the result's text lines (accumulator figures, performance points): the results have
# no score under these titles, so they settle on the match.
ON_MATCH_GOALS = {"players' stats", "first to happen", "accumulator outcomes", "alternative outcomes", "special bets"}
# ... and these on its goals with extra time included
WITH_EXTRA_TIME = {"player stats (including extra time)"}

LETTERS = str.maketrans({"ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE", "ß": "ss", "đ": "d", "Đ": "D",
                        "ł": "l", "Ł": "L", "ı": "i", "œ": "oe", "þ": "th", "ð": "d"})


def name_words(name):
    """'Jørgen Strand-Larsen' -> {'jorgen', 'strand', 'larsen'}"""
    plain = unicodedata.normalize("NFKD", (name or "").translate(LETTERS)).encode("ascii", "ignore").decode()
    return {w for w in re.split(r"[^a-z]+", plain.lower()) if w}


def alike(a, b):
    """Two spellings that could be one player: a shared word, or a word that starts
    another ("Juanpe", "Juan Pedro Jimenez Melero")."""
    wa, wb = name_words(a), name_words(b)
    return bool(wa & wb) or any(x.startswith(y) or y.startswith(x)
                                for x in wa for y in wb if len(x) >= 3 and len(y) >= 3)


class Events:
    """A match's goals, cards and lineups from the site's statistics feed (football_feed's
    match_events), regular time only:
        goals:     [{team: 0 home | 1 away, half: 0 | 1, minute, player, own, assists}], in order;
                   an own goal counts for the team it helped, its player is the other team's
        cards:     [{team, half, minute, player, red}], in order (None: not known)
        squads:    {0 and 1: {"started": [names], "came on": [names], "bench": [names],
                              "goalkeepers": [names]}}
        subs:      [{team, half, minute, added, on, off}], in order (None: not known)
        red_cards: [home, away] for the match (None: not known)
    minute counts added time as 45 or 90."""

    def __init__(self, data):
        self.goals = data.get("goals") or []
        self.cards = data.get("cards")
        self.squads = {int(k): v for k, v in (data.get("squads") or {}).items()}
        self.red_cards = data.get("red_cards")
        self.subs = data.get("subs")
        self.listed = {0: set(), 1: set()}   # the odds feed's players of each team (settle_snapshot)
        self._left = {}

    def chain(self, team, name):
        """The player and whoever replaced him, then whoever replaced them, in order."""
        if self.subs is None:
            raise Unsettled("needs the substitutions, which these match events don't list")
        out = [name]
        for s in self.subs:
            if s["team"] == team and s["off"] == out[-1]:
                out.append(s["on"])
        return out

    def came_on_at(self, team, name):
        """(half, minute, added) when a substitute came on."""
        if self.subs is None:
            raise Unsettled("needs the substitutions, which these match events don't list")
        for s in self.subs:
            if s["team"] == team and s["on"] == name:
                return s["half"], s["minute"], s.get("added", 0)
        raise Unsettled("the substitution that brought the player on isn't listed")

    def find(self, team, name):
        """(role, name in the lineups) for a player as the odds feed spells him: role is
        "started", "came on" or "bench". The odds feed shortens names ("Yeremy Pino" for
        "Yeremy Jesus Pino Santos"), so every word of the shorter name must be in the
        longer; failing that, the same surname and first initial. (None, None) unless
        exactly one player of the team fits."""
        squad = self.squads.get(team) or {}
        people = [(role, n) for role in ("started", "came on", "bench") for n in squad.get(role) or []]
        words = name_words(name)
        if not words or not people:
            return None, None
        fits = [(r, n) for r, n in people if (lambda w: w and (words <= w or w <= words))(name_words(n))]
        if not fits:
            parts = [w for w in re.split(r"[^a-z]+", unicodedata.normalize("NFKD", name.translate(LETTERS))
                                         .encode("ascii", "ignore").decode().lower()) if w]
            first, last = parts[0], parts[-1]
            fits = [(r, n) for r, n in people
                    if last in name_words(n) and any(w[0] == first[0] for w in name_words(n) - {last})]
        return fits[0] if len(fits) == 1 else (None, None)

    def absent(self, team, name):
        """The player wasn't in the team's matchday squad. Known when the squad is whole (11
        starters and a bench) and every outfield player who played is another of the odds
        feed's names, so the player can't be one of them spelled differently; the
        goalkeepers left over (the odds feed rarely lists them) mustn't look like him."""
        if team not in self._left:
            self._left[team] = self._unmatched(team)
        left = self._left[team]
        return left is not None and not any(alike(name, p) for p in left)

    def _unmatched(self, team):
        """The goalkeepers who played and aren't among the odds feed's names, when every
        other player who played is; else None."""
        squad = self.squads.get(team) or {}
        started, came_on = squad.get("started") or [], squad.get("came on") or []
        if len(started) != 11 or not (came_on or squad.get("bench")) or not self.listed.get(team):
            return None
        matched = {self.find(team, n)[1] for n in self.listed[team]} - {None}
        left = [p for p in started + came_on if p not in matched]
        if any(p not in (squad.get("goalkeepers") or []) for p in left):
            return None
        return left


class Result:
    """A results item: the match, its statistics, and its status. goals, when known, are
    (team, minute) in the order scored and make the minute markets exact; events (see
    Events) give them too, with the scorers, cards and lineups."""

    def __init__(self, item, goals=None, events=None):
        self.item = item
        # a multi-match special ("Home - Away"): the results of the matches it adds up
        self.members = [Result(m) for m in item["members"]] if item.get("members") else None
        self.members_why = item.get("members_why") or ""
        self.events = Events(events) if events is not None else None
        if goals is None and self.events is not None:
            goals = [(g["team"], g["minute"]) + ((bool(g["added"]),) if "added" in g else ())
                     for g in self.events.goals]
        self.status = item.get("status") or ""
        parsed = parse_score(item.get("score"))
        self.total, self.periods = parsed if parsed else (None, None)
        self.match = None
        if parsed:
            if self.periods and len(self.periods) >= 2:
                self.match = Period.from_halves("match", self.periods[:2])
            elif self.periods is None:
                self.match = Period.from_total("match", self.total)
        if goals is not None and self.match is not None:
            exact = Period.from_goals("match", goals)
            if self.match.halves not in (None, exact.halves) or (exact.h, exact.a) != (self.match.h, self.match.a):
                raise ValueError(f"goal minutes {goals} don't add up to the result {self.text!r}")
            self.match = exact
        self.stats, self.texts = {}, {}
        for sg in item.get("subGame") or []:
            p = parse_score(sg.get("score"))
            title = (sg.get("title") or "").strip().lower()
            self.texts[title] = sg.get("score") or ""
            if p and p[1] and len(p[1]) >= 2:
                self.stats[title] = Period.from_halves(title, p[1][:2])
            elif p and not title.startswith("duel"):   # e.g. the penalty shoot-out, "4:2 (4:2)"
                self.stats[title] = Period.from_total(title, p[0])
        # the cards' minutes, when the events have them and agree with the result's count
        if self.events is not None and self.events.cards is not None and "yellow cards" in self.stats:
            exact = Period.from_goals("yellow cards", [(c["team"], c["minute"]) for c in self.events.cards
                                                       if not c["red"]])
            if exact.halves == self.stats["yellow cards"].halves:
                self.stats["yellow cards"] = exact

    @property
    def text(self):
        return self.item.get("score", "")

    def overtime(self):
        """(extra-time goals, shoot-out winner 0 or 1), each None when there was none. The
        score lists the halves, then extra time as one period, then the shoot-out as 1:0
        or 0:1 for its winner, which the total counts too:
          "1:0 (0:0,0:0,1:0)"     Zamora - Valladolid: 0:0, then 1:0 in extra time
          "2:1 (0:0,0:0,1:1,1:0)" Rayo Majadahonda - Mallorca: 1:1 in extra time, home
                                  won the shoot-out (its sub-games: Extra-Time 1:1,
                                  Penalty Shootout 4:3)
          "2:1 (1:1,0:0,0:0,1:0)" Liverpool - Chelsea, League Cup: no extra time there,
                                  its period reads 0:0; Liverpool won on penalties 6:5
        A score that doesn't fit, or that the result's own Extra-Time or Penalty Shootout
        figures contradict, isn't read."""
        p = self.periods
        if not p or len(p) == 2:
            return None, None
        bad = Unsettled(f"can't read extra time and penalties from the result {self.text!r}")
        if len(p) not in (3, 4) or tuple(map(sum, zip(*p))) != tuple(self.total):
            raise bad
        et, pens = p[2], None
        if len(p) == 4 and p[3] in ((1, 0), (0, 1)) and et[0] == et[1]:
            pens = 0 if p[3] == (1, 0) else 1
        elif et[0] == et[1] or (len(p) == 4 and p[3] != (0, 0)):
            raise bad      # a level extra time needs a shoot-out; a decided one has none
        extra, shoot = self.stats.get("extra-time"), self.stats.get("penalty shootout")
        if extra is not None and (extra.h, extra.a) != et:
            raise bad
        if shoot is not None and (pens is None or shoot.h == shoot.a or (shoot.h > shoot.a) != (pens == 0)):
            raise bad
        return et, pens

    def extra_time_played(self):
        """Whether extra time was played. A cup that goes straight to penalties writes a
        0:0 extra-time period too, so a 0:0 one counts only when the result also has an
        Extra-Time sub-game (Antequera - Villarreal: 0:0 (0:0,0:0), then penalties)."""
        et = self.overtime()[0]
        if et is None:
            return False
        if et != (0, 0) or "extra-time" in self.stats:
            return True
        raise Unsettled("a 0:0 extra-time period: extra time, or a cup that goes straight to penalties")

    def problem(self):
        """Why nothing can be settled yet, or ""."""
        if self.status:
            return self.status
        if self.match is None:
            return f"no full-time score in the result ({self.text!r})"
        return ""

    def cancelled(self):
        return "cancel" in self.status.lower()

    def member_scores(self):
        """The regular-time (home, away) of each match a multi-match special is made of.
        They must add up to the special's own score, half by half, as they do on the site
        (England. League Cup, 28 October: five matches, "9:6(6:4,3:2)")."""
        if not self.members:
            raise Unsettled(self.members_why or "a multi-match special: needs the results of its matches")
        scores, sums = [], [0, 0, 0, 0]
        for m in self.members:
            name = f"{m.item.get('opp1')} - {m.item.get('opp2')}"
            if m.status:
                raise Unsettled(f"{name}, a match of the special: {m.status.lower()}")
            if not m.periods or len(m.periods) < 2:
                raise Unsettled(f"no halves in the result of {name} ({m.text!r})")
            (h1, a1), (h2, a2) = m.periods[:2]
            scores.append((h1 + h2, a1 + a2))
            sums = [x + y for x, y in zip(sums, (h1, a1, h2, a2))]
        if not self.periods or [tuple(sums[:2]), tuple(sums[2:])] != [tuple(q) for q in self.periods[:2]]:
            raise Unsettled(f"the special's matches don't add up to its result {self.text!r}")
        return scores

    def period_for(self, pn, tg):
        """The figures a sub-game settles on: (Period, "") or (None, why)."""
        base = self.match
        key = (tg or "").strip().lower()
        if key in WITH_EXTRA_TIME and self.periods and len(self.periods) > 2:
            try:
                et = self.overtime()[0]
            except Unsettled as e:
                return None, str(e)
            base = Period.from_total("match with extra time", (self.match.h + et[0], self.match.a + et[1]))
        elif tg and key not in ON_MATCH_GOALS | WITH_EXTRA_TIME:
            base = self.stats.get(key)
            if base is None:
                return None, f"the result has no '{tg}' figures"
        pn = (pn or "").strip().lower()
        if not pn:
            return base, ""
        if pn in ("1st half", "2nd half"):
            half = base.half(0 if pn == "1st half" else 1)
            if half is None:
                return None, "the result has no half scores"
            half.label = f"{pn} {tg}".strip()
            return half, ""
        return None, f"no result for the period '{pn}'"


def parse_goals(text):
    """'h23,a45+2,h90+3' -> [(0, 23), (1, 45), (0, 90)]: who scored, in order, and the
    minute (added time counts as 45 or 90). Extra-time goals (after 90) are left out."""
    goals = []
    for part in (text or "").replace(" ", "").split(","):
        if not part:
            continue
        m = re.fullmatch(r"([ha12])(\d+)(?:\+(\d+))?", part.lower())
        if not m:
            raise ValueError(f"bad goal {part!r}: use h or a, then the minute, e.g. h23 or a45+2")
        team = 0 if m[1] in "h1" else 1
        minute = int(m[2])
        if m[3] and minute not in (45, 90):
            raise ValueError(f"bad goal {part!r}: added time follows 45 or 90")
        if minute > 90:
            continue
        goals.append((team, max(1, minute)))
    return goals


def settle_game(v, result, label=None):
    """Settle every outcome of one feed game (the match or one of its sub-games)."""
    pn, tg = v.get("PN") or "", v.get("TG") or ""
    label = label or (f"{pn} {tg}".strip() or "match")
    rows = []
    if result.cancelled():
        period, why = None, ""
    else:
        period, why = result.period_for(pn, tg)
    for group in v.get("GE", []):
        g = group.get("G")
        x = Context(period, result.match, result.stats, result, group)
        x.why_no_period = why
        for col in group.get("E", []):
            for o in col:
                x.pl = o.get("PL")
                if result.cancelled():
                    status, reason = VOID, f"match {result.status.lower()}"
                else:
                    status, reason = settle_outcome(g, o["T"], o.get("P", 0), x)
                rows.append({"game": label, "G": g, "T": o["T"], "P": o.get("P", 0), "C": o["C"],
                             "status": status, "reason": reason, "payout": payout(status, o["C"])})
    return rows


def settle_snapshot(snap, item, goals=None, events=None):
    """Settle a saved snapshot ({"game": main game, "subgames": [...]}) against a results
    item; goals, when known, are (team, minute) in the order scored, and events the match
    events (see Events)."""
    result = Result(item, goals, events)
    if result.events is not None:   # the odds feed's players, for telling who wasn't in a squad
        for v in [snap["game"]] + snap.get("subgames", []):
            for o in (o for g in v.get("GE", []) for col in g.get("E", []) for o in col):
                pl = o.get("PL") or {}
                if pl.get("T") in (1, 2):
                    result.events.listed[pl["T"] - 1].update(n.strip() for n in (pl.get("N") or "").split("/") if n.strip())
    problem = result.problem()
    if problem and not result.cancelled():
        return {"result": result.text, "problem": problem, "rows": []}
    rows = settle_game(snap["game"], result)
    for sub in snap.get("subgames", []):
        rows += settle_game(sub, result)
    return {"result": result.text, "problem": "", "rows": rows}


def summary(rows):
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return counts
