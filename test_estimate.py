import unittest
from decimal import Decimal as D

from estimate import MODES, Plan, estimate


class PricingTests(unittest.TestCase):
    def test_base(self):
        _, minutes, total, unit = estimate(Plan())
        self.assertEqual(minutes, 4500)
        self.assertEqual(total, D("28013.45"))
        self.assertEqual(round(unit, 2), D("6.23"))

    def test_no_answer_still_charged(self):
        _, minutes, total, unit = estimate(Plan(attempts=100, people_pct=0, machines_pct=0))
        self.assertEqual((minutes, total, unit), (0, 2780, None))

    def test_machine_only(self):
        _, _, total, unit = estimate(Plan(attempts=1, fixed_rub=0, people_pct=0, machines_pct=100))
        self.assertEqual(total, D("1.3586"))
        self.assertIsNone(unit)

    def test_round_each_call_separately(self):
        costs, _, _, _ = estimate(Plan(attempts=2, people_pct=100, seconds=61,
                                       machines_pct=0, billing_step=60, minute_kopecks=165))
        self.assertEqual(costs["Связь с людьми"], D("6.60"))
        self.assertEqual(costs["Распознавание"], D("1.626"))

    def test_live_and_realtime(self):
        self.assertEqual(estimate(Plan(), MODES[1])[2], D("29586.65"))
        self.assertEqual(estimate(Plan(), MODES[2])[2], D("36990.80"))
        longer = Plan(voice_seconds=35, input_tokens=5000)
        self.assertEqual(estimate(longer, MODES[2])[2], D("40140.80"))

    def test_bad_inputs(self):
        for args in (dict(people_pct=91), dict(seconds=0), dict(fixed_rub=-1),
                     dict(billing_step=7), dict(attempts=0), dict(voice_seconds=61)):
            with self.assertRaises(ValueError):
                Plan(**args)
