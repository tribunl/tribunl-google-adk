# Google ADK catalog PR prep (staging, nothing submitted)

Prepared Dec 21, 2026. No publish, no submission, no account, no
spend, no CLA has happened. This file is the plan and the draft
copy so a founder-approved submission later is mechanical. Do not
cite any listing as existing.

## Where it would go

Primary target: `google/adk-python-community`, the official
community repo for ADK Python: community-contributed tools,
third-party service integrations, plugins, and deployment scripts,
installed as `google-adk-community`. Its structure mirrors core
ADK (plugins, services, tools, deployment), so the Tribunl gate
fits as a plugin plus tools contribution. Exact module paths,
naming, and test layout must be read from that repo's CONTRIBUTING
and existing modules at submission time; they are not assumed
here.

Not core `google/adk-python`: third-party integrations are
directed to the community repo, and core contributions require a
Google CLA and usually a linked issue. A standalone sample in
`google/adk-recipes` is a secondary option only after the package
is real; samples are educational, not a catalog listing.

Fallbacks if the community PR stalls: publish the standalone
package on PyPI and list it in community awesome lists. Those are
listings of a published package, never a substitute for one.

## Gates before any PR (each its own founder yes)

1. Package shape decided: standalone `tribunl-google-adk` on PyPI,
   a `tribunl[google-adk]` extra, or contributed code inside
   `google-adk-community`. The community route may make a separate
   PyPI name unnecessary; do not publish both blindly.
2. Installed-SDK verification: run this staging code against a
   real installed `google-adk` 2.x (FunctionTool schema build,
   callback keyword names, plugin registration on App, hold dict
   actually skipping the tool in a Runner). Mock tests alone do
   not prove ADK wiring.
3. Live proof: one real verdict through the gate with founder
   spend approval, after the judge model switch regression and
   one clean epoch, per standing submission gating.
4. License: this staging package is MIT. The community repo is
   Apache-2.0, so contributed code would need an Apache-2.0 grant
   decision by the founder. Do not relicense silently in the PR.
5. CLA and account: Google CLA signing and the GitHub account used
   for the PR are founder steps. Nothing here signs or submits.
6. Discovery sync in the same release as any publish: site docs
   and SDK page, llms.txt, agent card, registration JSON, GitHub
   description and topics. Nothing claims a listing before it is
   merged and live.

## Contribution shape (proposed, verify at submission)

- Plugin module: the `TribunlGatePlugin` App plugin and the
  `before_tool_callback` gate, fail-closed, gating named pay,
  release, submit, or merge tools.
- Tools module: `tribunl_precedent_check` (free),
  `tribunl_evaluate` (paid or trial), `tribunl_reputation` (free)
  as FunctionTools, same names as every Tribunl framework adapter.
- Core logic stays in the `tribunl` SDK dependency where the repo
  allows third-party dependencies; if it does not, that is a
  blocker to surface, not to work around by vendoring judge logic.
- Tests: the mock suite in this staging tree, adapted to the
  repo's test layout, no network and no judge spend in CI.
- README section: install, quickstart, gate example, finality,
  pricing and trials stated plainly, badge link.

## Draft PR title and body (for later, not submitted)

Title: Add Tribunl verdict gate plugin and tools (verify before
pay or merge)

Body sketch:

- What: an independent complete/reject verdict gate for ADK.
  Precedent check before submit (free), evaluate before pay or
  merge (paid or trial), reputation lookup (free). The plugin and
  the before-tool callback skip a gated pay or merge tool unless
  the verdict is final, signed, and complete; reject,
  pending-finality inside the 48 hour appeal window, payment
  required, and errors all hold. Fail closed.
- Why: agents that pay, release, submit, or merge need a check
  with no stake in the outcome. Tribunl never holds funds and
  never signs payments; the developer rail or repo code acts only
  on a releasable verdict. Pay on Complete:
  https://thetribunl.com/pay-on-complete/
- Pricing honesty: precedent and reputation free; trials are 5
  free verdicts per account after a card is saved, core and
  retail house checklists only; then core and retail $2, B2B $25,
  core and retail job value floor $25. API key is developer
  config, never a model argument. Budget cap and idempotency are
  built in so retries do not become repeat charges.
- Tests: mock suite, no network, no spend; list the cases
  (finality, pending hold, reject, unsigned, unknown, error,
  budget, idempotency conflict, ungated tool untouched).
- Disclosure: Tribunl is a commercial service run by the
  contributor; the contribution is the client integration only.

Copy rules for the real PR: no em dashes, no price in any hero
line, no zero counts, no claim of users or listings that do not
exist, verification not permission.

## Risks to check at submission time

- ADK callback and plugin semantics churn across 2.x minors;
  re-verify parameter names (`args` on the agent callback,
  `tool_args` on the plugin hook) against the installed version.
- A hold dict is model-visible tool output: confirm no key,
  payload echo, or reasoning-as-instruction leaks into it.
- Plugin ordering: the gate must be first, and docs must say not
  to stack plugin plus agent callback for the same tool.
- Community repo dependency policy for the `tribunl` SDK and its
  version floor.
