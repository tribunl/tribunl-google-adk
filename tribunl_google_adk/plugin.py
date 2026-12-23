"""App-wide Tribunl gate plugin for Google ADK.

Where the before_tool_callback in gate.py guards one LlmAgent, a
plugin guards every agent and tool under an App, including
sub-agents added later. ADK runs plugin before_tool_callback hooks
before agent callbacks; the first non-None dict skips the tool and
becomes its result. Plugin hooks are async and keyword-only, with
tool_args (not args) as the argument name.

Register first, so no earlier plugin can wave a gated tool through:

    from google.adk.apps import App
    app = App(name="buyer", root_agent=agent,
              plugins=[adapter.plugin(["release_payment"],
                                      checklist="core",
                                      job_value_usd=100)])

Do not stack the plugin and the agent callback for the same tool on
the same adapter: the work would be checked twice (the second check
is a cache hit, so it does not re-charge, but it is still noise).
Pick one surface per app.

google.adk is imported lazily in make_plugin, so importing this
module and running the mock tests needs no framework install. The
returned instance is a real google.adk.plugins.BasePlugin subclass
instance, built dynamically so the gate logic stays importable and
testable without ADK installed.
"""

from __future__ import annotations

from typing import Any, Optional, Union

from ._core import TribunlCore
from .gate import GateMap, GateSpec, TribunlGate


class _PluginLogic:
    """before_tool_callback hook, mixed into a BasePlugin subclass."""

    gate: TribunlGate

    async def before_tool_callback(self, *, tool: Any,
                                   tool_args: dict,
                                   tool_context: Any,
                                   **kwargs: Any) -> Optional[dict]:
        return await self.gate.check(tool, tool_args, tool_context)


def _import_base_plugin() -> Any:
    try:
        from google.adk.plugins.base_plugin import BasePlugin
    except ImportError as exc:  # pragma: no cover - real use only
        raise ImportError(
            "tribunl-google-adk plugin needs Google ADK for Python: "
            "pip install google-adk") from exc
    return BasePlugin


def make_plugin(core: TribunlCore, gated_tools: Union[GateMap, Any],
                name: str = "tribunl_gate", **spec_kwargs: Any) -> Any:
    """Build the App plugin gating the named pay/merge tools.

    gated_tools is a list of tool names judged by the shared spec
    keywords, or a dict of name to GateSpec for per-tool checklists
    and job values. Same fail-closed rule as the agent callback:
    None only on a final, signed, complete verdict.
    """
    base_plugin = _import_base_plugin()
    gate = TribunlGate(core, gated_tools,
                       default_spec=GateSpec(**spec_kwargs))
    # Logic first in the MRO so its hook wins over BasePlugin's
    # no-op default; isinstance(plugin, BasePlugin) still holds.
    plugin_cls = type("TribunlGatePlugin", (_PluginLogic, base_plugin),
                      {"__module__": __name__})
    plugin = plugin_cls(name=name)
    plugin.gate = gate
    return plugin
