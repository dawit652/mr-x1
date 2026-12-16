#!/usr/bin/env python3
"""Checks for tools/settle.py on hand-worked results. Run: python3 tools/test_settle.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import settle as S  # noqa: E402

# Manchester City 5:0 Bradford City (England. League Cup, 2026-12-15), as the results feed gave it
CITY = {"score": "5:0 (2:0,3:0)", "subGame": [{"title": "Corners", "score": "7:1 (4:1,3:0)"},
                                              {"title": "Yellow Cards", "score": "0:0 (0:0,0:0)"}]}


def settle(item, g, t, p=0, pn="", tg="", group=None, goals=None, team=None, why=False):
    """team: 1 or 2 for a player of the home or away team (the outcome's PL.T). why: give
    (status, reason)."""
    r = S.Result(item, goals)
    period, why_not = r.period_for(pn, tg)
    x = S.Context(period, r.match, r.stats, r, {"G": g, "E": [], **(group or {})})
    x.why_no_period = why_not
    x.pl = {"N": "A Player", "T": team} if team else None
    out = S.settle_outcome(g, t, p, x)
    return out if why else out[0]


class Lines(unittest.TestCase):
    def test_whole_half_and_quarter_lines(self):
        self.assertEqual(S.line(5, 4.5), S.WIN)
        self.assertEqual(S.line(5, 5), S.VOID)
        self.assertEqual(S.line(5, 4.75), S.HALF_WIN)     # 4.5 wins, 5 is void
        self.assertEqual(S.line(5, 5.25), S.HALF_LOSE)    # 5 is void, 5.5 loses
        self.assertEqual(S.line(-5, -5.25), S.HALF_WIN)   # under 5.25
        self.assertEqual(S.payout(S.HALF_WIN, 1.9), 1.45)
        self.assertEqual(S.payout(S.HALF_LOSE, 1.9), 0.5)

    def test_p_encodings(self):
        self.assertEqual(S.score(1.001), (1, 1))
        self.assertEqual(S.score(0.002), (0, 2))
        self.assertEqual(S.span(76.09), (76, 90))
        self.assertEqual(S.span(1.015), (1, 15))
        self.assertEqual(S.line_by_minute(150.06), (1.5, 60))
        self.assertEqual(S.line_by_minute(-150.075), (-1.5, 75))
        self.assertEqual(S.line_by_clock(50.0014), (0.5, 1, 15))
        self.assertEqual(S.two_lines(50.015), (0.5, 1.5))
        self.assertEqual(S.two_scores(201.0102), {(2, 1), (1, 2)})
        self.assertEqual(S.three_scores(1020103.0104), {(1, 2), (1, 3), (1, 4)})
        self.assertEqual(S.three_scores(100.0001), {(0, 0), (1, 0), (0, 1)})

    def test_parse(self):
        self.assertEqual(S.parse_score("2:1 (1:0,1:1)"), ((2, 1), [(1, 0), (1, 1)]))
        self.assertEqual(S.parse_score("10:11(4:4,6:7)"), ((10, 11), [(4, 4), (6, 7)]))
        self.assertEqual(S.parse_score("2:1"), ((2, 1), None))
        self.assertIsNone(S.parse_score("Match total: 69 pts"))
        self.assertEqual(S.parse_goals("h12, a45+2,h90+3,a101"), [(0, 12), (1, 45), (0, 90)])


class FiveNil(unittest.TestCase):
    cases = [
        ((1, 1), S.WIN), ((1, 2), S.LOSE), ((8, 5), S.WIN), ((8, 6), S.LOSE),
        ((17, 9, 2.5), S.WIN), ((17, 9, 5), S.VOID), ((17, 10, 5), S.VOID), ((17, 9, 6), S.LOSE),
        ((99, 3827, 4.75), S.HALF_WIN), ((99, 3828, 4.75), S.HALF_LOSE),
        ((2, 7, -4.5), S.WIN), ((2, 7, -5), S.VOID), ((2, 8, 4.5), S.LOSE), ((2, 8, 5), S.VOID),
        ((2854, 3829, -5.25), S.HALF_LOSE), ((2854, 3830, 5.25), S.HALF_WIN),
        ((27, 424, -4), S.WIN), ((27, 425, -5), S.WIN), ((27, 426, -6), S.WIN),
        ((136, 731, 5), S.WIN), ((136, 731, 4.001), S.LOSE),
        ((19, 181), S.WIN), ((14, 183), S.WIN), ((11, 15), S.WIN), ((71, 669), S.WIN),
        ((18, 190), S.WIN), ((3239, 4466), S.LOSE), ((10046, 508), S.WIN),
        ((2663, 197, 2.5), S.WIN), ((2663, 207, 2.5), S.LOSE), ((852, 1808), S.WIN), ((2418, 2803), S.WIN),
        ((9939, 4550, 4.006), S.WIN), ((864, 1830, 3.005), S.WIN), ((3011, 4002, 150.015), S.WIN),
        ((9898, 12037, 0.0001), S.WIN), ((3265, 7197, 4000500.06), S.WIN),
        # goal order: only City scored, so every order is known
        ((20, 388, 1), S.WIN), ((20, 389, 2), S.LOSE), ((20, 390, 6), S.WIN), ((154, 475), S.WIN),
        ((60, 578, 3), S.WIN), ((60, 580, 6), S.WIN), ((2880, 1125, 3), S.WIN), ((7875, 6844), S.WIN),
        ((11581, 16684), S.WIN), ((10032, 496), S.LOSE), ((9107, 9250, 1.001), S.LOSE),
        ((9107, 9250, 2), S.WIN), ((9406, 10217), S.WIN), ((9407, 10221), S.WIN), ((9313, 9918, 1), S.WIN),
        # goal minutes: decided only where the half scores decide them
        ((73, 658), S.WIN), ((73, 659), S.LOSE), ((73, 654), S.OPEN), ((75, 651), S.WIN),
        ((887, 2949, 1.045), S.WIN), ((887, 2949, 46.06), S.OPEN), ((12, 2952, 46.09), S.LOSE),
        ((309, 1197, 150.06), S.WIN), ((309, 1197, 250.06), S.OPEN), ((303, 1189, 60), S.WIN),
        ((303, 1189, 15), S.OPEN), ((763, 1503, 75), S.LOSE), ((9381, 13543, 50.0044), S.WIN),
        ((9346, 13546, 50.0044), S.LOSE), ((9348, 10010, 131.5), S.WIN), ((10042, 1032, 0.5), S.WIN),
        ((10204, 13114, 60.5), S.WIN), ((2888, 4406, 3.002), S.WIN), ((2414, 2793, 30), S.LOSE),
        # statistics from the result
        ((17, 9, 9.5, "", "Corners"), S.LOSE), ((1, 1, 0, "1st half", "Corners"), S.WIN),
        ((132, 850, 11.5, "", "Corners"), S.WIN), ((283, 1135, 9.5), S.WIN), ((281, 1134, 9.5), S.WIN),
        ((9418, 10284, 6.5), S.WIN), ((9418, 10290, 0.5), S.WIN), ((17, 9, 2.5, "", "Shots On Target"), S.OPEN),
        ((17, 9, 1.5, "1st half", ""), S.WIN), ((17, 10, 2.5, "2nd half", ""), S.LOSE),
        # events the result doesn't give
        ((61, 576), S.OPEN), ((10103, 520), S.OPEN), ((100, 794), S.OPEN), ((7, 1), S.OPEN),
    ]

    def test_cases(self):
        for args, want in self.cases:
            with self.subTest(args=args):
                self.assertEqual(settle(CITY, *args), want)

    def test_any_other_score(self):
        group = {"E": [[{"T": 731, "P": 1}, {"T": 731, "P": 5}, {"T": 3786}]]}
        self.assertEqual(settle(CITY, 136, 3786, 0, group=group), S.LOSE)
        group = {"E": [[{"T": 731, "P": 1}, {"T": 731, "P": 2}, {"T": 3786}]]}
        self.assertEqual(settle(CITY, 136, 3786, 0, group=group), S.WIN)


class Others(unittest.TestCase):
    def test_extra_time_settles_on_90_minutes(self):
        item = {"score": "2:1 (0:1,1:0,0:0,1:0)"}           # 1:1 after 90 minutes
        self.assertEqual(settle(item, 1, 2), S.WIN)
        self.assertEqual(settle(item, 17, 10, 2.5), S.WIN)
        self.assertEqual(settle(item, 100, 794), S.WIN)     # through in extra time

    def test_cancelled_match_is_void(self):
        snap = {"game": {"GE": [{"G": 1, "E": [[{"T": 1, "C": 1.5}], [{"T": 2, "C": 4}]]}]}}
        out = S.settle_snapshot(snap, {"score": "0:0 (0:0)", "status": "Match canceled"})
        self.assertEqual({r["status"] for r in out["rows"]}, {S.VOID})

    def test_order_inside_a_half_stays_open(self):
        item = {"score": "1:1 (1:1,0:0)"}
        self.assertEqual(settle(item, 20, 388, 1), S.OPEN)  # who scored first is unknown
        self.assertEqual(settle(item, 20, 390, 3), S.WIN)   # but there was no third goal
        self.assertEqual(settle(item, 7879, 6852), S.OPEN)
        self.assertEqual(settle(item, 7881, 6856), S.LOSE)  # nobody lost

    def test_goal_minutes_settle_everything(self):
        item = {"score": "1:1 (1:1,0:0)"}
        goals = [(1, 10), (0, 40)]
        self.assertEqual(settle(item, 20, 389, 1, goals=goals), S.WIN)
        self.assertEqual(settle(item, 73, 654, goals=goals), S.WIN)        # first goal by 15
        self.assertEqual(settle(item, 303, 1191, 30, goals=goals), S.WIN)   # away ahead at 30
        self.assertEqual(settle(item, 10577, 14173, goals=goals), S.WIN)    # home trailed, drew
        self.assertEqual(settle(item, 11619, 16797, goals=goals), S.LOSE)   # home never led
        with self.assertRaises(ValueError):
            S.Result(item, [(0, 10), (0, 40)])

    def test_comeback(self):
        item = {"score": "2:1 (0:1,2:0)"}
        self.assertEqual(settle(item, 10032, 496), S.WIN)
        self.assertEqual(settle(item, 7881, 6858), S.WIN)   # away scored first and lost
        self.assertEqual(settle(item, 60, 578, 2), S.WIN)
        self.assertEqual(settle(item, 2474, 5209), S.WIN)

    def test_half_time_specials(self):
        item = {"score": "1:2 (1:0,0:2)"}                    # home led at half-time, away won
        self.assertEqual(settle(item, 11, 2858), S.WIN)      # HT-FT 1/2 X
        self.assertEqual(settle(item, 11, 3527), S.WIN)      # HT-FT W1/W2 X - Yes
        self.assertEqual(settle(item, 11, 3528), S.LOSE)     # ... - No
        self.assertEqual(settle(item, 11, 4864), S.LOSE)     # HT-FT W1/W1 X - Yes
        self.assertEqual(settle(item, 11, 2859), S.LOSE)
        self.assertEqual(settle(item, 8099, 7173, 1), S.WIN)               # home won the 1st half by 1
        self.assertEqual(settle(item, 8099, 7173, 1, pn="1st half"), S.WIN)
        self.assertEqual(settle(item, 8101, 7176, 1, pn="1st half"), S.WIN)

    def test_all_goals_at_one_end(self):
        """The teams change ends at half time: home's first-half goals and away's
        second-half goals go in at the same end."""
        item = {"score": "1:1 (1:0,0:1)"}                    # both at one end
        self.assertEqual(settle(item, 9972, 12580), S.WIN)
        self.assertEqual(settle(item, 9972, 12581), S.LOSE)
        self.assertEqual(settle(item, 9929, 12143), S.WIN)   # home's one goal: one end
        self.assertEqual(settle(item, 9930, 12145), S.WIN)
        item = {"score": "2:1 (1:0,1:1)"}                    # home scored in both halves
        self.assertEqual(settle(item, 9972, 12581), S.WIN)
        self.assertEqual(settle(item, 9929, 12144), S.WIN)
        self.assertEqual(settle(item, 9930, 12145), S.WIN)
        item = {"score": "1:1 (1:1,0:0)"}                    # one goal at each end
        self.assertEqual(settle(item, 9972, 12580), S.LOSE)
        item = {"score": "0:0 (0:0,0:0)"}                    # no goals: no
        for g, no in ((9972, 12581), (9929, 12144), (9930, 12146)):
            self.assertEqual(settle(item, g, no), S.WIN)
        self.assertEqual(settle({"score": "1:0"}, 9972, 12580), S.OPEN)    # no halves

    def test_multi_match_special(self):
        """England. League Cup, 28 October: the special "Home - Away", "5 Matches", adds up
        the five matches' regular time (two of them went to penalties)."""
        games = ["2:1 (1:1,0:0,0:0,1:0)", "3:2 (3:1,0:1)", "3:0 (1:0,2:0)", "3:2 (1:1,1:1,0:0,1:0)", "0:1 (0:1,0:0)"]
        members = [{"opp1": f"Home {i}", "opp2": f"Away {i}", "score": sc} for i, sc in enumerate(games)]
        item = {"score": "9:6(6:4,3:2)", "dopInfo": "5 Matches", "members": members}
        for (g, t, p), want in {
                (367, 1323, 4.5): S.WIN, (367, 1324, 4.5): S.LOSE, (367, 1323, 5.5): S.LOSE,   # best match total 5
                (369, 1325, 2.5): S.WIN, (2724, 3533, 3.5): S.LOSE, (2726, 3536, 2.5): S.WIN,  # 3, home 3, away 2
                (1091, 2200, 250.025): S.WIN, (1091, 2201, 250.025): S.LOSE,   # 3 matches over 2.5 goals
                (1091, 2202, 250.015): S.WIN, (1091, 2203, 250.015): S.LOSE,   # 2 under 2.5
                (9240, 9724, 0.015): S.WIN,                                    # 2 teams without a goal
                (9240, 9724, 100.025): S.WIN, (9240, 9725, 100.025): S.LOSE,   # 3 teams on exactly 1
                (3081, 4187, 1.5): S.WIN, (3081, 4190, 0.5): S.WIN, (3081, 4296, 0.5): S.WIN,  # 1:1, 2:2
                (3081, 4300, 0.5): S.WIN, (3081, 4193, 1.5): S.WIN,            # 3:0; two shoot-outs
                (3081, 4191, 0.5): S.OPEN,                                     # extra time or straight to pens?
                (361, 1317, 1.5): S.WIN, (361, 1319, 1.5): S.WIN, (361, 1322, 1.5): S.WIN,  # 2 home, 2 draws, 1 away
                (377, 1333, 2.5): S.WIN,
                (8227, 7446, 50000.0101): S.WIN, (8227, 7446, 50201.0102): S.LOSE,   # one 1-1, no 2-1
                (8227, 7447, 50201.0102): S.WIN, (8227, 7446, 50302.0203): S.WIN,    # one 3-2
                (349, 1303, 0): S.LOSE, (349, 1304, 0): S.WIN, (353, 1307, 0): S.LOSE, (355, 1310, 0): S.WIN,
                (8753, 8466, 0): S.LOSE, (359, 1315, 0): S.LOSE, (357, 1312, 2.5): S.WIN, (357, 1313, 2.5): S.LOSE,
                (1, 1, 0): S.WIN, (17, 9, 14.5): S.WIN}.items():     # its own markets: on 9:6
            with self.subTest(g=g, t=t, p=p):
                self.assertEqual(settle(item, g, t, p), want)
        self.assertEqual(settle(dict(item, members=members[:4]), 367, 1323, 4.5), S.OPEN)   # doesn't add up
        cancelled = [dict(members[0], status="Cancelled")] + members[1:]
        self.assertEqual(settle(dict(item, members=cancelled), 367, 1323, 4.5), S.OPEN)
        self.assertEqual(settle({"score": "9:6(6:4,3:2)"}, 361, 1317, 1.5), S.OPEN)        # matches unknown

    def test_digits_windows_var_and_firsts(self):
        shots = {"score": "2:1 (1:0,1:1)", "subGame": [{"title": "Shots On Target", "score": "12:3 (5:1,7:2)"},
                                                      {"title": "VAR Checks", "score": "0:1 (0:1,0:0)"},
                                                      {"title": "Goal kicks", "score": "0:4 (0:2,0:2)"},
                                                      {"title": "Yellow Cards", "score": "2:1 (1:0,1:1)"}]}
        sot = dict(tg="Shots On Target")
        self.assertEqual(settle(shots, 1104, 2235, 3, **sot), S.WIN)      # 12:3 shows a 3
        self.assertEqual(settle(shots, 1104, 2236, 5, **sot), S.WIN)      # ... and no 5
        self.assertEqual(settle(shots, 1104, 2235, 2, **sot), S.OPEN)     # the 2 of 12: counted?
        self.assertEqual(settle(shots, 8203, 7416, tg="VAR Checks"), S.WIN)
        self.assertEqual(settle(shots, 8203, 7417, tg="VAR Checks", pn="2nd half"), S.WIN)
        self.assertEqual(settle(shots, 188, 1008, tg="Goal kicks"), S.WIN)   # only the away side had any
        self.assertEqual(settle(shots, 188, 1009, tg="Goal kicks"), S.LOSE)
        self.assertEqual(settle(shots, 9375, 10531, tg="Yellow Cards"), S.OPEN)
        self.assertEqual(settle(CITY, 9375, 10532, tg="Yellow Cards"), S.WIN)   # no cards at all
        self.assertEqual(settle(CITY, 3507, 4882, tg="Special bets"), S.LOSE)
        minutes = S.parse_goals("h10,a50,h80")                                # 2:1 (1:0,1:1)
        self.assertEqual(settle(shots, 11582, 16687, 1.015, goals=minutes), S.WIN)   # 10' and 50'
        self.assertEqual(settle(shots, 11582, 16687, 1.015), S.OPEN)
        self.assertEqual(settle({"score": "1:0 (1:0,0:0)"}, 11582, 16688, 1.015), S.WIN)  # none after the break
        self.assertEqual(settle({"score": "0:0 (0:0,0:0)"}, 9895, 12027, 0.5), S.WIN)    # six-yard box goals
        self.assertEqual(settle({"score": "1:0 (1:0,0:0)"}, 9895, 12027, 0.5), S.OPEN)

    def test_result_and_both_score(self):
        self.assertEqual(settle({"score": "2:1 (1:0,1:1)"}, 880, 1855), S.WIN)
        self.assertEqual(settle({"score": "2:0 (1:0,1:0)"}, 880, 1855), S.LOSE)    # away didn't score
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 880, 1857), S.WIN)
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 880, 2348), S.LOSE)    # 1X & both score - No
        self.assertEqual(settle({"score": "0:0 (0:0,0:0)"}, 9, 178), S.WIN)        # Draw 0-0
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 9, 215), S.WIN)
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 9, 2185), S.WIN)

    def test_players_are_ruled_out_by_their_team_goals(self):
        # Without lineups a bet the score decides is lost (won) only if the player played,
        # or started where the rules count only the starting 11; else it is void
        ps = "Players' stats"
        item = {"score": "2:1 (1:0,1:1)"}                   # home scored the first goal

        def decided(status, need, *args, **kw):
            got, why = settle(*args, tg=ps, why=True, **kw)
            self.assertEqual(got, S.OPEN, why)
            self.assertTrue(why.startswith(f"{status} if the player {need}, else void"), why)
        decided(S.LOSE, "started", item, 117, 833, team=2)                  # away player first goal
        self.assertEqual(settle(item, 117, 833, tg=ps, team=1), S.OPEN)      # a home player may have
        decided(S.WIN, "started", item, 117, 4875, team=2)                  # ... - No
        self.assertEqual(settle(item, 118, 834, tg=ps, team=2), S.OPEN)      # last goal order unknown
        self.assertEqual(settle(item, 117, 2960, tg=ps), S.LOSE)             # No Goals
        self.assertEqual(settle(item, 3275, 4519, tg=ps, team=1), S.OPEN)    # scores and home wins
        decided(S.LOSE, "played", {"score": "1:2 (1:0,0:2)"}, 3275, 4519, team=1)
        decided(S.LOSE, "played", item, 1158, 856, team=1)                  # hat-trick: home scored 2
        decided(S.LOSE, "started", item, 737, 1444, 1.5, team=2)            # over 1.5: away scored 1
        decided(S.WIN, "started", item, 737, 1445, 1.5, team=2)
        decided(S.LOSE, "played", item, 11085, 15468, 2, team=2)            # exactly 2
        decided(S.LOSE, "played from before the first goal", item, 765, 1505, 2.001, team=2)
        self.assertEqual(settle(item, 765, 1505, 2.001, tg=ps, team=1), S.OPEN)
        decided(S.LOSE, "played", {"score": "2:0 (2:0,0:0)"}, 2466, 2869, team=1)  # both halves
        self.assertEqual(settle(item, 162, 969, tg=ps), S.LOSE)             # nobody can have a hat-trick
        self.assertEqual(settle(item, 3357, 4650, 1.5, tg=ps, team=1), S.OPEN)  # shots: no figures
        decided(S.LOSE, "started", {"score": "0:0 (0:0,0:0)"}, 11142, 15619)  # no team given
        decided(S.LOSE, "played", {"score": "2:0 (1:0,1:0)"}, 3241, 4469, team=2)  # 1st half: away didn't
        decided(S.LOSE, "started", item, 3249, 4480, team=2)               # away player: 1 goal, home 2

    def test_player_markets_with_extra_time(self):
        item = {"score": "1:0 (0:0,0:0,1:0)"}               # Zamora - Valladolid: 1:0 in extra time
        lost = "lose if the player started, else void"      # no lineups
        self.assertTrue(settle(item, 11568, 16650, 0.5, tg="Players' stats", team=1, why=True)[1].startswith(lost))
        self.assertEqual(settle(item, 11568, 16650, 0.5, tg="Player stats (including extra time)", team=1),
                         S.OPEN)
        self.assertEqual(settle(item, 10534, 14029, 2.5), S.WIN)            # home through, under 2.5 in 90'
        pens = {"score": "1:0 (0:0,0:0,0:0,1:0)"}           # 0:0 after extra time, home won on penalties
        self.assertTrue(settle(pens, 11568, 16650, 0.5, tg="Player stats (including extra time)", team=1,
                               why=True)[1].startswith(lost))  # the shoot-out isn't a goal
        self.assertEqual(settle(pens, 10534, 14029, 2.5), S.WIN)

    def test_first_goalscorer_position_needs_a_goalless_match(self):
        self.assertEqual(settle({"score": "0:0 (0:0,0:0)"}, 8103, 7177), S.LOSE)
        self.assertEqual(settle({"score": "0:0 (0:0,0:0)"}, 8103, 7178), S.WIN)
        self.assertEqual(settle(CITY, 8103, 7177), S.OPEN)

    def test_cup_ties(self):
        # Antequera - Villarreal (Copa del Rey): 1:1 after 90 minutes, no goal in extra time,
        # Antequera won the shoot-out; the score counts it as a fourth period, 1:0
        et = {"score": "2:1 (0:1,1:0,0:0,1:0)", "subGame": [{"title": "Extra-Time", "score": "0:0 (0:0,0:0)"},
                                                             {"title": "Penalty Shootout", "score": "4:2 (4:2)"}]}
        self.assertEqual(settle(et, 100, 794), S.WIN)        # to qualify: won the shoot-out
        self.assertEqual(settle(et, 100, 795), S.LOSE)
        self.assertEqual(settle(et, 8587, 4722), S.WIN)      # extra time - yes
        self.assertEqual(settle(et, 101, 401), S.WIN)        # team wins, extra time and penalties included
        self.assertEqual(settle(et, 101, 402), S.LOSE)
        self.assertEqual(settle({**et, "subGame": [{"title": "Penalty Shootout", "score": "2:4 (2:4)"}]},
                                100, 794), S.OPEN)           # the figures contradict each other
        # Zamora - Valladolid, Copa del Rey: won in extra time, no shoot-out period
        zamora = {"score": "1:0 (0:0,0:0,1:0)", "subGame": [{"title": "Extra-Time", "score": "1:0 (1:0,0:0)"}]}
        self.assertEqual(settle(zamora, 100, 794), S.WIN)
        self.assertEqual(settle(zamora, 101, 401), S.WIN)
        self.assertEqual(settle(zamora, 8587, 4722), S.WIN)
        self.assertEqual(settle(zamora, 1, 2), S.WIN)        # a draw after 90 minutes
        # Rayo Majadahonda - Mallorca: 1:1 in extra time, home won the shoot-out 4:3
        rayo = {"score": "2:1 (0:0,0:0,1:1,1:0)", "subGame": [{"title": "Extra-Time", "score": "1:1 (0:1,1:0)"},
                                                               {"title": "Penalty Shootout", "score": "4:3 (4:3)"}]}
        self.assertEqual(settle(rayo, 100, 794), S.WIN)
        self.assertEqual(settle(rayo, 101, 402), S.LOSE)
        # Liverpool - Chelsea, League Cup: straight to penalties, the extra-time period reads 0:0
        lc = {"score": "2:1 (1:1,0:0,0:0,1:0)", "subGame": [{"title": "Penalty Shootout", "score": "6:5 (6:5)"}]}
        self.assertEqual(settle(lc, 100, 794), S.WIN)
        self.assertEqual(settle(lc, 101, 401), S.WIN)
        self.assertEqual(settle(lc, 8587, 4722), S.OPEN)     # extra time, or none at all?
        self.assertEqual(settle({"score": "3:1 (1:1,0:0,1:0,1:0)"}, 100, 794), S.OPEN)  # pens after a won ET?
        self.assertEqual(settle({"score": "2:2 (1:1,0:0,1:1)"}, 100, 794), S.OPEN)     # level ET, no shoot-out
        self.assertEqual(settle(et, 10537, 14047), S.WIN)    # home through and a draw in regular time
        self.assertEqual(settle(et, 10537, 14049), S.LOSE)
        self.assertEqual(settle(et, 10539, 14059), S.WIN)    # home was losing and went through
        self.assertEqual(settle(et, 10540, 14063), S.LOSE)   # away scored first
        self.assertEqual(settle(et, 10540, 14069), S.WIN)    # away scored first and went out
        self.assertEqual(settle(et, 10538, 14051, 2), S.WIN)  # home through and won the 2nd half
        self.assertEqual(settle(et, 10535, 14035, 0.5), S.WIN)  # both scored over 0.5 in 90'
        second_leg = {"score": "3:1 (1:0,1:0,1:1,0:0)"}     # 1:1 in extra time: penalties
        self.assertEqual(settle(second_leg, 100, 794), S.OPEN)
        self.assertEqual(settle(second_leg, 101, 401), S.OPEN)
        self.assertEqual(settle(second_leg, 10536, 14041, 1.5), S.LOSE)  # home over 1.5 in 90'
        no_et = {"score": "2:0 (1:0,1:0)"}
        self.assertEqual(settle(no_et, 8587, 4723), S.WIN)
        self.assertEqual(settle(no_et, 101, 401), S.WIN)
        self.assertEqual(settle(no_et, 100, 794), S.OPEN)    # maybe a second leg
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 101, 402), S.OPEN)  # straight to penalties
        self.assertEqual(settle({"score": "5:4 (1:0,0:1,0:0,0:0,4:3)"}, 100, 794), S.OPEN)

    def test_accumulators_and_performance_points(self):
        # Manchester City 5:0 Bradford City: 8 corners, 1 card (a red: no yellow card)
        city = {"score": "5:0 (2:0,3:0)", "subGame": [
            {"title": "Corners", "score": "7:1 (4:1,3:0)"}, {"title": "Yellow Cards", "score": "0:0 (0:0,0:0)"},
            {"title": "Accumulator Outcomes", "score": "Goals: 5 Corners: 8 Cards: 1"},
            {"title": "Alternative Outcomes", "score": "Match total: 84 pts. Performance Team 1: 76 pts. "
             "Performance Team 2: -7 pts. Cards Team 1: 0 pts. Cards Team 2: 25 pts. Points for the first "
             "5 mins: 13 pts.     Match Score: 10 pts.    Corners: 3 pts.    Cards: 0 pts."}]}
        acc, alt = "Accumulator Outcomes", "Alternative Outcomes"
        self.assertEqual(settle(city, 2478, 2888, 250.1, tg=acc), S.LOSE)     # under 2.5 goals, under 10 corners
        self.assertEqual(settle(city, 2478, 2891, 250.1, tg=acc), S.WIN)      # over 2.5, under 10
        self.assertEqual(settle(city, 2478, 2892, 250.1012, tg=acc), S.LOSE)  # over 2.5, 10-12
        self.assertEqual(settle(city, 2476, 2882, 250.04, tg=acc), S.WIN)     # over 2.5 goals, under 4 cards
        self.assertEqual(settle(city, 2410, 2783, 1000.04, tg=acc), S.WIN)    # under 10 corners, under 4 cards
        self.assertEqual(settle(city, 2410, 2801, 1012.0406, tg=acc), S.LOSE)  # 10-12 corners, 4-6 cards
        self.assertEqual(settle(city, 2484, 2903, 10.004, tg=acc), S.WIN)     # W1, under 10, under 4
        self.assertEqual(settle(city, 2484, 2912, 10.004, tg=acc), S.LOSE)    # X ...
        self.assertEqual(settle(city, 2484, 2905, 1012.0406, tg=acc), S.LOSE)
        self.assertEqual(settle(city, 2486, 6140, 25055.025, tg=acc), S.LOSE)  # over 2.5 cards: 1
        self.assertEqual(settle(city, 2390, 2760, 51, tg=alt), S.WIN)          # home 76 points: 51 or more
        self.assertEqual(settle(city, 2390, 2759, 41.05, tg=alt), S.LOSE)      # 41-50
        self.assertEqual(settle(city, 2392, 2762, 0.01, tg=alt), S.OPEN)       # away -7: below 0-10
        self.assertEqual(settle(city, 2480, 2898, 81.09, tg=alt), S.WIN)       # 84 in 81-90
        self.assertEqual(settle(city, 2480, 2899, 101, tg=alt), S.LOSE)
        barca = {"score": "0:3 (0:3,0:0)", "subGame": [{"title": "Accumulator Outcomes",
                                                         "score": "Goals: 3 Corners: 12 Cards: 6"}]}
        self.assertEqual(settle(barca, 2486, 6140, 25085.055, tg=acc), S.WIN)  # over 2.5, 8.5 and 5.5
        # Antequera - Villarreal went to penalties: the line's goals (3) count the shoot-out
        pens = {"score": "2:1 (0:1,1:0,0:0,1:0)", "subGame": [{"title": "Accumulator Outcomes",
                                                                "score": "Goals: 3 Corners: 8 Cards: 5"}]}
        self.assertEqual(settle(pens, 2478, 2891, 250.1, tg=acc), S.OPEN)
        self.assertEqual(settle(pens, 2410, 2784, 1000.0406, tg=acc), S.WIN)  # under 10 corners, 4-6 cards
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 2410, 2784, 1000.0406, tg=acc), S.OPEN)  # no line

    def test_single_markets(self):
        city = {"score": "5:0 (2:0,3:0)", "subGame": CITY["subGame"] + [
            {"title": "Shots On Target", "score": "6:0 (3:0,3:0)"}, {"title": "Offsides", "score": "2:0 (0:0,2:0)"},
            {"title": "Posts and Crossbars", "score": "0:0 (0:0,0:0)"}, {"title": "Medical Team", "score": "1:0 (1:0,0:0)"}]}
        self.assertEqual(settle(city, 864, 1832, 3), S.WIN)            # home wins by 3 or more
        self.assertEqual(settle(city, 864, 1833, 3), S.LOSE)
        self.assertEqual(settle(city, 864, 1838, 3), S.LOSE)
        self.assertEqual(settle(city, 2440, 2830), S.LOSE)             # both teams to score
        self.assertEqual(settle(city, 7, 3537, 302.0203), S.LOSE)      # 3:2 or 2:3
        self.assertEqual(settle(city, 7, 3538, 302.0203), S.WIN)
        self.assertEqual(settle({"score": "3:2 (1:1,2:1)"}, 7, 3537, 302.0203), S.WIN)
        self.assertEqual(settle({"score": "2:3 (2:0,0:3)"}, 9556, 10322, 2), S.WIN)  # away 2 down, won
        self.assertEqual(settle(city, 2738, 3570, tg="Posts and Crossbars"), S.LOSE)
        self.assertEqual(settle(city, 2738, 3571, tg="Posts and Crossbars"), S.WIN)
        self.assertEqual(settle(city, 769, 1508, tg="Shots On Target"), S.WIN)        # only home had any
        self.assertEqual(settle(city, 10744, 14589, 1, tg="Offsides"), S.WIN)         # first offside home
        self.assertEqual(settle(city, 10744, 14590, 1, tg="Offsides"), S.LOSE)
        self.assertEqual(settle(city, 10744, 14589, 3, tg="Offsides"), S.VOID)        # no third offside
        self.assertEqual(settle(city, 7809, 6758, 1, tg="Yellow Cards"), S.VOID)      # no yellow card
        self.assertEqual(settle(city, 9403, 7422, tg="Medical Team"), S.WIN)          # entered once
        self.assertEqual(settle(city, 9403, 8218, 2, tg="Medical Team"), S.LOSE)
        self.assertEqual(settle(city, 10066, 4151), S.OPEN)            # home scored: a penalty?
        self.assertEqual(settle(city, 10067, 4153), S.LOSE)            # away scored nothing
        self.assertEqual(settle(city, 10088, 10278), S.LOSE)           # away didn't win
        self.assertEqual(settle(city, 10088, 10279), S.WIN)
        self.assertEqual(settle(city, 787, 4029, tg="First To Happen"), S.OPEN)  # offsides came
        self.assertEqual(settle(city, 787, 4027, tg="First To Happen"), S.OPEN)
        self.assertEqual(settle({**city, "score": "0:0 (0:0,0:0)"}, 787, 4027, tg="First To Happen"), S.LOSE)
        self.assertEqual(settle(city, 10104, 10314, 0.5), S.OPEN)      # sendings off need the events
        self.assertEqual(settle(city, 3621, 5130, tg="Shots On Target"), S.WIN)       # last shot: home's
        self.assertEqual(settle(city, 3619, 5129, tg="Offsides"), S.LOSE)             # last offside: home's
        subs = {"score": "5:0 (2:0,3:0)", "subGame": [{"title": "Substitutions", "score": "4:5 (0:1,4:4)"}]}
        self.assertEqual(settle(subs, 184, 1002, tg="Substitutions"), S.WIN)          # first sub: away's
        self.assertEqual(settle(subs, 184, 1003, tg="Substitutions"), S.LOSE)
        self.assertEqual(settle(subs, 3475, 4822, tg="Substitutions"), S.OPEN)        # last: either
        # 1:1 after 90 minutes, home won extra time 1:0 and went through
        second = {"score": "2:1 (1:0,0:1,1:0)"}
        self.assertEqual(settle(second, 10551, 14105), S.LOSE)
        self.assertEqual(settle(second, 10556, 14125), S.WIN)          # didn't win in 90', went through
        self.assertEqual(settle(second, 10553, 14115), S.WIN)          # away didn't win in 90' and went out
        self.assertEqual(settle(second, 10553, 14116), S.LOSE)

    def test_goal_intervals_and_first_goal(self):
        two_two = {"score": "2:2 (2:0,0:2)"}                 # home, home, away, away
        self.assertEqual(settle(CITY, 9936, 12162, 1.003), S.WIN)      # goals 1-3: all City's
        self.assertEqual(settle(two_two, 9936, 12162, 1.003), S.WIN)   # home 2 of goals 1-3
        self.assertEqual(settle(two_two, 9936, 12163, 2.004), S.WIN)   # away 2 of goals 2-4
        self.assertEqual(settle(two_two, 9126, 9304, 1.004), S.WIN)    # goals 1-4 shared
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 9936, 12164, 1.003), S.WIN)  # not 3 goals
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 9126, 9306, 1.004), S.WIN)
        self.assertEqual(settle({"score": "2:1 (2:1,0:0)"}, 9936, 12162, 1.003), S.WIN)   # any order
        self.assertEqual(settle({"score": "2:2 (1:1,1:1)"}, 9936, 12162, 1.003), S.OPEN)  # 3rd goal: either
        self.assertEqual(settle(CITY, 33, 1858), S.WIN)
        self.assertEqual(settle(CITY, 33, 1882, 1.045), S.WIN)         # first goal in minutes 1-45
        self.assertEqual(settle(CITY, 33, 1882, 1.015), S.OPEN)
        self.assertEqual(settle({"score": "0:1 (0:0,0:1)"}, 33, 1884, 46), S.WIN)
        self.assertEqual(settle({"score": "0:0 (0:0,0:0)"}, 33, 1883, 1.015), S.WIN)
        self.assertEqual(settle(CITY, 10036, 2533, 1.01), S.OPEN)      # City from 1:00 to 10:59
        self.assertEqual(settle(CITY, 10036, 2536, 1.01), S.WIN)       # Bradford didn't score
        self.assertEqual(settle(CITY, 2280, 2537), S.WIN)              # City win, Bradford no goal
        self.assertEqual(settle({"score": "1:2 (1:0,0:2)"}, 681, 1376), S.WIN)  # lead changed hands
        self.assertEqual(settle(CITY, 371, 1327, 2.5), S.WIN)          # highest half: 3 goals
        self.assertEqual(settle(CITY, 371, 1327, 3), S.VOID)
        self.assertEqual(settle(CITY, 176, 989, 2), S.WIN)             # 2nd half scored more
        self.assertEqual(settle(CITY, 176, 990), S.LOSE)

    def test_yellow_cards(self):
        item = {"score": "1:0 (1:0,0:0)", "subGame": [{"title": "Yellow Cards", "score": "0:2 (0:0,0:2)"}]}
        yc = "Yellow Cards"
        self.assertEqual(settle(item, 832, 1694, 1, tg=yc), S.WIN)      # first card: away's
        self.assertEqual(settle(item, 832, 1693, 1, tg=yc), S.LOSE)
        self.assertEqual(settle(item, 832, 1695, 3, tg=yc), S.WIN)      # no 3rd card
        self.assertEqual(settle(item, 832, 1697, tg=yc), S.WIN)         # last card: away's
        self.assertEqual(settle(item, 9400, 10177, 1.035, tg=yc), S.LOSE)  # 1st card after the break
        self.assertEqual(settle(CITY, 9400, 10178, 1.035, tg=yc), S.WIN)   # no card at all
        self.assertEqual(settle(CITY, 832, 6001, tg=yc), S.WIN)


# 2:1 with the match events: Mateta (home) at 23', Mbeumo (away) at 50', then an own goal
# by Maguire (away) for home at 88'
EVENTS = {
    "goals": [{"team": 0, "half": 0, "minute": 23, "added": 0, "player": "Jean-Philippe Mateta", "own": False,
               "assists": ["Dario Osorio"]},
              {"team": 1, "half": 1, "minute": 50, "added": 0, "player": "Bryan Mbeumo", "own": False,
               "assists": []},
              {"team": 0, "half": 1, "minute": 88, "added": 0, "player": "Harry Maguire", "own": True,
               "assists": []}],
    "cards": [{"team": 0, "half": 0, "minute": 14, "player": "Yeremy Jesus Pino Santos", "red": False},
              {"team": 1, "half": 1, "minute": 61, "player": "Bryan Mbeumo", "red": False}],
    "squads": {0: {"started": ["Jean-Philippe Mateta", "Dario Osorio", "Yeremy Jesus Pino Santos"],
                   "came on": ["Edward Nketiah"], "bench": ["Dean Henderson"]},
               1: {"started": ["Bryan Mbeumo", "Harry Maguire"], "came on": ["Marcus Rashford"],
                   "bench": ["Karl Darlow"]}},
    # Nketiah came on for Osorio at 60', Rashford for Mbeumo at 75'
    "subs": [{"team": 0, "half": 1, "minute": 60, "added": 0, "on": "Edward Nketiah", "off": "Dario Osorio"},
             {"team": 1, "half": 1, "minute": 75, "added": 0, "on": "Marcus Rashford", "off": "Bryan Mbeumo"}],
    "red_cards": [0, 0]}
WITH_EVENTS = {"score": "2:1 (1:0,1:1)", "subGame": [{"title": "Yellow Cards", "score": "1:1 (1:0,0:1)"}]}


def with_events(g, t, p=0, name=None, team=None, tg="Players' stats", group=None):
    r = S.Result(WITH_EVENTS, events=EVENTS)
    period, why = r.period_for("", tg)
    x = S.Context(period, r.match, r.stats, r, {"G": g, "E": [], **(group or {})})
    x.why_no_period = why
    x.pl = {"N": name, "T": team} if name else None
    return S.settle_outcome(g, t, p, x)[0]


class MatchEvents(unittest.TestCase):
    def test_scorers(self):
        self.assertEqual(with_events(117, 833, name="Jean-Philippe Mateta", team=1), S.WIN)   # first goal
        self.assertEqual(with_events(117, 833, name="Yeremy Pino", team=1), S.LOSE)
        self.assertEqual(with_events(118, 834, name="Jean-Philippe Mateta", team=1), S.OPEN)  # last: own goal
        self.assertEqual(with_events(1156, 855, name="J. Mateta", team=1), S.LOSE)            # one goal
        self.assertEqual(with_events(737, 1444, 0.5, name="Jean-Philippe Mateta", team=1), S.WIN)
        self.assertEqual(with_events(737, 1444, 1, name="Jean-Philippe Mateta", team=1), S.VOID)
        self.assertEqual(with_events(2466, 2869, name="Jean-Philippe Mateta", team=1), S.LOSE)  # both halves
        self.assertEqual(with_events(2487, 2267, 0.03, name="Jean-Philippe Mateta", team=1), S.WIN)  # to 30:00
        self.assertEqual(with_events(765, 1505, 2.001, name="Jean-Philippe Mateta", team=1), S.WIN)  # and 2-1
        self.assertEqual(with_events(3287, 4531, name="Jean-Philippe Mateta", team=1), S.WIN)  # + W1 + BTTS
        self.assertEqual(with_events(160, 967), S.LOSE)                                       # nobody twice
        self.assertEqual(with_events(160, 968), S.WIN)
        self.assertEqual(with_events(2732, 3545, name="Dario Osorio", team=1), S.WIN)          # an assist
        self.assertEqual(with_events(2732, 3546, name="Bryan Mbeumo", team=2), S.WIN)          # no assist

    def test_who_played(self):
        self.assertEqual(with_events(119, 5869, name="Dean Henderson", team=1), S.VOID)        # never came on
        self.assertEqual(with_events(119, 5870, name="Dean Henderson", team=1), S.VOID)
        self.assertEqual(with_events(3357, 4650, 1.5, name="Karl Darlow", team=2), S.VOID)     # shots, benched
        self.assertEqual(with_events(3357, 4650, 1.5, name="Bryan Mbeumo", team=2), S.OPEN)    # shots: no figures
        # a substitute: "At Any Time" stands; "To Score A Goal", first goal, over/under and
        # "Including substitutes" stand only for the starting 11 (rules 24-27, 81)
        self.assertEqual(with_events(119, 5869, name="Edward Nketiah", team=1), S.LOSE)
        self.assertEqual(with_events(119, 832, name="Edward Nketiah", team=1), S.VOID)
        self.assertEqual(with_events(117, 833, name="Marcus Rashford", team=2), S.VOID)
        self.assertEqual(with_events(737, 1445, 0.5, name="Marcus Rashford", team=2), S.VOID)
        self.assertEqual(with_events(11142, 15619, name="Edward Nketiah", team=1), S.VOID)
        self.assertEqual(with_events(2732, 3546, name="Edward Nketiah", team=1), S.WIN)       # no assist
        self.assertEqual(with_events(119, 5869, name="Somebody Else", team=1), S.OPEN)         # not in the lineups

    def test_cards_and_minutes(self):
        self.assertEqual(with_events(3201, 4365, 0.5, name="Yeremy Pino", team=1), S.WIN)      # booked
        self.assertEqual(with_events(3349, 4640, name="Yeremy Pino", team=1), S.WIN)           # first card
        self.assertEqual(with_events(6887, 5457, name="Bryan Mbeumo", team=2), S.LOSE)         # not sent off
        self.assertEqual(with_events(6887, 10116), S.WIN)                                      # no sending off
        self.assertEqual(with_events(73, 654, tg=""), S.LOSE)          # first goal by 15': it came at 23'
        self.assertEqual(with_events(20, 389, 3, tg=""), S.LOSE)       # 3rd goal: home's own goal
        self.assertEqual(with_events(9400, 10177, 1.035, tg="Yellow Cards"), S.WIN)  # 1st card by 35'
        with self.assertRaises(ValueError):                                          # don't add up
            S.Result({"score": "1:1 (1:0,0:1)"}, events=EVENTS)

    def test_match_markets_from_events(self):
        self.assertEqual(with_events(61, 576, tg=""), S.WIN)            # an own goal
        self.assertEqual(with_events(61, 577, tg=""), S.LOSE)
        self.assertEqual(with_events(158, 965, tg=""), S.LOSE)          # no substitute scored
        self.assertEqual(with_events(800, 1553, tg=""), S.WIN)          # no injury-time goal
        self.assertEqual(with_events(10103, 520, tg=""), S.LOSE)        # nobody sent off
        self.assertEqual(with_events(10099, 10392, tg=""), S.LOSE)      # sending off and no penalty
        self.assertEqual(with_events(10101, 10396, tg=""), S.OPEN)      # penalty or sending off: penalties
        self.assertEqual(with_events(104, 822, 3, tg=""), S.WIN)        # goal 3: an own goal
        self.assertEqual(with_events(104, 819, 3, tg=""), S.LOSE)       # ... so not a header
        self.assertEqual(with_events(104, 819, 1, tg=""), S.OPEN)
        self.assertEqual(with_events(2468, 2870, name="Jean-Philippe Mateta", team=1, tg=""), S.WIN)
        self.assertEqual(with_events(8029, 7073, name="Jean-Philippe Mateta", team=1, tg=""), S.OPEN)  # own goal
        self.assertEqual(with_events(8031, 7074, name="Bryan Mbeumo", team=2, tg=""), S.WIN)
        self.assertEqual(settle({"score": "1:0 (1:0,0:0)"}, 10103, 520), S.OPEN)   # no events: unknown

    def test_durations_from_goal_minutes(self):
        # Whole minutes of a 90-minute match (rule 77): goals in minutes 23, 50 and 88 leave
        # 22 level, 26 home ahead (24th-49th), 37 level and 2 home ahead: home leads 28,
        # level 59
        self.assertEqual(S.gaps([12, 16]), [11, 3, 74])                    # the rule's 11:01 and 15:59
        self.assertEqual(S.gaps([90]), [89, 0])                            # a goal in added time
        self.assertEqual(with_events(10041, 1029, 18.5, tg=""), S.WIN)    # home leads over 18.5
        self.assertEqual(with_events(10041, 1030, 18.5, tg=""), S.LOSE)
        self.assertEqual(with_events(10041, 1029, 27.5, tg=""), S.WIN)
        self.assertEqual(with_events(10041, 1029, 28.5, tg=""), S.LOSE)
        self.assertEqual(with_events(10042, 1032, 0.5, tg=""), S.WIN)     # away never leads
        self.assertEqual(with_events(10043, 1033, 58.5, tg=""), S.WIN)    # level over 58.5
        self.assertEqual(with_events(10043, 1034, 59.5, tg=""), S.WIN)
        # home's spells without a goal: 22, 64 (23-88), 2; away's 49, 40
        self.assertEqual(with_events(10204, 13109, 63.5, tg=""), S.LOSE)
        self.assertEqual(with_events(10204, 13110, 63.5, tg=""), S.WIN)
        self.assertEqual(with_events(10204, 13109, 64.5, tg=""), S.WIN)
        self.assertEqual(with_events(10204, 13111, 2.5, tg=""), S.WIN)    # shortest: 2
        self.assertEqual(with_events(10204, 13113, 49.5, tg=""), S.WIN)
        self.assertEqual(with_events(10204, 13113, 48.5, tg=""), S.LOSE)
        self.assertEqual(with_events(10204, 13115, 39.5, tg=""), S.LOSE)  # away's shortest: 40
        self.assertEqual(settle(WITH_EVENTS, 10041, 1029, 18.5), S.OPEN)  # no events: no minutes

    def test_card_and_goal_markets_from_events(self):
        yc = "Yellow Cards"
        self.assertEqual(with_events(918, 1895, 1.033, tg=yc), S.WIN)     # first card 14', in 1-33
        self.assertEqual(with_events(918, 1897, 83.09, tg=yc), S.LOSE)    # last card 61', not in 83-90
        self.assertEqual(with_events(918, 1898, 83.09, tg=yc), S.WIN)
        self.assertEqual(with_events(918, 2204, 60.07, tg=yc), S.WIN)     # a card in 60-70
        self.assertEqual(settle(WITH_EVENTS, 918, 1895, 1.033, tg=yc), S.OPEN)  # no card minutes
        self.assertEqual(with_events(7809, 6758, 1, tg=yc), S.WIN)        # first card: home
        self.assertEqual(with_events(7809, 6758, 2, tg=yc), S.LOSE)       # second: away
        self.assertEqual(with_events(9198, 9594, 2, tg=""), S.LOSE)       # nobody scored twice
        self.assertEqual(with_events(10035, 7382, 88, tg=""), S.WIN)      # last goal in minute 88
        self.assertEqual(with_events(10104, 10314, 0.5, tg=""), S.LOSE)   # no sending off
        self.assertEqual(with_events(10104, 10315, 0.5, tg=""), S.WIN)

    def test_first_five_minutes(self):
        self.assertEqual(with_events(2382, 2745, tg="First To Happen"), S.LOSE)   # first card at 14'
        self.assertEqual(with_events(2382, 2746, tg="First To Happen"), S.WIN)
        self.assertEqual(with_events(2382, 2741, tg="First To Happen"), S.LOSE)   # first goal at 23'
        self.assertEqual(with_events(2382, 2747, tg="First To Happen"), S.OPEN)   # penalties aren't marked
        self.assertEqual(settle(WITH_EVENTS, 2382, 2745, tg="First To Happen"), S.OPEN)

    def test_players_without_a_team_and_pairs(self):
        self.assertEqual(with_events(11142, 15619, name="Bryan Mbeumo"), S.WIN)          # found in the away squad
        self.assertEqual(with_events(9224, 9686, name="Yeremy Pino/Bryan Mbeumo"), S.WIN)  # either scores
        self.assertEqual(with_events(9224, 9687, name="Yeremy Pino/Dario Osorio"), S.WIN)
        self.assertEqual(with_events(11558, 16617, name="Bryan Mbeumo/J. Mateta"), S.WIN)  # first goal
        self.assertEqual(with_events(11116, 16614, name="Yeremy Pino/Dario Osorio"), S.WIN)  # an assist
        self.assertEqual(with_events(11557, 16616, name="Yeremy Pino/Harry Maguire"), S.LOSE)
        self.assertEqual(with_events(9224, 9686, name="Yeremy Pino/Karl Darlow"), S.OPEN)  # one didn't play
        self.assertEqual(with_events(9224, 9686, name="Dean Henderson/Karl Darlow"), S.VOID)



class Specials(unittest.TestCase):
    """football_feed finds a multi-match special's matches (no network: results are given)."""

    def setUp(self):
        import football_feed as ff
        self.ff = ff
        day = 1793232000                                       # 2026-10-28 00:00 UTC
        self.items = [{"id": i, "champId": 119237, "opp1": h, "opp2": a, "opp1Ids": [i * 10], "opp2Ids": [i * 10 + 1],
                       "dateStart": day + t, "score": sc, "status": ""}
                      for i, (h, a, t, sc) in enumerate([
                          ("Manchester City", "Brighton", 70200, "3:2 (1:1,1:1,0:0,1:0)"),
                          ("Fulham", "Crystal Palace", 70200, "0:1 (0:1,0:0)"),
                          ("Sunderland", "Brentford", 71100, "3:2 (3:1,0:1)"),
                          ("Bournemouth", "Aston Villa", 71100, "3:0 (1:0,2:0)"),
                          ("Liverpool", "Chelsea", 72000, "2:1 (1:1,0:0,0:0,1:0)")], 1)]
        self.special = {"id": 99, "champId": 119237, "opp1": "Home", "opp2": "Away", "opp1Ids": [142205],
                        "opp2Ids": [142207], "dateStart": day + 70200, "score": "9:6(6:4,3:2)", "dopInfo": "5 Matches"}
        everything = self.items + [self.special]
        self.saved = ff.results, ff.leagues
        ff.results = lambda li, lo, hi: [it for it in everything if it["champId"] == li and lo <= it["dateStart"] < hi]
        ff.leagues = lambda: [{"L": "England. League Cup", "LI": 119237}]
        self.game = {"LI": 119237, "L": "England. League Cup", "S": day + 70200, "O1": "Home", "O2": "Away",
                     "O1I": 142205, "O2I": 142207}

    def tearDown(self):
        self.ff.results, self.ff.leagues = self.saved

    def check(self, game):
        item, why = self.ff.find_result(game, {})
        self.assertEqual(item["id"], 99, why)
        members, why = self.ff.special_members(game, item, {})
        self.assertEqual(sorted(m["id"] for m in members or []), [1, 2, 3, 4, 5], why)
        result = S.Result(dict(item, members=members))
        self.assertEqual(sorted(result.member_scores()), [(0, 1), (1, 1), (2, 2), (3, 0), (3, 2)])

    def test_count_wordings(self):
        for text in ("5 Matches", "4 Matches, GMT 20:00", "15th Tour, 10 matches"):
            self.assertTrue(self.ff.SPECIAL.search(text), text)
        self.assertTrue(self.ff.combined(self.special))
        self.assertFalse(self.ff.combined(self.items[0]))

    def test_first_matches_from_the_kickoff(self):
        self.check(self.game)

    def test_listed_matches(self):
        std = [{"O1": it["opp1"], "O2": it["opp2"], "O1I": it["opp1Ids"][0], "O2I": it["opp2Ids"][0],
                "O1D": it["dateStart"]} for it in self.items]
        self.check(dict(self.game, STD=std))

    def test_statistics_round(self):
        self.ff.leagues = lambda: [{"L": "England. League Cup", "LI": 119237}]
        game = dict(self.game, L="England. League Cup. Statistics Round", LI=5)
        self.special.update(champId=5)
        self.check(game)


def goal(team, half, minute, player, own=False, assists=(), added=0):
    return {"team": team, "half": half, "minute": minute, "added": added, "player": player, "own": own,
            "assists": list(assists)}


def sub(team, minute, on, off):
    return {"team": team, "half": 0 if minute <= 45 else 1, "minute": minute, "added": 0, "on": on, "off": off}


# 3:1. Gakpo 20' (home), Away Striker 50', Ekitike 55' (assist Gakpo), Isak 80' (assist Salah);
# Isak came on for Gakpo at 70', Away Sub for Away Striker at 85'
ROUND = {
    "goals": [goal(0, 0, 20, "Cody Gakpo"), goal(1, 1, 50, "Away Striker"),
              goal(0, 1, 55, "Hugo Ekitike", assists=["Cody Gakpo"]),
              goal(0, 1, 80, "Alexander Isak", assists=["Mohamed Salah"])],
    "cards": [],
    "squads": {0: {"started": ["Cody Gakpo", "Hugo Ekitike", "Mohamed Salah"], "came on": ["Alexander Isak"],
                   "bench": ["Federico Chiesa"]},
               1: {"started": ["Away Striker", "Away Defender"], "came on": ["Away Sub"], "bench": []}},
    "subs": [sub(0, 70, "Alexander Isak", "Cody Gakpo"), sub(1, 85, "Away Sub", "Away Striker")],
    "red_cards": [0, 0]}


def on_events(events, score, g, t, p=0, name=None, team=None, tg="Players' stats", group=None):
    r = S.Result({"score": score}, events=events)
    period, why = r.period_for("", tg)
    x = S.Context(period, r.match, r.stats, r, {"G": g, "E": [], **(group or {})})
    x.why_no_period = why
    x.pl = {"N": name, "T": team} if name else None
    return S.settle_outcome(g, t, p, x)[0]


class SiteRules(unittest.TestCase):
    """The site's football rules (section 8.26 of its rules PDF)."""

    def round(self, g, t, p=0, name=None, team=None, tg="Players' stats"):
        return on_events(ROUND, "3:1 (1:0,2:1)", g, t, p, name, team, tg)

    def test_including_substitutes_counts_the_replacements(self):       # rule 81
        self.assertEqual(self.round(11142, 15619, name="Cody Gakpo", team=1), S.WIN)
        self.assertEqual(self.round(11142, 15619, name="Mohamed Salah", team=1), S.LOSE)
        self.assertEqual(self.round(11142, 15619, name="Alexander Isak", team=1), S.VOID)  # didn't start
        self.assertEqual(self.round(11567, 16648, name="Cody Gakpo", team=1), S.WIN)       # Isak's last goal
        self.assertEqual(self.round(11566, 16646, name="Hugo Ekitike", team=1), S.LOSE)
        self.assertEqual(self.round(11568, 16650, 0.5, name="Cody Gakpo", team=1), S.WIN)
        self.assertEqual(self.round(11568, 16650, 1.5, name="Cody Gakpo", team=1), S.OPEN)  # 1 + 1: adds up?
        self.assertEqual(self.round(11143, 15621, name="Mohamed Salah", team=1), S.WIN)
        self.assertEqual(self.round(11144, 15623, name="Away Defender", team=2), S.LOSE)
        self.assertEqual(self.round(11570, 16656, name="Mohamed Salah", team=1), S.LOSE)  # no goal at all
        self.assertEqual(self.round(119, 5869, name="Cody Gakpo", team=1), S.WIN)        # his own goal
        self.assertEqual(self.round(119, 5869, name="Alexander Isak", team=1), S.WIN)    # substitutes stand
        self.assertEqual(self.round(119, 832, name="Alexander Isak", team=1), S.VOID)    # starting 11 only

    def test_first_goal_and_score(self):                                   # rule 42
        self.assertEqual(self.round(765, 1505, 3.001, name="Cody Gakpo", team=1), S.WIN)
        self.assertEqual(self.round(765, 1505, 3.001, name="Hugo Ekitike", team=1), S.LOSE)
        self.assertEqual(self.round(765, 1505, 3.001, name="Alexander Isak", team=1), S.VOID)  # on at 70'
        self.assertEqual(self.round(3269, 4513, name="Cody Gakpo", team=1), S.WIN)       # and home wins
        own = {"goals": [goal(0, 0, 10, "Away Defender", own=True), goal(1, 1, 60, "Away Striker")],
               "cards": [], "squads": ROUND["squads"], "subs": [], "red_cards": [0, 0]}
        self.assertEqual(on_events(own, "1:1 (1:0,0:1)", 765, 1505, 1.001, "Away Defender", 2), S.VOID)
        self.assertEqual(on_events(own, "1:1 (1:0,0:1)", 765, 1505, 1.001, "Away Striker", 2), S.LOSE)

    def test_other_player_markets(self):
        self.assertEqual(self.round(3241, 4469, name="Cody Gakpo", team=1), S.WIN)        # 1st half
        self.assertEqual(self.round(3241, 4469, name="Hugo Ekitike", team=1), S.LOSE)
        self.assertEqual(self.round(3243, 4472, name="Hugo Ekitike", team=1), S.WIN)      # 2nd half
        self.assertEqual(self.round(8579, 8149, name="Cody Gakpo", team=1), S.WIN)        # scores and assists
        self.assertEqual(self.round(10069, 12792, name="Mohamed Salah", team=1), S.WIN)   # scores or assists
        self.assertEqual(self.round(3249, 4480, name="Away Striker", team=2), S.LOSE)     # 1 v home's 3
        self.assertEqual(self.round(3249, 4480, name="Away Sub", team=2), S.VOID)         # starting 11 only
        self.assertEqual(self.round(7041, 5677, 0.5, name="Mohamed Salah", team=1), S.WIN)
        self.assertEqual(self.round(3201, 16680, 1.5, name="Cody Gakpo", team=1), S.WIN)  # goal + assist
        self.assertEqual(self.round(3091, 1428, name="Hugo Ekitike", team=1), S.WIN)      # scores, home wins
        self.assertEqual(self.round(3097, 3544, name="Away Striker", team=2), S.WIN)      # away lost: No wins

    def test_goal_before_substitution(self):
        self.assertEqual(self.round(881, 1023, tg="First To Happen"), S.WIN)     # 20' before 70'
        self.assertEqual(self.round(881, 1024, tg="First To Happen"), S.LOSE)
        self.assertEqual(self.round(881, 1012, tg="First To Happen"), S.OPEN)    # throw-ins: no figures
        changes = {"score": "0:0 (0:0,0:0)", "subGame": [{"title": "Substitutions", "score": "3:2 (0:0,3:2)"}]}
        self.assertEqual(settle(changes, 881, 1024, tg="First To Happen"), S.WIN)  # no goal: a change first

    def test_brace_and_hat_trick_are_exact(self):                          # rule 29
        hat = {"goals": [goal(0, 0, 10, "Hugo Ekitike"), goal(0, 0, 30, "Hugo Ekitike"),
                         goal(0, 1, 70, "Hugo Ekitike")],
               "cards": [], "squads": ROUND["squads"], "subs": [], "red_cards": [0, 0]}
        on = lambda g, t, name=None: on_events(hat, "3:0 (2:0,1:0)", g, t, 0, name, 1 if name else None)  # noqa
        self.assertEqual(on(160, 967), S.LOSE)                   # a hat-trick isn't a brace
        self.assertEqual(on(160, 968), S.WIN)
        self.assertEqual(on(162, 969), S.WIN)
        self.assertEqual(on(1156, 855, "Hugo Ekitike"), S.LOSE)
        self.assertEqual(on(1158, 856, "Hugo Ekitike"), S.WIN)

    def test_added_time_on_the_clock(self):                                # rule 21
        late = {"goals": [goal(0, 0, 45, "Hugo Ekitike", added=2)], "cards": [], "squads": ROUND["squads"],
                "subs": [], "red_cards": [0, 0]}
        on_time = {**late, "goals": [goal(0, 0, 45, "Hugo Ekitike")]}
        self.assertEqual(on_events(late, "1:0 (1:0,0:0)", 9380, 13538, 50.4044, tg=""), S.LOSE)   # 40:00-44:59
        self.assertEqual(on_events(on_time, "1:0 (1:0,0:0)", 9380, 13538, 50.4044, tg=""), S.WIN)
        self.assertEqual(on_events(late, "1:0 (1:0,0:0)", 9380, 13538, 50.4559, tg=""), S.WIN)    # 45:00-59:59
        self.assertEqual(on_events(late, "1:0 (1:0,0:0)", 10036, 2533, 40.044, tg=""), S.LOSE)
        self.assertEqual(on_events(late, "1:0 (1:0,0:0)", 887, 2949, 31.045, tg=""), S.WIN)      # 31-45 minute
        self.assertEqual(settle({"score": "1:0 (1:0,0:0)"}, 9380, 13538, 50.0044), S.OPEN)        # 0:00-44:59
        self.assertEqual(settle({"score": "0:1 (0:0,0:1)"}, 9380, 13538, 50.0044), S.LOSE)

    def test_players_outside_the_squad_are_void(self):
        names = ["Alan Archer", "Ben Baker", "Carl Cooper", "Dan Draper", "Eli Fisher", "Finn Fowler",
                 "Gus Glover", "Hal Hunter", "Ian Ingram", "Jon Joiner"]
        squads = {0: {"started": names + ["Keeper One"], "came on": ["Home Sub"], "bench": ["Home Bench"],
                      "goalkeepers": ["Keeper One"]},
                  1: {"started": ["Away Striker"], "came on": [], "bench": []}}
        events = {"goals": [], "cards": [], "squads": squads, "subs": [], "red_cards": [0, 0]}
        ev = S.Events(events)
        ev.listed[0] = set(names) | {"Home Sub", "Not Travelling"}
        self.assertTrue(ev.absent(0, "Not Travelling"))           # every outfield player is someone else
        self.assertFalse(ev.absent(0, "K. One"))                  # may be the goalkeeper, spelled differently
        self.assertFalse(ev.absent(1, "Not Travelling"))          # an incomplete squad tells nothing
        ev2 = S.Events(events)
        ev2.listed[0] = set(names[:9]) | {"Home Sub", "Not Travelling"}
        self.assertFalse(ev2.absent(0, "Not Travelling"))         # Jon Joiner may be him


if __name__ == "__main__":
    unittest.main()
