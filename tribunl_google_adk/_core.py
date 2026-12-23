"""Shared core for the Tribunl Google ADK adapter (staging).

Implements the Tribunl framework adapter shared spec v0.1, plus the
Pay on Complete v0.1 finality rule: release only on a final, signed,
complete verdict. A complete verdict inside the 48 hour appeal window
is pending-finality and holds. Reject, payment required, error,
unknown verdict, unsigned verdict, unknown finality, and budget
exceeded all hold. Fail closed everywhere money or submission moves.

Stdlib only. The Tribunl client is duck-typed and injected, or built
lazily from the tribunl package on first use, so the core and its
tests import and run with no network and no installed framework.
No judge logic lives here; judging is the tribunl SDK and bridge.
Tribunl never holds funds, never signs payments, and takes no cut of
the job value. The rail or the parties hold funds.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Optional
from urllib.parse import quote

SPEC_VERSION = "0.1"
APPEAL_WINDOW_SECONDS = 48 * 60 * 60

# Published price ladder, used only for the adapter price-cap estimate.
# The server charge is authoritative.
PRICE_ESTIMATE_USD = {"research": 2.0, "code": 2.0, "data": 2.0,
                      "retail": 2.0, "b2b": 25.0}
CHECKLIST_JOB_TYPE = {"core": "research", "core-research": "research",
                      "core-code": "code", "core-data": "data",
                      "retail": "retail", "b2b": "b2b",
                      "research": "research", "code": "code",
                      "data": "data"}
BADGE_BASE_URL = "https://a2a.thetribunl.com/badge"
BADGE_GENERATOR_URL = "https://thetribunl.com/badge/"

FINALITY_APPEAL_WINDOW = "appeal-window"
FINALITY_IMMEDIATE = "immediate"


class BudgetExceededError(Exception):
    """Per-run verdict budget or price cap would be exceeded.

    Raised before any network call. Nothing was charged.
    """


class IdempotencyConflictError(Exception):
    """A config idempotency key was reused for different work.

    Raised before any network call. Nothing was charged, and the
    earlier cached verdict is never returned for different work.
    """


@dataclass
class TribunlConfig:
    """Adapter configuration. None of this is a model argument.

    The API key, the idempotency key, the budget, the price cap, and
    the finality choice are set by the developer here, in code or
    environment, and never appear in a tool schema the model fills in.
    A model that could set its own budget, finality, or dedupe key
    could talk its way past the gate, so it cannot.

    Args:
        api_key: Tribunl API key. Falls back to TRIBUNL_API_KEY via
            the tribunl SDK when a real client is built. Required for
            evaluate; free reads work without one where the SDK
            allows it. Never logged, never in a result or repr.
        base_url: Bridge base URL override.
        client: Injectable TribunlClient, for tests and custom
            transports. Duck-typed: precedent, evaluate, reputation.
        max_verdicts_per_run: Anti-loop brake. Evaluate calls past
            this count raise BudgetExceededError before any network
            call. Cache hits do not consume budget. Default 3.
        max_price_usd: Optional per-verdict price cap, checked
            against the published ladder as an estimate.
        idempotency_key: Fixed dedupe key for this adapter instance,
            for example one agreement id. When set, every evaluate
            must be the same work; different work under the same key
            raises IdempotencyConflictError. When unset, a key is
            derived from a content hash of the job.
        idempotency_prefix: Prefix for derived keys. Default "adk-".
        finality: "appeal-window" (default) holds a signed complete
            verdict as pending-finality until the 48 hour appeal
            deadline passes. "immediate" is an explicit developer
            opt-in, chosen at agreement time, that releases on a
            signed complete verdict inside the window; a later appeal
            can then change the record, not money already released.
        appeal_waived: Developer-recorded real appeal waiver. Same
            effect as immediate finality for this adapter instance.
        now: Clock override for tests, returning epoch seconds or a
            datetime. Defaults to time.time.
    """

    api_key: Optional[str] = field(default=None, repr=False)
    base_url: Optional[str] = None
    client: Optional[Any] = field(default=None, repr=False)
    max_verdicts_per_run: int = 3
    max_price_usd: Optional[float] = None
    idempotency_key: Optional[str] = None
    idempotency_prefix: str = "adk-"
    finality: str = FINALITY_APPEAL_WINDOW
    appeal_waived: bool = False
    now: Optional[Callable[[], Any]] = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.max_verdicts_per_run < 1:
            raise ValueError("max_verdicts_per_run must be at least 1")
        if self.finality not in (FINALITY_APPEAL_WINDOW,
                                 FINALITY_IMMEDIATE):
            raise ValueError(
                'finality must be "appeal-window" or "immediate", '
                f"got {self.finality!r}")
        if self.max_price_usd is not None and self.max_price_usd <= 0:
            raise ValueError("max_price_usd must be positive")


def derive_job_type(checklist: Optional[str],
                    job_type: Optional[str]) -> str:
    if job_type:
        return job_type.strip().lower()
    if checklist:
        return CHECKLIST_JOB_TYPE.get(checklist.strip().lower(),
                                      "research")
    return "research"


def content_fingerprint(brief: str, deliverable: str,
                        checklist: Optional[str], job_type: str,
                        job_value_usd: float,
                        sources: Optional[list]) -> str:
    payload = json.dumps(
        {"brief": brief, "deliverable": deliverable,
         "checklist": checklist, "job_type": job_type,
         "job_value_usd": job_value_usd, "sources": sources or []},
        sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def _parse_iso_seconds(value: Any) -> Optional[float]:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def _iso_z(epoch_seconds: Optional[float]) -> Optional[str]:
    if epoch_seconds is None:
        return None
    return datetime.fromtimestamp(
        epoch_seconds, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _text(value: Any) -> Optional[str]:
    return value if isinstance(value, str) and value.strip() else None


class TribunlCore:
    """Budget, dedupe, finality, and result normalization.

    One core per run or agreement. Thread-safe: concurrent identical
    evaluate calls judge once, and the budget counter cannot be raced
    past its cap.
    """

    def __init__(self, config: Optional[TribunlConfig] = None,
                 **config_kwargs: Any) -> None:
        if config is not None and config_kwargs:
            raise TypeError("pass config or config keywords, not both")
        self.config = config or TribunlConfig(**config_kwargs)
        self._client = self.config.client
        self._lock = threading.Lock()
        self._verdicts_used = 0
        # idempotency key -> (fingerprint, normalized receipt)
        self._cache: dict[str, tuple[str, dict]] = {}
        self.last_receipt: Optional[dict] = None

    @property
    def verdicts_used(self) -> int:
        return self._verdicts_used

    @property
    def client(self) -> Any:
        if self._client is None:
            from tribunl import TribunlClient  # lazy, real use only
            self._client = TribunlClient(
                api_key=self.config.api_key,
                base_url=self.config.base_url)
        return self._client

    def _now_seconds(self) -> float:
        clock = self.config.now or time.time
        value = clock()
        if isinstance(value, datetime):
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            return value.timestamp()
        return float(value)

    # -- precedent ---------------------------------------------------

    def precedent_check(self, checklist: Optional[str] = None,
                        failure_type: Optional[str] = None,
                        query: Optional[str] = None,
                        limit: int = 5) -> dict:
        if isinstance(limit, bool) or not 1 <= int(limit) <= 100:
            raise ValueError("limit must be an integer from 1 to 100")
        raw = self.client.precedent(q=query, rubric=checklist,
                                    check=failure_type,
                                    outcome="reject", limit=int(limit))
        return normalize_precedent(raw, checklist, failure_type)

    # -- evaluate ------------------------------------------------------

    def evaluate(self, brief: str, deliverable: str,
                 job_value_usd: float,
                 checklist: Optional[str] = None,
                 job_type: Optional[str] = None,
                 sources: Optional[list] = None) -> dict:
        """Judge delivered work. Returns a receipt dict, always.

        decision is "release" only for a final, signed, complete
        verdict. A signed complete inside the 48 hour appeal window
        returns state "pending-finality" and decision "hold", unless
        finality "immediate" or a recorded appeal waiver was set in
        config. Reject, payment required, unsigned, and unknown
        verdicts hold. Client errors and budget errors raise, so a
        caller that forgets to check cannot mistake an error for a
        pass; the gate callbacks catch and convert them to holds.
        """
        if not brief or not str(brief).strip():
            raise ValueError("brief is required")
        if not deliverable or not str(deliverable).strip():
            raise ValueError("deliverable is required")
        resolved_type = derive_job_type(checklist, job_type)
        if resolved_type != "b2b" and float(job_value_usd) < 25:
            raise ValueError(
                "core and retail job_value_usd floor is 25")
        fingerprint = content_fingerprint(
            brief, deliverable, checklist, resolved_type,
            float(job_value_usd), sources)
        key = (self.config.idempotency_key
               or self.config.idempotency_prefix + fingerprint[:32])
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                cached_fingerprint, receipt = cached
                if cached_fingerprint != fingerprint:
                    raise IdempotencyConflictError(
                        "config idempotency_key was already used for "
                        "different work; refusing to return that "
                        "verdict for this job. No call made, nothing "
                        "charged.")
                # Recompute finality on a hit: a pending verdict can
                # become final as the clock passes the deadline,
                # with no re-judging and no new charge.
                hit = self._apply_finality(dict(receipt))
                hit["cached"] = True
                self.last_receipt = hit
                return hit
            estimate = PRICE_ESTIMATE_USD.get(resolved_type, 2.0)
            if (self.config.max_price_usd is not None
                    and estimate > self.config.max_price_usd):
                raise BudgetExceededError(
                    f"estimated verdict price ${estimate:.2f} exceeds "
                    f"max_price_usd ${self.config.max_price_usd:.2f}; "
                    "no call made, nothing charged")
            if self._verdicts_used >= self.config.max_verdicts_per_run:
                raise BudgetExceededError(
                    "per-run verdict budget reached "
                    f"({self.config.max_verdicts_per_run}); no call "
                    "made, nothing charged. Raise "
                    "max_verdicts_per_run in adapter config if this "
                    "run should judge more.")
            self._verdicts_used += 1
        result = self.client.evaluate(
            brief, deliverable, job_type=resolved_type,
            sources=sources, job_value_usd=float(job_value_usd),
            rubric=checklist)
        receipt = normalize_evaluate_result(result, checklist)
        receipt["idempotency_key"] = key
        receipt["cached"] = False
        receipt = self._apply_finality(receipt)
        if receipt.get("verdict") in ("complete", "reject"):
            with self._lock:
                self._cache[key] = (fingerprint, dict(receipt))
        self.last_receipt = receipt
        return receipt

    def _apply_finality(self, receipt: dict) -> dict:
        """Set decision, state, and reason from verdict and clock.

        Reads structured fields only, never reasoning text.
        """
        receipt["finality"] = self.config.finality
        if receipt.get("status") == "payment_required":
            receipt.update(decision="hold", state="held",
                           reason="payment-required")
            receipt["releasable"] = receipt.get("decision") == "release"
            return receipt
        verdict = receipt.get("verdict")
        if verdict == "reject":
            receipt.update(decision="hold", state="held",
                           reason="reject")
            receipt["releasable"] = receipt.get("decision") == "release"
            return receipt
        if verdict != "complete":
            receipt.update(decision="hold", state="held",
                           reason="unknown-verdict")
            receipt["releasable"] = receipt.get("decision") == "release"
            return receipt
        if not receipt.get("leaf") or not receipt.get("signer"):
            receipt.update(decision="hold", state="held",
                           reason="unsigned-verdict", signed=False)
            receipt["releasable"] = receipt.get("decision") == "release"
            return receipt
        receipt["signed"] = True
        deadline = _parse_iso_seconds(receipt.get("appeal_deadline"))
        if deadline is None:
            judged = _parse_iso_seconds(receipt.get("judged_at"))
            if judged is not None:
                deadline = judged + APPEAL_WINDOW_SECONDS
                receipt["appeal_deadline"] = _iso_z(deadline)
        receipt["final_at"] = _iso_z(deadline)
        if self.config.appeal_waived:
            receipt.update(decision="release", state="final",
                           reason="appeal-waived")
        elif self.config.finality == FINALITY_IMMEDIATE:
            receipt.update(decision="release", state="final",
                           reason="immediate-finality")
        elif deadline is None:
            # No deadline and no judged time: finality cannot be
            # proven, so it does not release. Fail closed.
            receipt.update(decision="hold", state="held",
                           reason="unknown-finality")
        elif self._now_seconds() < deadline:
            receipt.update(decision="hold", state="pending-finality",
                           reason="appeal-window")
        else:
            receipt.update(decision="release", state="final",
                           reason="appeal-window-closed")
        receipt["releasable"] = receipt.get("decision") == "release"
        return receipt

    def hold_receipt(self, reason: str, detail: str = "") -> dict:
        """A structured hold for gate failures before judging."""
        receipt = {
            "verdict": None, "decision": "hold", "releasable": False,
            "state": "held",
            "reason": reason, "signed": False, "failed_checks": [],
            "reasoning": detail or None, "verdict_id": None,
            "leaf": None, "signer": None, "appeal_deadline": None,
            "final_at": None, "receipt_url": None,
            "finality": self.config.finality, "cached": False,
        }
        self.last_receipt = receipt
        return receipt

    # -- reputation ------------------------------------------------------

    def reputation(self, agent_id: str) -> dict:
        if not agent_id or not str(agent_id).strip():
            raise ValueError("agent_id is required")
        record = self.client.reputation(agent_id)
        return {
            "agent_id": agent_id,
            "record": record,
            "badge_url": (f"{BADGE_BASE_URL}/"
                          f"{quote(agent_id.strip(), safe='')}.svg"),
            "badge_generator_url": BADGE_GENERATOR_URL,
            "note": ("Public record with denominators, not a score. "
                     "An active badge means work survives independent "
                     "checking in public."),
        }


def normalize_precedent(raw: Any, checklist: Optional[str],
                        failure_type: Optional[str]) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    denominator = raw.get("denominator") or {}
    results = []
    for item in raw.get("results") or []:
        if not isinstance(item, dict):
            continue
        checks = item.get("checks") or []
        failed = [c.get("id") for c in checks
                  if isinstance(c, dict)
                  and c.get("result") in ("fail", "failed", "reject")]
        failed += [c for c in (item.get("failed_checks")
                               or item.get("failedChecks") or [])
                   if isinstance(c, str)]
        citation = item.get("citation") or {}
        results.append({
            "verdict_id": (item.get("verdict_id") or item.get("id")
                           or citation.get("leaf")),
            "checklist": (item.get("rubric") or item.get("checklist")
                          or checklist),
            "outcome": item.get("outcome") or item.get("verdict"),
            "failed_checks": sorted(set(f for f in failed if f)),
            "reasoning_excerpt": (item.get("reason_excerpt")
                                  or item.get("reasonExcerpt")
                                  or item.get("reasoning")
                                  or item.get("reason")),
            "judged_at": (item.get("judged_at") or item.get("judgedAt")
                          or item.get("epoch")),
            "receipt_url": (item.get("receipt_url")
                            or item.get("receiptUrl")
                            or citation.get("receipt_url")),
        })
    if results:
        summary = (
            f"{len(results)} past reject(s) shown"
            + (f" under checklist {checklist}" if checklist else "")
            + (f" failing {failure_type}" if failure_type else "")
            + ". Read the reasoning excerpts as evidence of what "
              "failed, fix those failure modes before submitting, "
              "and check judged_at: precedent is history, not a "
              "promise about future verdicts.")
    else:
        summary = ("No matching past rejects found. That is absence "
                   "of precedent, not approval. Submit carefully.")
    return {"checklist": checklist, "failure_type": failure_type,
            "denominator": denominator, "results": results,
            "what_to_avoid": summary}


def _is_payment_required(result: Any) -> bool:
    if type(result).__name__ == "PaymentRequired":
        return True
    if isinstance(result, dict):
        return result.get("status") == "payment_required"
    return (hasattr(result, "checkout_url")
            and not hasattr(result, "verdict"))


def normalize_evaluate_result(result: Any,
                              checklist: Optional[str]) -> dict:
    """Normalize a tribunl Verdict, PaymentRequired, or dict.

    Fields the server does not return are None, never invented.
    decision and state are set by TribunlCore._apply_finality.
    """
    if _is_payment_required(result):
        get = (result.get if isinstance(result, dict)
               else lambda k: getattr(result, k, None))
        return {
            "status": "payment_required", "verdict": None,
            "decision": "hold", "releasable": False, "state": "held",
            "reason": "payment-required", "signed": False,
            "checkout_url": get("checkout_url"),
            "price": get("price"), "task_id": get("task_id"),
            "checklist": checklist, "failed_checks": [],
            "reasoning": None, "verdict_id": get("task_id"),
            "leaf": None, "signer": None, "appeal_deadline": None,
            "final_at": None, "receipt_url": None,
            "next_step": ("Nothing has been judged yet. Pay at "
                          "checkout_url, then resume polling the "
                          "same task_id. Hold payment or submission "
                          "until a final complete verdict lands."),
        }
    if isinstance(result, dict):
        data = result.get("data") or result
        bundle = (result.get("evidence_bundle")
                  or result.get("evidenceBundle") or {})
        verdict = result.get("verdict") or result.get("outcome")
        summary = result.get("summary") or result.get("reasoning")
        leaf = result.get("leaf") or data.get("leaf") or bundle.get("leaf")
        job_id = result.get("job_id") or bundle.get("jobId")
        task_id = result.get("task_id") or result.get("taskId")
        receipt_url = (result.get("receipt_url")
                       or data.get("receiptUrl"))
        rubric_version = (result.get("rubric_version")
                          or data.get("rubricVersion"))
    else:
        data = getattr(result, "data", None) or {}
        bundle = getattr(result, "evidence_bundle", None) or {}
        verdict = getattr(result, "verdict", None)
        summary = getattr(result, "summary", None)
        leaf = getattr(result, "leaf", None) or data.get("leaf")
        job_id = getattr(result, "job_id", None)
        task_id = getattr(result, "task_id", None)
        receipt_url = getattr(result, "receipt_url", None)
        rubric_version = getattr(result, "rubric_version", None)
    if not isinstance(data, dict):
        data = {}
    if not isinstance(bundle, dict):
        bundle = {}
    checks = bundle.get("checks") or data.get("checks") or []
    failed = [c.get("id") for c in checks
              if isinstance(c, dict)
              and c.get("result") in ("fail", "failed", "reject")]
    signature = bundle.get("signature") or data.get("signature") or {}
    signer = (_text(data.get("tvfSigner"))
              or _text(bundle.get("tvfSigner"))
              or _text(data.get("signer"))
              or _text(bundle.get("signer"))
              or _text(bundle.get("evaluator"))
              or (_text(signature.get("signer"))
                  if isinstance(signature, dict) else None))
    return {
        "verdict": verdict, "decision": "hold", "releasable": False,
        "state": "held",
        "reason": None, "signed": bool(leaf and signer),
        "failed_checks": sorted(set(f for f in failed if f)),
        "reasoning": summary,
        "verdict_id": task_id or job_id,
        "job_id": job_id, "task_id": task_id,
        "leaf": leaf, "signer": signer,
        "root_status": (data.get("rootStatus")
                        or bundle.get("rootStatus") or "unknown"),
        "receipt_url": receipt_url,
        "checklist": checklist,
        "rubric_version": rubric_version,
        "price_charged_usd": data.get("priceChargedUsd"),
        "judged_at": (_text(bundle.get("judgedAt"))
                      or _text(data.get("judgedAt"))),
        "appeal_deadline": (_text(data.get("appealDeadline"))
                            or _text(bundle.get("appealDeadline"))),
        "final_at": None,
    }
