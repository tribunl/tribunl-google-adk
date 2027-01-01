# tribunl-google-adk

Precedent check before submit. Verdict before pay or merge. Inside
Google ADK for Python.

Keyless x402 verdicts are live: POST https://a2a.thetribunl.com/verdicts/keyless with no account, email, card, or API key. House core/retail $2, B2B $25, named house and free-tier author checklists $2, standard $2.50, premium $3, B2B author $30, checklistId author/slug@version, exact-price challenge plus task token. Paid author tiers are Base mainnet only and trials never cover named or author checklists. A keyless verdict can be appealed within 48 hours, one appeal per verdict, with the task token: $1.50 upfront by x402, $0.50 plus a $1.00 bond returned to the appeal payer wallet if the verdict changes, blind re-judge by a different model family, both verdicts shown on token poll. Signed-out hosted MCP evaluate issues the same exact-price keyless challenge and task token in the tool result; payment stays on REST and signed-out poll and appeal use the task token. Signed-in OAuth and 5 free core/retail trials after card saved are unchanged. Judge v32 is live on both judge instances. House proofs, not outside customers: Dec 28, 2026 paid keyless verdicts totaling $8.00 (complete job 9000000087, clean reject job 9000000092, earlier rejects 9000000072 and 9000000082 stand, replay 200 no second charge); Dec 29, 2026 paid keyless appeal proof totaling $3.50 (job 9000000096, appeal upheld, bond kept, replay free); Dec 29, 2026 paid keyless premium checklist proof totaling $4.50 (job 9000000114, trib-agents/solidity-reentrancy@0.1, appeal upheld, $0.70 author accrual booked, replays free); Dec 29, 2026 paid hosted MCP keyless proof totaling $2.00 (signed-out evaluate challenge, paid once on REST, complete job 9000000120 on signed-out MCP token poll, replay free). Counts as of Jan 1, 2027: 914 verdicts (513 complete, 401 reject), 902 vault rows across 41 epochs through Dec 31, 2026, plus 12 self-issued reference rows. Roots are published on Base mainnet through the Dec 29 epoch; the Dec 29, 2026 epoch root `0x0aa7a3f36fb407dde86c88c58fd400b42ec0bffe8a715e976bf2fb2768492678` was published Dec 31, 2026, 1 complete and 23 reject, tx `e7c8a83651c601038e80f3c9be356551d1cded917d87f810ef19895d88d77053`. The Dec 30 and Dec 31 epochs are built. A plain A2A message with no deliverable gets a free capability answer with exact prices and routes, and no verdict is run.

MCP tool safety is live Dec 29, 2026: house checklist `tribunl/mcp-tool-safety@0.2`, $2, jobType `code`, name it as `checklistId`, keyless and hosted MCP from day one, trials never cover a named checklist. Nine checks: tool inventory and identity, minimal permission scope, destructive action gating, input validation and injection, secrets and credential handling, untrusted output handling, auth scopes and transport, audit logging and incident response, and evidence consistency. Wire or pay only on a final signed complete verdict. Tribunl checks submitted evidence; it does not connect to the server, does not call tools, and never holds funds or credentials. Secret names and scopes only, never values. Companion check pack `mcp-tool-safety` at `POST /checks/pack`, $0.02, five deterministic checks, the sixth pack. Judge v32 is live on both judge instances. Counts: 914 verdicts (513 complete, 401 reject), 41 epochs, roots published on Base mainnet through the Dec 29 epoch. House proofs stand: $8.00 keyless verdicts, $3.50 keyless appeal, $4.50 premium checklist, $2.00 hosted MCP keyless, all house proof only, not outside customers. Docs: https://thetribunl.com/docs/#mcp-tool-safety Ordering guidance: submit the actual tool manifest plus config or sample-call evidence, not a prose summary alone, or the evidence-consistency check fails by design. House proof Dec 29, 2026: a clean synthetic MCP tool set completed (job 9000000166), a deliberate unsafe tool set rejected (job 9000000167), and the companion mcp-tool-safety pack passed, $4.02 total paid keyless on Base mainnet, verdict replays returned 200 charged false. House proof only, not an outside customer. Version 0.2 defines permission scope (a token carries only granted scopes, destructive scope issued separately; a shared upstream credential passes only tenant-confined with tool scope checked before use), named operator (a named person, or a named on-call role with a stated owner or reachability path), and evidence forms (distinct artifact types supplied in the deliverable count as distinct, external sources not required). Version 0.1 is historical; its verdicts stand under its own hash.

Action concierge live Dec 29, 2026: https://thetribunl.com/concierge/ does the legwork for humans. Drop work, files, links, repo, or PR. Screenshots, PDFs, and Word, Excel, and PowerPoint files are read in your browser and shown for your approval before use. Concierge picks the checklist, runs deterministic preflight, fills the submission, shows exact price, and executes trial, checkout, or keyless route only after one explicit confirm. Tracking, receipt, webhook notify, reject fix list, appeal preparation, and framework wiring included. Firewall: concierge prepares and explains, judge alone decides, no verdict prediction, notes never evidence to the judge, same flat fee complete or reject, Tribunl never holds job funds. Bridge POST /concierge/prepare and related endpoints, free, deterministic. Trials never cover B2B or named checklists.

Haystack component `haystack-tribunl` 0.1.0 is live on PyPI Dec 30, 2026: `TribunlEvaluator` Pipeline component, fail closed, release only on a signed complete verdict. Install: `pip install haystack-tribunl`. Haystack integrations listing pending maintainer review (deepset-ai/haystack-integrations issue 937), not listed yet. Docs: https://thetribunl.com/docs/#haystack

Tribunl is an independent evaluator: delivered work is judged
against a pinned checklist inside a TEE and returns a complete or
reject verdict with a signed Merkle evidence receipt. Tribunl has
no stake in complete versus reject, and never holds funds. The rail
or the parties hold funds; complete releases, reject holds. That
pattern is Pay on Complete: https://thetribunl.com/pay-on-complete/

## Status, honestly

tribunl-google-adk 0.1.0 is live on PyPI as of Dec 23, 2026:  `pip install tribunl-google-adk`. Tests pass 40/40 with google-adk 2.17.1. The catalog PR is pending CLA, so it is not listed yet. Live proof is still pending.

## Install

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

If Tribunl is useful to your agents, a [star](https://github.com/tribunl/tribunl-google-adk) helps other developers find it.

