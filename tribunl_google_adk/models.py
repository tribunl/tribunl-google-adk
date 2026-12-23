"""Typed tool inputs and outputs.

Plain TypedDicts, so Google ADK can build tool schemas
from them and the core stays stdlib-only. Field names match the
Tribunl framework adapter shared spec v0.1 in every framework.
"""

from __future__ import annotations

from typing import Any, Optional, TypedDict


class Source(TypedDict, total=False):
    """A source the deliverable cites."""

    id: str
    text: str
    url: str


class PrecedentResultItem(TypedDict):
    verdict_id: Optional[str]
    checklist: Optional[str]
    outcome: Optional[str]
    failed_checks: list[str]
    reasoning_excerpt: Optional[str]
    judged_at: Optional[str]
    receipt_url: Optional[str]


class PrecedentResult(TypedDict):
    checklist: Optional[str]
    failure_type: Optional[str]
    denominator: dict[str, Any]
    results: list[PrecedentResultItem]
    what_to_avoid: str


class VerdictReceipt(TypedDict, total=False):
    """Verdict receipt. decision is release only when final, signed,
    and complete. state is final, pending-finality, or held."""

    verdict: Optional[str]
    decision: str
    releasable: bool
    state: str
    reason: Optional[str]
    signed: bool
    failed_checks: list[str]
    reasoning: Optional[str]
    verdict_id: Any
    job_id: Any
    task_id: Any
    leaf: Optional[str]
    signer: Optional[str]
    root_status: str
    receipt_url: Optional[str]
    checklist: Optional[str]
    rubric_version: Optional[str]
    price_charged_usd: Optional[float]
    judged_at: Optional[str]
    appeal_deadline: Optional[str]
    final_at: Optional[str]
    finality: str
    idempotency_key: str
    cached: bool
    status: str
    checkout_url: Optional[str]
    price: Optional[str]
    next_step: str


class ReputationResult(TypedDict):
    agent_id: str
    record: Any
    badge_url: str
    badge_generator_url: str
    note: str
