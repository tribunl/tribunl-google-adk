"""Fail-closed before-tool gate for Google ADK.

ADK semantics this relies on (documented callback contract):
LlmAgent(before_tool_callback=fn) calls fn(tool=..., args=...,
tool_context=...) before a tool runs. Returning None lets the tool
run. Returning a dict skips the tool body and uses that dict as the
tool result the model sees. So the gate returns None only on a
final, signed, complete verdict (releasable true), and a non-empty
hold dict for everything else: reject, pending-finality, payment
required, unsigned, unknown verdict or finality, budget exceeded,
missing brief/deliverable, unreadable arguments, and any client
error. It never raises into the run and never returns {} (an empty
dict is falsy in the callback chain and could let the tool run).

Gate the developer's own pay, release, submit, or merge tools by
name. Checklist and job value come from gate config, never from
model-supplied tool arguments, so the model cannot downgrade the
checklist or shrink the job to slip past. The gated tool must carry
brief and deliverable arguments (names configurable, or an extract
callable maps its arguments to the work). Your rail or repo code
moves the money or merges; this package never signs payments,
never holds funds, and takes no cut of the job value.

The plain check functions are framework-free and mock-tested.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Optional, Union

from ._core import TribunlCore

Extract = Callable[[Any], Any]


@dataclass(frozen=True)
class GateSpec:
    """How one gated tool is judged. Developer config, not model input."""

    checklist: Optional[str] = "core"
    job_value_usd: float = 100
    job_type: Optional[str] = None
    brief_arg: str = "brief"
    deliverable_arg: str = "deliverable"
    extract: Optional[Extract] = None


# gated tool name -> spec (or None for the shared default spec)
GateMap = Mapping[str, Optional[GateSpec]]


def _coerce_work(value: Any, brief_arg: str = "brief",
                 deliverable_arg: str = "deliverable") -> tuple:
    """Return (brief, deliverable, sources) or raise ValueError."""
    if isinstance(value, (tuple, list)):
        if len(value) == 2:
            return value[0], value[1], None
        if len(value) == 3:
            return value[0], value[1], value[2]
        raise ValueError("extract must return (brief, deliverable) "
                         "or (brief, deliverable, sources)")
    if hasattr(value, "model_dump"):
        value = value.model_dump()
    if isinstance(value, dict):
        brief = value.get(brief_arg) or value.get("brief")
        deliverable = (value.get(deliverable_arg)
                       or value.get("deliverable")
                       or value.get("output"))
        return brief, deliverable, value.get("sources")
    brief = getattr(value, brief_arg, None) or getattr(value, "brief", None)
    deliverable = (getattr(value, deliverable_arg, None)
                   or getattr(value, "deliverable", None)
                   or getattr(value, "output", None))
    return brief, deliverable, getattr(value, "sources", None)


def check_work(core: TribunlCore, brief: Any, deliverable: Any,
               spec: GateSpec) -> dict:
    """Judge work and return the receipt. Errors become holds.

    Any exception from the client, the budget, or validation is a
    held receipt, never a pass. The API key is never copied in.
    """
    if not brief or not str(brief).strip() \
            or not deliverable or not str(deliverable).strip():
        return core.hold_receipt(
            "missing-work",
            "gate called without brief and deliverable; nothing was "
            "judged, gated tool not run")
    try:
        return core.evaluate(
            str(brief), str(deliverable), float(spec.job_value_usd),
            checklist=spec.checklist, job_type=spec.job_type,
            sources=None)
    except Exception as exc:  # fail closed on any error
        return core.hold_receipt(
            "evaluation-error",
            f"Tribunl evaluation failed ({type(exc).__name__}: "
            f"{exc}); gated tool not run")


def check_tool_arguments(core: TribunlCore, args: Any,
                         spec: GateSpec) -> dict:
    """Receipt for a gated tool call. Hold on any problem."""
    try:
        work = spec.extract(args) if spec.extract is not None else args
        brief, deliverable, sources = _coerce_work(
            work, spec.brief_arg, spec.deliverable_arg)
    except Exception as exc:
        return core.hold_receipt(
            "missing-work",
            f"could not read brief and deliverable from gated tool "
            f"arguments ({type(exc).__name__}: {exc}); nothing was "
            "judged, gated tool not run")
    if sources:
        # Sources ride along only through the same evaluate path.
        try:
            if not brief or not deliverable:
                raise ValueError("brief and deliverable are required")
            return core.evaluate(
                str(brief), str(deliverable), float(spec.job_value_usd),
                checklist=spec.checklist, job_type=spec.job_type,
                sources=sources)
        except Exception as exc:
            return core.hold_receipt(
                "evaluation-error",
                f"Tribunl evaluation failed ({type(exc).__name__}: "
                f"{exc}); gated tool not run")
    return check_work(core, brief, deliverable, spec)


def hold_result(tool_name: Optional[str], receipt: dict) -> dict:
    """The dict ADK returns to the model instead of running the tool."""
    return {
        "status": "blocked",
        "decision": "hold",
        "releasable": False,
        "tool": tool_name,
        "reason": receipt.get("reason"),
        "state": receipt.get("state"),
        "message": ("Tribunl verdict is not final, signed, and "
                    "complete, so this tool was not run. Fix the "
                    "failed checks, or wait for finality and call "
                    "again with the same work; the cached verdict "
                    "is reused, not re-judged."),
        "receipt": receipt,
    }


def _tool_name(tool: Any) -> Optional[str]:
    if isinstance(tool, str):
        return tool
    name = getattr(tool, "name", None)
    return name if isinstance(name, str) else None


def _record_receipt(tool_context: Any, receipt: dict) -> None:
    """Best-effort session-state receipt. Never blocks the gate."""
    try:
        state = getattr(tool_context, "state", None)
        if state is not None:
            state["tribunl:last_receipt"] = receipt
    except Exception:
        pass


class TribunlGate:
    """Gate logic shared by the agent callback and the App plugin."""

    def __init__(self, core: TribunlCore,
                 gated_tools: Union[GateMap, Any],
                 default_spec: Optional[GateSpec] = None) -> None:
        if isinstance(gated_tools, Mapping):
            self.gated = dict(gated_tools)
        else:  # iterable of names, all judged by default_spec
            self.gated = {name: None for name in gated_tools}
        if not self.gated:
            raise ValueError("gated_tools must name at least one tool")
        self.core = core
        self.default_spec = default_spec or GateSpec()

    def spec_for(self, tool_name: Optional[str]) -> Optional[GateSpec]:
        if tool_name is None or tool_name not in self.gated:
            return None
        return self.gated[tool_name] or self.default_spec

    async def check(self, tool: Any, args: Any,
                    tool_context: Any = None) -> Optional[dict]:
        """None to let the gated tool run, hold dict to skip it.

        Ungated tools return None immediately and are never judged,
        so the gate costs nothing on ordinary tool calls.
        """
        name = _tool_name(tool)
        spec = self.spec_for(name)
        if spec is None:
            return None
        receipt = await asyncio.to_thread(
            check_tool_arguments, self.core, args, spec)
        _record_receipt(tool_context, receipt)
        if receipt.get("releasable") is True \
                and receipt.get("decision") == "release":
            return None
        return hold_result(name, receipt)


def make_before_tool_callback(core: TribunlCore,
                              gated_tools: Union[GateMap, Any],
                              **spec_kwargs: Any) -> Callable:
    """LlmAgent(before_tool_callback=...) gate for pay/merge tools.

    Example:
        agent = LlmAgent(
            name="buyer", model=..., tools=[*adapter.tools(), pay],
            before_tool_callback=adapter.before_tool_callback(
                ["release_payment", "merge_pull_request"],
                checklist="core", job_value_usd=100))

    Per-tool specs: pass a dict of name to GateSpec instead of a
    list, when pay and merge judge under different checklists.
    Parameter names match ADK's keyword call exactly: tool, args,
    tool_context.
    """
    gate = TribunlGate(core, gated_tools,
                       default_spec=GateSpec(**spec_kwargs))

    async def tribunl_before_tool_callback(tool: Any, args: dict,
                                           tool_context: Any
                                           ) -> Optional[dict]:
        return await gate.check(tool, args, tool_context)

    tribunl_before_tool_callback.gate = gate  # type: ignore[attr-defined]
    return tribunl_before_tool_callback
