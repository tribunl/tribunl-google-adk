"""Fake Tribunl client and fake google.adk module tree.

No network, no judge spend, no framework install. The fake ADK
modules record how the adapter wires FunctionTools and the plugin,
so wiring is tested without the real SDK in this staging run.
"""

from __future__ import annotations

import types
from datetime import datetime, timezone
from types import SimpleNamespace

NOW = 1_800_000_000.0  # fixed clock, 2027-01-15T08:00:00Z


def iso(epoch):
    return datetime.fromtimestamp(
        epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_verdict(verdict="complete", judged_at="default",
                 signer="0xsigner", leaf="0x" + "ab" * 32,
                 appeal_deadline="derive"):
    """Verdict-like object shaped like tribunl.Verdict."""
    if judged_at == "default":
        judged_at = NOW - 49 * 3600  # final by default
    data = {"verdict": verdict, "leaf": leaf,
            "receiptUrl": "https://thetribunl.com/feed",
            "rubricVersion": "0.2", "priceChargedUsd": 2.0}
    if signer:
        data["tvfSigner"] = signer
    if appeal_deadline == "derive":
        if judged_at is not None:
            data["appealDeadline"] = iso(judged_at + 48 * 3600)
    elif appeal_deadline is not None:
        data["appealDeadline"] = appeal_deadline
    bundle = {"jobId": 7, "checks": [
        {"id": "claims-cited",
         "result": "pass" if verdict == "complete" else "fail"}]}
    if judged_at is not None:
        bundle["judgedAt"] = iso(judged_at)
    return SimpleNamespace(
        verdict=verdict, summary=f"Verdict: {verdict}.", data=data,
        leaf=leaf, job_id=7, task_id="task-1", rubric_version="0.2",
        receipt_url="https://thetribunl.com/feed",
        evidence_bundle=bundle)


class PaymentRequired:
    """Name matches tribunl.PaymentRequired for duck-typing."""

    def __init__(self):
        self.checkout_url = "https://checkout.example/pay"
        self.task_id = "task-9"
        self.price = "$2.00"


class FakeClient:
    def __init__(self, verdict_obj=None, error=None,
                 payment_required=False):
        self.verdict_obj = verdict_obj or make_verdict()
        self.error = error
        self.payment_required = payment_required
        self.evaluate_calls = []
        self.precedent_calls = []
        self.reputation_calls = []

    def precedent(self, **kwargs):
        self.precedent_calls.append(kwargs)
        return {
            "denominator": {"searched": 584, "matched": 98,
                            "complete": 0, "reject": 98},
            "results": [{
                "outcome": "reject", "rubric": "core",
                "checks": [{"id": "claims-cited", "result": "fail"}],
                "reason_excerpt": "Header claim had no citation.",
                "epoch": "2026-12-16",
                "citation": {"leaf": "0x" + "cd" * 32},
            }],
        }

    def evaluate(self, brief, deliverable, **kwargs):
        self.evaluate_calls.append((brief, deliverable, kwargs))
        if self.error is not None:
            raise self.error
        if self.payment_required:
            return PaymentRequired()
        return self.verdict_obj

    def reputation(self, agent_id, history=None):
        self.reputation_calls.append(agent_id)
        return {"agent": agent_id, "verdicts": 12, "complete": 10,
                "reject": 2}



def make_fake_adk():
    """Install a fake google.adk tree in sys.modules. Returns it.

    Shapes follow the documented ADK surface: FunctionTool(fn)
    keeps the callable and its name; BasePlugin takes name=... and
    hooks are async keyword-only. No real ADK install, no network.
    """
    import sys

    google = types.ModuleType("google")
    google.__path__ = []
    adk = types.ModuleType("google.adk")
    adk.__path__ = []
    tools_mod = types.ModuleType("google.adk.tools")
    plugins_pkg = types.ModuleType("google.adk.plugins")
    plugins_pkg.__path__ = []
    base_plugin_mod = types.ModuleType("google.adk.plugins.base_plugin")

    class FunctionTool:
        def __init__(self, fn, **kwargs):
            self.fn = fn
            self.name = fn.__name__
            self.description = fn.__doc__
            self.kwargs = kwargs

    class BasePlugin:
        def __init__(self, name=None):
            self.name = name

        async def before_tool_callback(self, *, tool, tool_args,
                                       tool_context):
            return None

    tools_mod.FunctionTool = FunctionTool
    base_plugin_mod.BasePlugin = BasePlugin
    plugins_pkg.BasePlugin = BasePlugin
    adk.tools = tools_mod
    adk.plugins = plugins_pkg
    google.adk = adk
    sys.modules.update({
        "google": google,
        "google.adk": adk,
        "google.adk.tools": tools_mod,
        "google.adk.plugins": plugins_pkg,
        "google.adk.plugins.base_plugin": base_plugin_mod,
    })
    return SimpleNamespace(FunctionTool=FunctionTool,
                           BasePlugin=BasePlugin)
