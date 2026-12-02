"""Single execution lifecycle for chat, tool and future strategies.

Strategies yield only user-visible text chunks. They cannot emit public events or
publish output directly: the engine applies ``after_model`` policy, owns the
output publisher, budgets, usage accounting and terminal event normalization.
"""
import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field

from uai_core.capabilities import ModelDefinition
from uai_core.context import ExecutionContext
from uai_core.directives import DirectiveError
from uai_core.events import LifecycleEvent, RuntimeEvent, RuntimeEventType
from uai_core.output import (OutputLimitError, OutputMode, OutputPublisher,
                             OutputRejectedError, OutputValidationResult,
                             effective_mode)
from uai_core.providers import ModelProvider, ProviderError
from uai_core.telemetry import get_telemetry
from uai_core.tools import ToolDefinition, ToolExecutionError

from .audit import AuditLog
from .budgets import BudgetExceeded, RunBudget
from .hooks import HookDispatcher
from .token_usage import UsageAccumulator
from .tool_executor import DurableToolRunner, ExecutionJournal, build_execution_request


class StrategyError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


class ExecutionStrategy:
    """Internal strategy contract; not a public plugin interface."""

    def stream(self, context: ExecutionContext,
               services: 'ExecutionServices') -> AsyncIterator[str]:
        raise NotImplementedError


@dataclass
class ExecutionServices:
    provider: ModelProvider
    model_definition: ModelDefinition
    budget: RunBudget
    usage: UsageAccumulator
    max_output_chars: int
    output_mode: OutputMode
    observe: Callable[[str, dict], Awaitable[None]]
    run_id: str = ''
    tool_executor: object | None = None
    execution_journal: ExecutionJournal | None = None
    audit_log: AuditLog | None = None
    generated_chars: int = field(default=0, init=False)

    async def model_stream(self, request) -> AsyncIterator:
        """Invoke the provider with usage, telemetry and completion observations."""
        await self.observe('model.before', {'model': request.model})
        telemetry = get_telemetry('uai-runtime')
        span = telemetry.tracer
        span = span.start_span('provider.stream', attributes={
            'run_id': self.run_id,
            'model': request.model,
        }) if span is not None else None
        upstream = self.provider.stream(request)
        produced = 0
        try:
            async for chunk in upstream:
                if chunk.usage is not None:
                    self.usage.record_usage(chunk.usage)
                if chunk.text:
                    produced += len(chunk.text)
                    self.generated_chars += len(chunk.text)
                yield chunk
        finally:
            close = getattr(upstream, 'aclose', None)
            if close is not None:
                await close()
            if span is not None:
                span.end()
        await self.observe('model.after', {'output_chars': produced})

    async def execute_tool(self, context: ExecutionContext, definition: ToolDefinition,
                           call: dict):
        async def invoke():
            return await self.tool_executor.execute(context, call['name'], call['parsed'])

        telemetry = get_telemetry('uai-runtime')
        with telemetry.span('tool.execute', {
            'run_id': str(context.run_id),
            'tool_id': definition.id,
            'risk_level': definition.risk_level,
            'executor': definition.executor,
        }):
            if self.execution_journal is None:
                return await invoke()
            request = build_execution_request(context, definition, call['parsed'],
                                              tool_call_id=call['id'])
            return await DurableToolRunner(self.execution_journal, self.audit_log).run(request, invoke)

    def check_generated_limit(self) -> None:
        if self.generated_chars > self.max_output_chars:
            raise OutputLimitError


def _json_text(value) -> str:
    try:
        return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError):
        raise StrategyError('tool_result_invalid') from None


class ExecutionEngine:
    """Owns the run lifecycle shared by every strategy."""

    def __init__(self, *, host_output_mode: OutputMode = OutputMode.DIRECT):
        self.host_output_mode = host_output_mode

    def run(self, context: ExecutionContext, strategy: ExecutionStrategy, pipeline,
            hooks: HookDispatcher) -> AsyncIterator[RuntimeEvent]:
        return self._execute(context, strategy, pipeline, hooks)

    async def _execute(self, context: ExecutionContext, strategy: ExecutionStrategy,
                       pipeline, hooks: HookDispatcher) -> AsyncIterator[RuntimeEvent]:
        def event(kind: RuntimeEventType, payload: dict) -> RuntimeEvent:
            return RuntimeEvent(event_type=kind, run_id=context.run_id,
                                correlation_id=context.correlation_id, payload=payload)

        def observation(kind, payload):
            return LifecycleEvent(event_type=kind, run_id=context.run_id,
                                  correlation_id=context.correlation_id, payload=payload)

        async def observe(kind, payload):
            await hooks.emit(observation(kind, payload))

        async def observed_event(kind, payload):
            item = event(kind, payload)
            await hooks.emit(LifecycleEvent.from_runtime(item))
            return item

        metrics = {'message_count': len(context.model_input.messages),
                   'input_chars': sum(len(m.content) for m in context.model_input.messages)
                                  + len(context.model_input.system_prompt)}
        started = event('agent.started', {})
        terminal = False
        text = ''
        usage = UsageAccumulator()
        try:
            # Preserve the public v1 first frame even for very short deadlines.
            yield started
            try:
                async with asyncio.timeout(context.limits.duration_seconds):
                    await hooks.emit(observation('request.received', metrics))
                    await hooks.emit(observation('request.authorized', {}))
                    await hooks.emit(LifecycleEvent.from_runtime(started))
                    await observe('context.building', {})
                    context = await pipeline.apply('before_model', context)
                    budget = RunBudget.from_limits(context.limits, context.model_definition)
                    budget.check_context(
                        context.model_input.system_prompt,
                        *(message.content for message in context.model_input.messages),
                        json.dumps(context.assistant.structured_output, sort_keys=True)
                        if context.assistant is not None and context.assistant.structured_output else '')
                    await observe('context.ready', {
                        'message_count': len(context.model_input.messages),
                        'input_chars': sum(len(m.content) for m in context.model_input.messages)
                                       + len(context.model_input.system_prompt)})
                    mode = effective_mode(
                        self.host_output_mode,
                        context.assistant.output_mode if context.assistant is not None else OutputMode.DIRECT,
                        context.assistant is not None and context.assistant.structured_output is not None)
                    services = ExecutionServices(
                        provider=strategy.provider,
                        model_definition=strategy.model_definition,
                        budget=budget,
                        usage=usage,
                        max_output_chars=context.limits.max_output_chars,
                        output_mode=mode,
                        observe=observe,
                        run_id=str(context.run_id),
                        tool_executor=getattr(strategy, 'tool_executor', None),
                        execution_journal=getattr(strategy, 'execution_journal', None),
                        audit_log=getattr(strategy, 'audit_log', None),
                    )

                    upstream = strategy.stream(context, services)

                    async def guard(value: str) -> OutputValidationResult:
                        validated = await pipeline.apply('after_model', context.with_output(value))
                        return OutputValidationResult(text=validated.model_output)

                    publisher = OutputPublisher(max_chars=context.limits.max_output_chars)
                    publication = publisher.stream(upstream, guard, mode)
                    try:
                        async for accepted in publication:
                            text += accepted
                            yield await observed_event('response.delta', {'text': accepted})
                    finally:
                        await publication.aclose()
                        close = getattr(upstream, 'aclose', None)
                        if close is not None:
                            await close()
                    usage.record_text(text)
                    budget.check_tokens(usage)
                citations = context.working_memory.read('citations')
                result = event('response.completed', {'text': text, 'usage': usage.value(),
                                                       'citations': citations if isinstance(citations, list) else []})
            except OutputLimitError:
                result = event('agent.failed', {'code': 'output_limit'})
            except OutputRejectedError as exc:
                result = event('agent.failed', {'code': str(exc) or 'output_rejected'})
            except StrategyError as exc:
                result = event('agent.failed', {'code': exc.code})
            except ToolExecutionError:
                result = event('agent.failed', {'code': 'tool_failed'})
            except DirectiveError:
                result = event('agent.failed', {'code': 'directive_failed'})
            except TimeoutError:
                result = event('agent.failed', {'code': 'execution_timeout'})
            except ProviderError:
                result = event('agent.failed', {'code': 'provider_error'})
            except BudgetExceeded as exc:
                result = event('agent.failed', {'code': exc.code})
            await hooks.emit(LifecycleEvent.from_runtime(result))
            terminal = True
            yield result
        except (asyncio.CancelledError, GeneratorExit) as exc:
            if not terminal:
                await observe('agent.cancelled', {
                    'reason': 'cancelled' if isinstance(exc, asyncio.CancelledError) else 'closed'})
            raise
