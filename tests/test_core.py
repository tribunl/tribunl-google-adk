"""Core contract tests: finality, releasable, idempotency, budget,
key config. Mock client only, no network, no judge spend."""

from __future__ import annotations

import unittest

from tribunl_google_adk import (BudgetExceededError,
                               IdempotencyConflictError, TribunlAdapter)
from tests.fakes import NOW, FakeClient, PaymentRequired, make_verdict

BRIEF = "Write a cited market note."
WORK = "The note, with citations."


def adapter(client=None, **kwargs):
    kwargs.setdefault("now", lambda: NOW)
    return TribunlAdapter(client=client or FakeClient(), **kwargs)


class FinalityTests(unittest.TestCase):
    def test_final_signed_complete_releases(self):
        receipt = adapter().evaluate(BRIEF, WORK, 100, checklist="core")
        self.assertEqual(receipt["verdict"], "complete")
        self.assertEqual(receipt["decision"], "release")
        self.assertIs(receipt["releasable"], True)
        self.assertEqual(receipt["state"], "final")
        self.assertTrue(receipt["signed"])
        self.assertTrue(receipt["leaf"])
        self.assertTrue(receipt["signer"])

    def test_pending_finality_holds_then_releases_from_cache(self):
        clock = {"t": NOW}
        client = FakeClient(make_verdict(judged_at=NOW - 3600))
        a = TribunlAdapter(client=client, now=lambda: clock["t"])
        receipt = a.evaluate(BRIEF, WORK, 100, checklist="core")
        self.assertEqual(receipt["state"], "pending-finality")
        self.assertEqual(receipt["decision"], "hold")
        self.assertIs(receipt["releasable"], False)
        self.assertIsNotNone(receipt["appeal_deadline"])
        clock["t"] = NOW + 48 * 3600
        again = a.evaluate(BRIEF, WORK, 100, checklist="core")
        self.assertIs(again["releasable"], True)
        self.assertTrue(again["cached"])
        self.assertEqual(len(client.evaluate_calls), 1)

    def test_immediate_finality_is_config_opt_in(self):
        client = FakeClient(make_verdict(judged_at=NOW - 3600))
        receipt = adapter(client, finality="immediate").evaluate(
            BRIEF, WORK, 100, checklist="core")
        self.assertIs(receipt["releasable"], True)
        self.assertEqual(receipt["reason"], "immediate-finality")

    def test_appeal_waived_releases(self):
        client = FakeClient(make_verdict(judged_at=NOW - 3600))
        receipt = adapter(client, appeal_waived=True).evaluate(
            BRIEF, WORK, 100, checklist="core")
        self.assertIs(receipt["releasable"], True)

    def test_reject_holds_with_failed_checks(self):
        client = FakeClient(make_verdict(verdict="reject"))
        receipt = adapter(client).evaluate(BRIEF, WORK, 100,
                                           checklist="core")
        self.assertEqual(receipt["decision"], "hold")
        self.assertIs(receipt["releasable"], False)
        self.assertEqual(receipt["failed_checks"], ["claims-cited"])

    def test_unsigned_complete_holds(self):
        client = FakeClient(make_verdict(signer=None))
        receipt = adapter(client).evaluate(BRIEF, WORK, 100,
                                           checklist="core")
        self.assertEqual(receipt["reason"], "unsigned-verdict")
        self.assertIs(receipt["releasable"], False)

    def test_unknown_verdict_holds(self):
        client = FakeClient(make_verdict(verdict="maybe"))
        receipt = adapter(client).evaluate(BRIEF, WORK, 100,
                                           checklist="core")
        self.assertEqual(receipt["reason"], "unknown-verdict")
        self.assertIs(receipt["releasable"], False)

    def test_unknown_finality_holds(self):
        client = FakeClient(make_verdict(judged_at=None,
                                         appeal_deadline=None))
        receipt = adapter(client).evaluate(BRIEF, WORK, 100,
                                           checklist="core")
        self.assertEqual(receipt["reason"], "unknown-finality")
        self.assertIs(receipt["releasable"], False)

    def test_payment_required_is_hold_not_verdict(self):
        client = FakeClient(payment_required=True)
        receipt = adapter(client).evaluate(BRIEF, WORK, 100,
                                           checklist="core")
        self.assertEqual(receipt["status"], "payment_required")
        self.assertIsNone(receipt["verdict"])
        self.assertIs(receipt["releasable"], False)
        self.assertEqual(receipt["task_id"], "task-9")
        self.assertIn("resume polling", receipt["next_step"])

    def test_client_error_raises_from_evaluate(self):
        client = FakeClient(error=RuntimeError("bridge down"))
        with self.assertRaises(RuntimeError):
            adapter(client).evaluate(BRIEF, WORK, 100, checklist="core")


class BudgetIdempotencyKeyTests(unittest.TestCase):
    def test_identical_calls_judge_once(self):
        client = FakeClient()
        a = adapter(client)
        first = a.evaluate(BRIEF, WORK, 100, checklist="core")
        second = a.evaluate(BRIEF, WORK, 100, checklist="core")
        self.assertEqual(len(client.evaluate_calls), 1)
        self.assertFalse(first["cached"])
        self.assertTrue(second["cached"])
        self.assertEqual(a.verdicts_used, 1)
        self.assertTrue(first["idempotency_key"].startswith("adk-"))

    def test_config_key_reused_for_different_work_conflicts(self):
        client = FakeClient()
        a = adapter(client, idempotency_key="agreement-1")
        a.evaluate(BRIEF, WORK, 100, checklist="core")
        with self.assertRaises(IdempotencyConflictError):
            a.evaluate(BRIEF, "Different work.", 100, checklist="core")
        self.assertEqual(len(client.evaluate_calls), 1)

    def test_budget_cap_blocks_before_network(self):
        client = FakeClient()
        a = adapter(client, max_verdicts_per_run=1)
        a.evaluate(BRIEF, WORK, 100, checklist="core")
        with self.assertRaises(BudgetExceededError):
            a.evaluate(BRIEF, "Other work.", 100, checklist="core")
        self.assertEqual(len(client.evaluate_calls), 1)
        # Cache hits do not consume budget.
        a.evaluate(BRIEF, WORK, 100, checklist="core")

    def test_price_cap_blocks_b2b_estimate(self):
        client = FakeClient()
        a = adapter(client, max_price_usd=5)
        with self.assertRaises(BudgetExceededError):
            a.evaluate(BRIEF, WORK, 500, checklist="b2b")
        self.assertEqual(len(client.evaluate_calls), 0)

    def test_job_value_floor(self):
        with self.assertRaises(ValueError):
            adapter().evaluate(BRIEF, WORK, 10, checklist="core")

    def test_key_never_in_repr_or_receipt(self):
        a = adapter(api_key="secret-test-key")
        self.assertNotIn("secret-test-key", repr(a.config))
        receipt = a.evaluate(BRIEF, WORK, 100, checklist="core")
        self.assertNotIn("secret-test-key", str(receipt))

    def test_bad_finality_config_rejected(self):
        with self.assertRaises(ValueError):
            adapter(finality="whenever")


class FreeReadTests(unittest.TestCase):
    def test_precedent_carries_denominator(self):
        result = adapter().precedent_check(
            checklist="core", failure_type="claims-cited")
        self.assertEqual(result["denominator"]["matched"], 98)
        self.assertEqual(result["results"][0]["failed_checks"],
                         ["claims-cited"])
        self.assertIn("evidence", result["what_to_avoid"])

    def test_reputation_badge_urls(self):
        result = adapter().reputation("vault-007")
        self.assertTrue(result["badge_url"].endswith("/vault-007.svg"))
        self.assertEqual(result["badge_generator_url"],
                         "https://thetribunl.com/badge/")
        self.assertIn("not a score", result["note"])


if __name__ == "__main__":
    unittest.main()
