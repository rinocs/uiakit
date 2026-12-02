"""Bounded multi-step tool loop with provider-native tool calls and untrusted results."""
from collections.abc import AsyncIterator, Callable

from uai_core.builtin.directives import install_builtin_directives
from uai_core.context import ExecutionContext
from uai_core.directives import DirectiveRegistry
from uai_core.events import RuntimeEvent
from uai_core.output import OutputMode
from uai_core.providers import ModelProvider
from uai_core.tools import ToolDefinition

from .audit import AuditLog
from .execution import ExecutionEngine, StrategyError
from .hooks import HookRegistry
from .strategies import ToolCallingStrategy, available_tools, tool_specs
from .tool_executor import ExecutionJournal


class ToolCallingAgent:
    def __init__(self, provider: ModelProvider, *, model_definition, directive_registry: DirectiveRegistry | None = None,
                 hook_registry: HookRegistry | None = None, tool_executor=None,
                 tool_catalog: Callable[[], list[ToolDefinition]] | None = None,
                 execution_journal: ExecutionJournal | None = None,
                 audit_log: AuditLog | None = None,
                 output_mode: OutputMode = OutputMode.DIRECT):
        self.provider = provider
        self.model_definition = model_definition
        self.directive_registry = directive_registry or DirectiveRegistry()
        install_builtin_directives(self.directive_registry)
        self.hook_registry = hook_registry or HookRegistry()
        self.tool_executor = tool_executor
        self.tool_catalog = tool_catalog
        self.execution_journal = execution_journal
        self.audit_log = audit_log
        self.output_mode = output_mode
        self.engine = ExecutionEngine(host_output_mode=output_mode)

    def run(self, context: ExecutionContext) -> AsyncIterator[RuntimeEvent]:
        body = context.model_input
        self.model_definition.require('chat', 'streaming', 'tool_calling')
        if context.assistant.structured_output is not None:
            self.model_definition.require('structured_output')
        if body.model != self.model_definition.id:
            raise ValueError('unsupported_model')
        if context.assistant is None or not context.assistant.tools:
            raise ValueError('tools_required')
        if self.tool_executor is None or self.tool_catalog is None:
            raise ValueError('tools_unavailable')
        if sum(len(m.content) for m in body.messages) + len(body.system_prompt) > context.limits.max_input_chars:
            raise ValueError('context_limit')
        pipeline = self.directive_registry.build(context.assistant.directives)
        available = available_tools(context, self.tool_catalog())
        if not available:
            raise ValueError('tools_unavailable')
        strategy = ToolCallingStrategy(
            self.provider, self.model_definition, available, self.tool_executor,
            execution_journal=self.execution_journal, audit_log=self.audit_log)
        return self.engine.run(context, strategy, pipeline, self.hook_registry.snapshot())
