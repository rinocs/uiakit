"""Single-model agent lifecycle, independent of HTTP and persistence."""
from collections.abc import AsyncIterator

from uai_core.capabilities import ModelDefinition
from uai_core.builtin.directives import install_builtin_directives
from uai_core.context import ExecutionContext
from uai_core.directives import DirectiveRegistry
from uai_core.events import RuntimeEvent
from uai_core.output import OutputMode
from uai_core.providers import ModelProvider

from .execution import ExecutionEngine
from .hooks import HookRegistry
from .strategies import ChatStrategy


class BasicAgent:
    def __init__(self, provider: ModelProvider, *, model_definition: ModelDefinition,
                 directive_registry: DirectiveRegistry | None = None,
                 hook_registry: HookRegistry | None = None,
                 output_mode: OutputMode = OutputMode.DIRECT):
        self.provider = provider
        self.model_definition = model_definition
        self.directive_registry = directive_registry or DirectiveRegistry()
        install_builtin_directives(self.directive_registry)
        self.hook_registry = hook_registry or HookRegistry()
        self.output_mode = output_mode
        self.engine = ExecutionEngine(host_output_mode=output_mode)

    def run(self, context: ExecutionContext) -> AsyncIterator[RuntimeEvent]:
        """Validate the authorized model input before HTTP streaming starts."""
        body = context.model_input
        if context.assistant is not None and context.assistant.tools:
            raise ValueError('tools_disabled')
        self.model_definition.require("chat", "streaming")
        if context.assistant is not None and context.assistant.structured_output is not None:
            self.model_definition.require("structured_output")
        if body.model != self.model_definition.id:
            raise ValueError('unsupported_model')
        if sum(len(m.content) for m in body.messages) + len(body.system_prompt) > context.limits.max_input_chars:
            raise ValueError('context_limit')
        pipeline = self.directive_registry.build(context.assistant.directives if context.assistant else ())
        return self.engine.run(context, ChatStrategy(self.provider, self.model_definition),
                               pipeline, self.hook_registry.snapshot())
