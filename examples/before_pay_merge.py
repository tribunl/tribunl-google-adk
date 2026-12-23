"""Before pay / before merge wiring for Google ADK (illustrative).

Not run in staging: it needs google-adk installed, a model, and a
TRIBUNL_API_KEY, and a real evaluate call is paid or trial. The
mock proof is examples/mock_demo.py and the test suite.

Two enforcement surfaces, pick one per app:

1. Agent callback: before_tool_callback on the LlmAgent that owns
   the pay and merge tools.
2. App plugin: plugins=[adapter.plugin([...])] on the App, gating
   every agent and sub-agent. Register it first.

Either way the gated tool body runs only on a final, signed,
complete verdict. On hold, ADK skips the tool and the model gets
the hold dict with the receipt. Your rail or repo code moves the
money or merges; Tribunl never holds funds and never signs payments.
"""

import os

from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.tools import FunctionTool

from tribunl_google_adk import GateSpec, TribunlAdapter

adapter = TribunlAdapter(
    api_key=os.environ["TRIBUNL_API_KEY"],
    max_verdicts_per_run=3,  # anti-loop brake, config not model input
    # finality="appeal-window" is the default: a signed complete
    # inside the 48 hour appeal window holds as pending-finality.
    # finality="immediate" is an explicit agreement-time opt-in.
)


def release_payment(brief: str, deliverable: str,
                    amount_usd: float) -> dict:
    """Release payment for delivered work. Your rail code here.

    Runs only after the Tribunl gate returns a final, signed,
    complete verdict for this brief and deliverable.
    """
    raise NotImplementedError("wire your payment rail here")


def merge_pull_request(brief: str, deliverable: str,
                       pr_number: int) -> dict:
    """Merge a pull request. Your repo code here.

    brief is the task, deliverable is the diff or its summary.
    Runs only on a final, signed, complete verdict.
    """
    raise NotImplementedError("wire your merge call here")


GATED = {
    "release_payment": GateSpec(checklist="core", job_value_usd=100),
    "merge_pull_request": GateSpec(checklist="core-code",
                                   job_value_usd=250),
}

# Surface 1: gate on the agent that owns the tools.
buyer_agent = LlmAgent(
    name="buyer",
    model="gemini-flash-latest",
    instruction=(
        "Check Tribunl Precedent before submitting work. Payment "
        "and merge tools are gated by an independent verdict; if a "
        "gate holds, read the receipt, fix the failed checks, and "
        "do not retry unchanged work."),
    tools=[
        *adapter.tools(),
        FunctionTool(release_payment),
        FunctionTool(merge_pull_request),
    ],
    before_tool_callback=adapter.before_tool_callback(GATED),
)

# Surface 2 (alternative, not in addition): gate the whole App.
app = App(
    name="buyer_app",
    root_agent=LlmAgent(
        name="buyer",
        model="gemini-flash-latest",
        tools=[*adapter.tools(), FunctionTool(release_payment),
               FunctionTool(merge_pull_request)],
    ),
    plugins=[adapter.plugin(GATED)],  # first plugin wins the gate
)
