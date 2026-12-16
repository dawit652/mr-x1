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


def settle(item, g, t, p=0, pn="", tg="", group=None, goals=None):
    r = S.Result(item, goals)
    period, why = r.period_for(pn, tg)
    x = S.Context(period, r.match, r.stats, r, group or {"E": []})
    x.why_no_period = why
    return S.settle_outcome(g, t, p, x)[0]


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

    def test_result_and_both_score(self):
        self.assertEqual(settle({"score": "2:1 (1:0,1:1)"}, 880, 1855), S.WIN)
        self.assertEqual(settle({"score": "2:0 (1:0,1:0)"}, 880, 1855), S.LOSE)    # away didn't score
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 880, 1857), S.WIN)
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 880, 2348), S.LOSE)    # 1X & both score - No
        self.assertEqual(settle({"score": "0:0 (0:0,0:0)"}, 9, 178), S.WIN)        # Draw 0-0
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 9, 215), S.WIN)
        self.assertEqual(settle({"score": "1:1 (1:0,0:1)"}, 9, 2185), S.WIN)

    def test_first_goalscorer_position_needs_a_goalless_match(self):
        self.assertEqual(settle({"score": "0:0 (0:0,0:0)"}, 8103, 7177), S.LOSE)
        self.assertEqual(settle({"score": "0:0 (0:0,0:0)"}, 8103, 7178), S.WIN)
        self.assertEqual(settle(CITY, 8103, 7177), S.OPEN)


if __name__ == "__main__":
    unittest.main()
