"""Mock demo: no ADK install, no network, no judge spend.

Shows the three tools and the gate decision on a fake client.
Run from the staging root: python3 examples/mock_demo.py
"""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.fakes import NOW, FakeClient, make_verdict  # noqa: E402
from tribunl_google_adk import TribunlAdapter  # noqa: E402

BRIEF = "Write a cited market note."
WORK = "The note, with citations."


async def main():
    # Final signed complete: releasable, gate lets the pay tool run.
    adapter = TribunlAdapter(client=FakeClient(), now=lambda: NOW)
    precedent, evaluate, reputation = adapter.tool_functions()
    print("precedent denominator:",
          (await precedent(checklist="core",
                           failure_type="claims-cited"))["denominator"])
    receipt = await evaluate(BRIEF, WORK, 100, checklist="core")
    print("verdict:", receipt["verdict"], receipt["decision"],
          "releasable:", receipt["releasable"])
    print("badge:", (await reputation("vault-007"))["badge_url"])

    gate = adapter.before_tool_callback(
        ["release_payment"], checklist="core", job_value_usd=100)
    allowed = await gate(
        tool=SimpleNamespace(name="release_payment"),
        args={"brief": BRIEF, "deliverable": WORK, "amount_usd": 100},
        tool_context=None)
    print("gate on final complete:", "allow (None)" if allowed is None
          else allowed)

    # Signed complete inside the appeal window: pending, gate holds.
    pending = TribunlAdapter(
        client=FakeClient(make_verdict(judged_at=NOW - 3600)),
        now=lambda: NOW)
    gate = pending.before_tool_callback(
        ["release_payment"], checklist="core", job_value_usd=100)
    held = await gate(
        tool=SimpleNamespace(name="release_payment"),
        args={"brief": BRIEF, "deliverable": WORK, "amount_usd": 100},
        tool_context=None)
    print("gate on pending-finality:", held["decision"], held["state"],
          "releasable:", held["releasable"])


if __name__ == "__main__":
    asyncio.run(main())
