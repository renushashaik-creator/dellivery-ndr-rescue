import unittest
from outcomes import summarize, terminal


class OutcomeTests(unittest.TestCase):
    def test_observed_cohort(self):
        sessions = [
            {"id": "a", "contacted_at": 60, "attempted_at": 0, "resolved": 180, "outcome": "reattempt"},
            {"id": "b", "contacted_at": 120, "resolved": 240, "outcome": "rto"},
            {"id": "c", "outcome": "address_update", "resolved": 300},
            {"id": "d", "contacted_at": 60, "resolved": 120, "outcome": "opt_out"},
        ]
        m = summarize(sessions, {"a": {"status": "DELIVERED"}, "b": {"status": "RTO_CONFIRMED"}})
        self.assertEqual(m["contacted"], 3)
        self.assertEqual(m["resolved"], 3)
        self.assertEqual(m["realized_rescues"], 1)
        self.assertEqual(m["rto_rate_pct"], 50)
        self.assertEqual(m["reattempt_success_pct"], 100)
        self.assertEqual(m["rescued_pct"], 25)

    def test_unknown_outcomes_are_not_successes(self):
        self.assertIsNone(terminal("REATTEMPT_SCHEDULED"))
        m = summarize([{"id": "a", "outcome": "reattempt", "resolved": 10}], {})
        self.assertIsNone(m["rto_rate_pct"])
        self.assertIsNone(m["reattempt_success_pct"])
