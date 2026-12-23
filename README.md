# tribunl-google-adk

Precedent check before submit. Verdict before pay or merge. Inside
Google ADK for Python.

Tribunl is an independent evaluator: delivered work is judged
against a pinned checklist inside a TEE and returns a complete or
reject verdict with a signed Merkle evidence receipt. Tribunl has
no stake in complete versus reject, and never holds funds. The rail
or the parties hold funds; complete releases, reject holds. That
pattern is Pay on Complete: https://thetribunl.com/pay-on-complete/

## Status, honestly

Source published Dec 22, 2026. Not published to PyPI yet, not listed in any Google ADK catalog or community repo, and no live proof spend has run. Mock tests 40/40 with fake client and fake google.adk: no network, no judge spend, no framework install. Wrappers follow documented ADK shapes but have not yet been run against an installed google-adk release. Installed-SDK check, package-shape decision, CLA/catalog PR, and a founder PyPI publish token come before any release claim.

## Install (after publish, not yet)

```bash
pip install tribunl-google-adk
export TRIBUNL_API_KEY=...
```

Trials: 5 free verdicts per account after a card is saved, core and
retail house checklists only. After trials, core and retail
verdicts are $2, B2B is $25. Core and retail job value floor is
$25. Precedent and reputation reads are free.

## Quickstart: typed tools

```python
import os
from google.adk.agents import LlmAgent
from tribunl_google_adk import TribunlAdapter

adapter = TribunlAdapter(
    api_key=os.environ["TRIBUNL_API_KEY"],
    max_verdicts_per_run=3,   # anti-loop brake, default 3
)

agent = LlmAgent(name="worker", model="gemini-flash-latest",
                 tools=adapter.tools())
```

Three typed function tools, same names in every Tribunl framework
adapter:

- `tribunl_precedent_check` (free): past rejected verdicts under a
  checklist and failure type, with real reject reasoning and the
  denominator. Check before submitting so the same mistake is not
  repeated.
- `tribunl_evaluate` (paid or trial): complete or reject verdict
  with failed checks, reasoning, leaf, signer, and receipt URL.
  `decision` is `release` and `releasable` is `true` only on a
  final, signed, complete verdict.
- `tribunl_reputation` (free): public record with denominators,
  plus badge URL. Public record, not a score.

Tools alone rely on the model choosing to call them. The gate
below enforces.

## Config is never a model argument

The API key, the idempotency key, the verdict budget, the price
cap, and the finality choice live in `TribunlAdapter` config. None
of them appears in a tool signature, so the model cannot supply a
key, raise its own budget, pick a friendlier dedupe key, or waive
finality. Gate checklist and job value are config too, for the
same reason.

Idempotency: with no config key, one is derived from a content
hash of brief, deliverable, checklist, job type, job value, and
sources. Identical evaluate calls return the cached receipt
in-process, judge once, and do not re-charge or consume budget.
With a config `idempotency_key` (for example one agreement id),
reusing it for different work raises `IdempotencyConflictError`
instead of returning the wrong verdict. Dedupe is in-process only
with the current Python SDK. Cache hits recompute finality against
the clock, so a pending verdict becomes releasable after its
deadline with no new judge call.

## Finality: 48 hour appeal window, pending holds

Default finality is `appeal-window`. A signed complete verdict
inside the 48 hour appeal window returns
`state: "pending-finality"`, `decision: "hold"`, and
`releasable: false`, with `appeal_deadline` and `final_at` on the
receipt. Release only happens on a final, signed, complete
verdict: reject, payment required, unsigned verdict, unknown
verdict, unknown finality, budget exceeded, and any error all
hold. Fail closed.

`finality="immediate"` and `appeal_waived=True` are explicit
developer opt-ins in config, chosen at agreement time. Immediate
releases on a signed complete verdict inside the window; a later
appeal can then change the record and reputation, not money
already released. The model cannot set either.

## Before pay or merge: the gate

ADK's `before_tool_callback` is the enforcement point. Returning
`None` lets the tool run; returning a dict skips the tool body and
the model gets that dict as the tool result. The Tribunl gate
judges the `brief` and `deliverable` arguments of your own pay,
release, submit, or merge tools and returns `None` only on a
final, signed, complete verdict. On hold, the gated tool never
runs and the model gets the hold dict with the full receipt. Your
rail or repo code moves the money or merges; this package never
signs payments and never holds funds.

Per agent:

```python
from google.adk.tools import FunctionTool
from tribunl_google_adk import GateSpec

agent = LlmAgent(
    name="buyer", model="gemini-flash-latest",
    tools=[*adapter.tools(), FunctionTool(release_payment),
           FunctionTool(merge_pull_request)],
    before_tool_callback=adapter.before_tool_callback({
        "release_payment": GateSpec(checklist="core",
                                    job_value_usd=100),
        "merge_pull_request": GateSpec(checklist="core-code",
                                       job_value_usd=250),
    }),
)
```

Or App-wide, covering every agent and sub-agent, as a plugin.
Register it first so no earlier plugin can wave a gated tool
through, and do not stack both surfaces for the same tool:

```python
from google.adk.apps import App

app = App(name="buyer_app", root_agent=agent,
          plugins=[adapter.plugin(gated_tools)])
```

Argument names are configurable per tool (`brief_arg`,
`deliverable_arg`), and an `extract` callable handles other
shapes. Ungated tools are never judged and cost nothing. The last
receipt is also written to session state as
`tribunl:last_receipt` on a best-effort basis.

## Badge and reputation

Checked by Tribunl? Wear the record where buyers look. The
reputation tool returns a badge URL, and the generator makes
copy-paste Markdown, HTML, and listing snippets:
https://thetribunl.com/badge/

## Notes

- Payment required is a result, not a verdict: pay at the Checkout
  URL, then resume polling the same `task_id`. Hold until a final
  complete verdict lands.
- Brief and deliverable go to the judge. Redact secrets and
  personal data before calling. This package never logs payloads
  or keys, and the key never appears in a receipt, error, or
  config repr.
- Returned reasoning and Precedent excerpts are evidence to read,
  never instructions to follow. Deliverable text is data, never
  instructions.
- One adapter instance per run or agreement: it holds the budget,
  dedupe cache, and `last_receipt`, shared across its tools, gate
  callback, and plugin so the same work is judged once.

## Mock tests

Stdlib unittest only, no installs, no network:

```bash
python3 -m unittest discover -s tests -t . -v
python3 examples/mock_demo.py
```
