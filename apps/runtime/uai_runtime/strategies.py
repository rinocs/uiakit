"""Built-in execution strategies. They yield user text only; the engine publishes."""
import json
from collections.abc import AsyncIterator, Callable

from uai_core.capabilities import ModelDefinition
from uai_core.context import ExecutionContext
from uai_core.output import OutputLimitError
from uai_core.providers import ModelProvider, ProviderError
from uai_core.tools import ToolDefinition

from .execution import ExecutionServices, ExecutionStrategy, StrategyError, _json_text


def _reject_constant(value: str):
    raise ValueError('non_finite_tool_arguments')


def available_tools(context: ExecutionContext,
                    catalog: list[ToolDefinition]) -> dict[str, ToolDefinition]:
    assistant = context.assistant
    if assistant is None:
        return {}
    allowed = {}
    for definition in catalog:
        connectors = {permission for permission in definition.permissions
                      if permission.startswith('connector:')}
        required = (definition.permissions - connectors) | {'tools:execute'}
        if (definition.id in assistant.tools and definition.id in context.authority.allowed_tool_ids
                and required <= context.authority.scopes and definition.risk_level == 'read_only'
                and definition.executor in ('builtin', 'http', 'isolated')):
            allowed[definition.id] = definition
    return allowed


def tool_specs(tools: dict[str, ToolDefinition]) -> list[dict]:
    return [{'type': 'function',
             'function': {'name': definition.id, 'description': definition.description,
                          'parameters': definition.input_schema}}
            for definition in tools.values()]


class ChatStrategy(ExecutionStrategy):
    def __init__(self, provider: ModelProvider, model_definition: ModelDefinition):
        self.provider = provider
        self.model_definition = model_definition

    async def stream(self, context: ExecutionContext,
                     services: ExecutionServices) -> AsyncIterator[str]:
        request = context.model_input
        if context.assistant is not None and context.assistant.structured_output is not None:
            request = request.model_copy(update={'structured_output': context.assistant.structured_output})
        produced = False
        stream = services.model_stream(request)
        try:
            async for chunk in stream:
                if chunk.text:
                    produced = True
                    yield chunk.text
        finally:
            await stream.aclose()
        if not produced:
            raise ProviderError('empty_output')


class ToolCallingStrategy(ExecutionStrategy):
    def __init__(self, provider: ModelProvider, model_definition: ModelDefinition,
                 available: dict[str, ToolDefinition], tool_executor,
                 execution_journal=None, audit_log=None):
        self.provider = provider
        self.model_definition = model_definition
        self.available = available
        self.tool_executor = tool_executor
        self.execution_journal = execution_journal
        self.audit_log = audit_log

    async def stream(self, context: ExecutionContext,
                     services: ExecutionServices) -> AsyncIterator[str]:
        assistant = context.assistant
        raw_messages = [{'role': 'system', 'content': context.model_input.system_prompt}]
        raw_messages += [m.model_dump() for m in context.model_input.messages]
        specs = tool_specs(self.available)
        for _ in range(16):
            services.budget.start_step()
            services.budget.check_context(
                json.dumps(raw_messages, sort_keys=True),
                json.dumps(specs, sort_keys=True),
                json.dumps(assistant.structured_output, sort_keys=True)
                if assistant.structured_output else '')
            turn_text = ''
            deltas: dict[int, dict] = {}
            request = context.model_input.model_copy(update={
                'provider_messages': tuple(raw_messages), 'tools': tuple(specs),
                'structured_output': assistant.structured_output})
            stream = services.model_stream(request)
            try:
                async for chunk in stream:
                    if chunk.text:
                        turn_text += chunk.text
                        if services.generated_chars > context.limits.max_output_chars:
                            raise OutputLimitError
                    for delta in chunk.tool_calls:
                        entry = deltas.setdefault(delta.index, {'id': '', 'name': '', 'arguments': ''})
                        if delta.id:
                            if entry['id'] and entry['id'] != delta.id:
                                raise StrategyError('tool_call_invalid')
                            entry['id'] = delta.id
                        if delta.name:
                            entry['name'] += delta.name
                        entry['arguments'] += delta.arguments
            finally:
                await stream.aclose()
            services.usage.record_text(turn_text)
            services.budget.check_tokens(services.usage)
            if not deltas:
                if not turn_text:
                    raise ProviderError('empty_output')
                yield turn_text
                return
            calls = self._parse_calls(deltas)
            services.budget.consume_tool_calls(len(calls))
            raw_messages.append({
                'role': 'assistant', 'content': turn_text or None,
                'tool_calls': [{'id': call['id'], 'type': 'function',
                                'function': {'name': call['name'],
                                             'arguments': call['arguments']}}
                               for call in calls]})
            for call in calls:
                result = await services.execute_tool(context, self.available[call['name']], call)
                raw_messages.append({'role': 'tool', 'tool_call_id': call['id'],
                                     'content': _json_text(result)})
        raise StrategyError('step_limit')

    def _parse_calls(self, deltas: dict[int, dict]) -> list[dict]:
        calls = []
        for index in sorted(deltas):
            entry = deltas[index]
            if not entry['id'] or not entry['name']:
                raise StrategyError('tool_call_invalid')
            if entry['name'] not in self.available:
                raise StrategyError('tool_not_authorized')
            arguments = entry['arguments'] or '{}'
            try:
                parsed = json.loads(arguments, parse_constant=_reject_constant)
            except (TypeError, ValueError):
                raise StrategyError('tool_call_invalid') from None
            if not isinstance(parsed, dict):
                raise StrategyError('tool_call_invalid')
            calls.append({'id': entry['id'], 'name': entry['name'],
                          'arguments': arguments, 'parsed': parsed})
        if not calls:
            raise StrategyError('tool_call_invalid')
        return calls
