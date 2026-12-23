"""Tribunl adapter for Google ADK for Python (staging).

Precedent check before submit, verdict before pay or merge, inside
ADK: typed FunctionTools, a fail-closed before_tool_callback gate,
and an App-wide BasePlugin gate. Implements the Tribunl framework
adapter shared spec v0.1 and the Pay on Complete v0.1 finality rule:
release only on a final, signed, complete verdict (releasable true),
with a signed complete inside the 48 hour appeal window held as
pending-finality.

Staging only. This package is not published, is not listed in any
catalog, and no live proof spend has run against it. See README.md.
"""

from __future__ import annotations

from typing import Any, Callable, Optional, Union

from ._core import (APPEAL_WINDOW_SECONDS, SPEC_VERSION,
                    BudgetExceededError, IdempotencyConflictError,
                    TribunlConfig, TribunlCore)
from .gate import (GateMap, GateSpec, TribunlGate, check_tool_arguments,
                   check_work, hold_result, make_before_tool_callback)
from .models import (PrecedentResult, ReputationResult, Source,
                     VerdictReceipt)
from .plugin import make_plugin
from .tools import TribunlTools, make_tools

__version__ = "0.1.0"


class TribunlAdapter:
    """One adapter instance per run or agreement.

    Holds the config, budget, dedupe cache, and last receipt, and
    builds tools, the agent gate callback, and the App plugin that
    all share them, so an evaluate tool call and a later gate check
    on the same work judge once and charge once.

    Args:
        config: TribunlConfig, or pass its fields as keywords:
            api_key, base_url, client, max_verdicts_per_run,
            max_price_usd, idempotency_key, idempotency_prefix,
            finality, appeal_waived, now. None of these is ever a
            model argument.
    """

    def __init__(self, config: Optional[TribunlConfig] = None,
                 **config_kwargs: Any) -> None:
        self.core = TribunlCore(config, **config_kwargs)
        self._tools = TribunlTools(core=self.core)

    @property
    def config(self) -> TribunlConfig:
        return self.core.config

    @property
    def last_receipt(self) -> Optional[dict]:
        return self.core.last_receipt

    @property
    def verdicts_used(self) -> int:
        return self.core.verdicts_used

    def tools(self) -> list:
        """The three FunctionTools for LlmAgent(tools=...)."""
        return make_tools(core=self.core)

    def tool_functions(self) -> list:
        """The three plain callables, for LlmAgent auto-wrapping."""
        return self._tools.functions()

    def precedent_check(self, **kwargs: Any) -> dict:
        return self.core.precedent_check(**kwargs)

    def evaluate(self, brief: str, deliverable: str,
                 job_value_usd: float, **kwargs: Any) -> dict:
        return self.core.evaluate(brief, deliverable, job_value_usd,
                                  **kwargs)

    def reputation(self, agent_id: str) -> dict:
        return self.core.reputation(agent_id)

    def before_tool_callback(self, gated_tools: Union[GateMap, Any],
                             **spec_kwargs: Any) -> Callable:
        """LlmAgent(before_tool_callback=...) pay/merge gate."""
        return make_before_tool_callback(self.core, gated_tools,
                                         **spec_kwargs)

    def plugin(self, gated_tools: Union[GateMap, Any],
               **spec_kwargs: Any) -> Any:
        """App(plugins=[adapter.plugin([...])]) App-wide gate."""
        return make_plugin(self.core, gated_tools, **spec_kwargs)


__all__ = [
    "TribunlAdapter", "TribunlConfig", "TribunlCore", "TribunlTools",
    "TribunlGate", "GateSpec", "GateMap", "make_tools", "make_plugin",
    "make_before_tool_callback", "check_work", "check_tool_arguments",
    "hold_result", "BudgetExceededError", "IdempotencyConflictError",
    "PrecedentResult", "VerdictReceipt", "ReputationResult", "Source",
    "SPEC_VERSION", "APPEAL_WINDOW_SECONDS", "__version__",
]
