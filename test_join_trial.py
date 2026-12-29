"""Loopback comparison harness tests. The CLI runs separately on the two builds."""
import unittest
from unittest.mock import call, patch

from checks import join_trial as trial


class JoinTrialTests(unittest.TestCase):
    def setUp(self):
        self.digest = "a" * 64
        self.plan = dict(Sum=self.digest, Received=0, Reused=trial.SIZE, Checkpoint=0,
                         Copies=[trial.SIZE - 16384, 16384], MapBytes=1180)

    def test_copy_damage_uses_distinct_aligned_pages(self):
        source = bytes(8 * 4096)
        for label, pages in (("complementary", [4, 5, 6, 7]),
                             ("shared", [3, 4, 5, 6]), ("identical", [0, 1, 2, 3])):
            data = trial.damaged(source, trial.DAMAGE[label])
            self.assertEqual([(i, x) for i, x in enumerate(data) if x],
                             [(4096 * p + 17, 1) for p in pages])
            self.assertEqual(trial.damaged(data, pages), source)

    def test_reject_impossible_or_unexpected_quote(self):
        trial.check_plan(self.plan, self.digest)
        for edit in [dict(Received=False), dict(Copies=[trial.SIZE, 1]),
                     dict(Copies=[trial.SIZE + 1, -1]), dict(Copies=[trial.SIZE]),
                     dict(Copies=[trial.SIZE, False]), dict(MapBytes=0), dict(MapBytes=1.0),
                     dict(Checkpoint=False), dict(Sum="0" * 64), dict(extra="unexpected")]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                trial.check_plan({**self.plan, **edit}, self.digest)

    def test_fresh_zero_cap_and_short_cap(self):
        for limit in (0, 4096):
            receipt = dict(Sum=self.digest, Received=limit, Reused=trial.SIZE-limit)
            plan = dict(self.plan, **receipt, Copies=[trial.SIZE-16384, 16384-limit])
            arguments = ("exe", "src", ["a", "b"], self.digest)
            expected = [call(*arguments)]
            replies = [plan]
            if limit:
                expected.append(call(*arguments, limit-1, refusal=True))
                replies.append(None)
            expected.append(call(*arguments, limit))
            replies.append((receipt, self.digest))
            with patch.object(trial, "invoke", side_effect=replies) as invoke, \
                    patch.object(trial, "sha", side_effect=["A", "B", "A", "B", self.digest]):
                result = trial.measure(*arguments)
            self.assertEqual(expected, invoke.call_args_list)
            self.assertEqual(result["limit"], limit)
            self.assertEqual(result["refused_cap"], limit-1 if limit else None)
            self.assertEqual(result["donors"], ["A", "B"])
            self.assertEqual(result["after"], result["donors"])

    def test_drop_drifted_results(self):
        receipt = dict(Sum=self.digest, Received=0, Reused=trial.SIZE)
        for actual, output, after in [(dict(receipt, Received=1), self.digest, "B"),
                                      (receipt, "unexpected", "B"),
                                      (receipt, self.digest, "changed")]:
            with patch.object(trial, "invoke", side_effect=[self.plan, (actual, output)]), \
                    patch.object(trial, "sha", side_effect=["A", "B", "A", after, self.digest]), \
                    self.assertRaises(ValueError):
                trial.measure("exe", "src", ["a", "b"], self.digest)


if __name__ == "__main__":
    unittest.main()
