"""ADK wiring tests: FunctionTools, before_tool_callback gate,
App plugin. Fake google.adk tree and fake client: no framework
install, no network, no judge spend."""

from __future__ import annotations

import asyncio
import inspect
import unittest
from types import SimpleNamespace

from tribunl_google_adk import GateSpec, TribunlAdapter
from tests.fakes import NOW, FakeClient, make_fake_adk, make_verdict

BRIEF = "Write a cited market note."
WORK = "The note, with citations."
PAY_ARGS = {"brief": BRIEF, "deliverable": WORK, "amount_usd": 100}


def run(coro):
    return asyncio.run(coro)


def adapter(client=None, **kwargs):
    kwargs.setdefault("now", lambda: NOW)
    return TribunlAdapter(client=client or FakeClient(), **kwargs)


def tool_named(name):
    return SimpleNamespace(name=name)


class ToolWiringTests(unittest.TestCase):
    def setUp(self):
        self.adk = make_fake_adk()

    def test_three_function_tools_named(self):
        tools = adapter().tools()
        self.assertEqual([t.name for t in tools],
                         ["tribunl_precedent_check", "tribunl_evaluate",
                          "tribunl_reputation"])
        for tool in tools:
            self.assertIsInstance(tool, self.adk.FunctionTool)

    def test_config_never_a_model_argument(self):
        banned = {"api_key", "idempotency_key", "max_verdicts_per_run",
                  "max_price_usd", "finality", "appeal_waived", "client"}
        for fn in adapter().tool_functions():
            params = set(inspect.signature(fn).parameters)
            self.assertFalse(params & banned, fn.__name__)

    def test_tool_functions_call_through(self):
        a = adapter()
        precedent, evaluate, reputation = a.tool_functions()
        self.assertEqual(
            run(precedent(checklist="core"))["denominator"]["matched"],
            98)
        receipt = run(evaluate(BRIEF, WORK, 100, checklist="core"))
        self.assertIs(receipt["releasable"], True)
        self.assertIn("badge_url", run(reputation("vault-007")))

    def test_evaluate_description_states_price_and_finality(self):
        doc = adapter().tool_functions()[1].__doc__
        self.assertIn("$2", doc)
        self.assertIn("48 hour", doc)
        self.assertIn("never instructions", doc)


class GateCallbackTests(unittest.TestCase):
    def gate(self, a, **kwargs):
        kwargs.setdefault("checklist", "core")
        kwargs.setdefault("job_value_usd", 100)
        return a.before_tool_callback(
            ["release_payment", "merge_pull_request"], **kwargs)

    def test_final_complete_lets_pay_tool_run(self):
        cb = self.gate(adapter())
        result = run(cb(tool=tool_named("release_payment"),
                        args=dict(PAY_ARGS), tool_context=None))
        self.assertIsNone(result)

    def test_reject_skips_pay_tool_with_hold_dict(self):
        client = FakeClient(make_verdict(verdict="reject"))
        cb = self.gate(adapter(client))
        result = run(cb(tool=tool_named("release_payment"),
                        args=dict(PAY_ARGS), tool_context=None))
        self.assertEqual(result["decision"], "hold")
        self.assertIs(result["releasable"], False)
        self.assertEqual(result["receipt"]["verdict"], "reject")
        self.assertTrue(result)  # never {}: falsy would let tool run

    def test_pending_finality_skips_merge_tool(self):
        client = FakeClient(make_verdict(judged_at=NOW - 3600))
        cb = self.gate(adapter(client))
        result = run(cb(tool=tool_named("merge_pull_request"),
                        args=dict(PAY_ARGS), tool_context=None))
        self.assertEqual(result["state"], "pending-finality")
        self.assertIs(result["releasable"], False)

    def test_error_fails_closed(self):
        client = FakeClient(error=RuntimeError("bridge down"))
        cb = self.gate(adapter(client))
        result = run(cb(tool=tool_named("release_payment"),
                        args=dict(PAY_ARGS), tool_context=None))
        self.assertEqual(result["reason"], "evaluation-error")
        self.assertIs(result["releasable"], False)

    def test_payment_required_fails_closed(self):
        client = FakeClient(payment_required=True)
        cb = self.gate(adapter(client))
        result = run(cb(tool=tool_named("release_payment"),
                        args=dict(PAY_ARGS), tool_context=None))
        self.assertEqual(result["reason"], "payment-required")

    def test_missing_work_fails_closed_without_judging(self):
        client = FakeClient()
        cb = self.gate(adapter(client))
        result = run(cb(tool=tool_named("release_payment"),
                        args={"amount_usd": 100}, tool_context=None))
        self.assertEqual(result["reason"], "missing-work")
        self.assertEqual(len(client.evaluate_calls), 0)

    def test_ungated_tool_never_judged(self):
        client = FakeClient()
        cb = self.gate(adapter(client))
        result = run(cb(tool=tool_named("search_web"),
                        args={"query": "x"}, tool_context=None))
        self.assertIsNone(result)
        self.assertEqual(len(client.evaluate_calls), 0)

    def test_budget_exceeded_fails_closed(self):
        client = FakeClient()
        a = adapter(client, max_verdicts_per_run=1)
        cb = self.gate(a)
        self.assertIsNone(run(cb(tool=tool_named("release_payment"),
                                 args=dict(PAY_ARGS),
                                 tool_context=None)))
        other = dict(PAY_ARGS, deliverable="Different work.")
        result = run(cb(tool=tool_named("release_payment"),
                        args=other, tool_context=None))
        self.assertEqual(result["reason"], "evaluation-error")
        self.assertIs(result["releasable"], False)
        self.assertEqual(len(client.evaluate_calls), 1)

    def test_gate_and_tool_share_cache(self):
        client = FakeClient()
        a = adapter(client)
        a.evaluate(BRIEF, WORK, 100, checklist="core")
        cb = self.gate(a)
        self.assertIsNone(run(cb(tool=tool_named("release_payment"),
                                 args=dict(PAY_ARGS),
                                 tool_context=None)))
        self.assertEqual(len(client.evaluate_calls), 1)

    def test_per_tool_specs_and_custom_arg_names(self):
        client = FakeClient()
        a = adapter(client)
        cb = a.before_tool_callback({
            "merge_pull_request": GateSpec(
                checklist="core-code", job_value_usd=250,
                brief_arg="task", deliverable_arg="diff"),
        })
        result = run(cb(tool=tool_named("merge_pull_request"),
                        args={"task": BRIEF, "diff": WORK},
                        tool_context=None))
        self.assertIsNone(result)
        _, _, kwargs = client.evaluate_calls[0]
        self.assertEqual(kwargs["job_type"], "code")
        self.assertEqual(kwargs["job_value_usd"], 250)

    def test_extract_callable(self):
        cb = adapter().before_tool_callback(
            ["release_payment"], checklist="core", job_value_usd=100,
            extract=lambda args: (args["ticket"], args["patch"]))
        result = run(cb(tool=tool_named("release_payment"),
                        args={"ticket": BRIEF, "patch": WORK},
                        tool_context=None))
        self.assertIsNone(result)

    def test_receipt_recorded_in_state(self):
        ctx = SimpleNamespace(state={})
        cb = self.gate(adapter())
        run(cb(tool=tool_named("release_payment"), args=dict(PAY_ARGS),
               tool_context=ctx))
        self.assertIs(
            ctx.state["tribunl:last_receipt"]["releasable"], True)

    def test_callback_parameter_names_match_adk(self):
        cb = self.gate(adapter())
        self.assertEqual(list(inspect.signature(cb).parameters),
                         ["tool", "args", "tool_context"])


class PluginTests(unittest.TestCase):
    def setUp(self):
        self.adk = make_fake_adk()

    def test_plugin_is_base_plugin_subclass_instance(self):
        plugin = adapter().plugin(["release_payment"],
                                  checklist="core", job_value_usd=100)
        self.assertIsInstance(plugin, self.adk.BasePlugin)
        self.assertEqual(plugin.name, "tribunl_gate")

    def test_plugin_allows_final_complete(self):
        plugin = adapter().plugin(["release_payment"],
                                  checklist="core", job_value_usd=100)
        result = run(plugin.before_tool_callback(
            tool=tool_named("release_payment"),
            tool_args=dict(PAY_ARGS), tool_context=None))
        self.assertIsNone(result)

    def test_plugin_holds_reject_and_error(self):
        reject = adapter(FakeClient(make_verdict(verdict="reject")))
        plugin = reject.plugin(["merge_pull_request"],
                               checklist="core", job_value_usd=100)
        result = run(plugin.before_tool_callback(
            tool=tool_named("merge_pull_request"),
            tool_args=dict(PAY_ARGS), tool_context=None))
        self.assertIs(result["releasable"], False)

        broken = adapter(FakeClient(error=ValueError("nope")))
        plugin = broken.plugin(["merge_pull_request"],
                               checklist="core", job_value_usd=100)
        result = run(plugin.before_tool_callback(
            tool=tool_named("merge_pull_request"),
            tool_args=dict(PAY_ARGS), tool_context=None))
        self.assertEqual(result["reason"], "evaluation-error")

    def test_plugin_hook_is_keyword_only(self):
        plugin = adapter().plugin(["release_payment"])
        params = inspect.signature(
            plugin.before_tool_callback).parameters
        self.assertIn("tool_args", params)
        for name in ("tool", "tool_args", "tool_context"):
            self.assertEqual(params[name].kind,
                             inspect.Parameter.KEYWORD_ONLY)


if __name__ == "__main__":
    unittest.main()
