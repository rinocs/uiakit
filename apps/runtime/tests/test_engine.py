import asyncio

import pytest
from uuid import uuid4

from uai_core.capabilities import ModelDefinition
from uai_core.context import ExecutionAuthority, ExecutionContext, ExecutionLimits
from uai_core.directives import Directive, DirectiveRegistry
from uai_core.models import Message, ModelInput
from uai_core.output import OutputMode
from uai_core.providers import ProviderError
from uai_runtime.execution import ExecutionEngine
from uai_runtime.hooks import HookRegistry


def context():
    model = ModelDefinition(id='test', capabilities={'chat', 'streaming'})
    return ExecutionContext(run_id=uuid4(), correlation_id=uuid4(),
                            authority=ExecutionAuthority(principal_id='operator'), limits=ExecutionLimits(),
                            model_input=ModelInput(model='test', system_prompt='helpful', messages=(
                                Message(role='user', content='hello'),)),
                            model_definition=model)


class Redact(Directive):
    async def after_model(self, ctx):
        return ctx.with_output('safe')


class Strategy:
    def __init__(self, chunks, error=None):
        self.chunks, self.error = chunks, error
        self.provider = object()
        self.model_definition = None

    async def stream(self, ctx, services):
        for chunk in self.chunks:
            yield chunk
        if self.error:
            raise self.error


def events(strategy, mode=OutputMode.STRICT, registry=None):
    async def run():
        return [event async for event in ExecutionEngine(host_output_mode=mode).run(
            context(), strategy, (registry or DirectiveRegistry()).build(), HookRegistry().snapshot())]
    return asyncio.run(run())


def test_strict_publication_uses_after_model_result_and_one_terminal():
    registry = DirectiveRegistry()
    registry.register(Redact('redact'), mandatory=True)
    result = events(Strategy(['secret']), registry=registry)
    assert [event.event_type for event in result] == [
        'agent.started', 'response.delta', 'response.completed']
    assert result[1].payload.text == 'safe'
    assert result[2].payload.text == 'safe'
    assert all('secret' not in event.model_dump_json() for event in result)


def test_strategy_failure_has_one_terminal_and_no_completed():
    result = events(Strategy(['partial'], ProviderError('upstream_interrupted')), mode=OutputMode.DIRECT)
    assert [event.event_type for event in result] == [
        'agent.started', 'response.delta', 'agent.failed']
    assert result[-1].payload.code == 'provider_error'


class Explode(Directive):
    async def after_model(self, ctx):
        raise RuntimeError('boom')


class SlowGuard(Directive):
    def __init__(self, name: str):
        super().__init__(name, timeout_seconds=0.01)

    async def after_model(self, ctx):
        await asyncio.sleep(1)
        return ctx


def test_guard_exception_fails_closed_without_output():
    registry = DirectiveRegistry()
    registry.register(Explode('explode'), mandatory=True)
    result = events(Strategy(['secret']), registry=registry)
    assert [event.event_type for event in result] == ['agent.started', 'agent.failed']
    assert result[-1].payload.code == 'directive_failed'
    assert all('secret' not in event.model_dump_json() for event in result)


def test_guard_timeout_fails_closed_without_output():
    registry = DirectiveRegistry()
    registry.register(SlowGuard('slow'), mandatory=True)
    result = events(Strategy(['secret']), registry=registry)
    assert [event.event_type for event in result] == ['agent.started', 'agent.failed']
    assert result[-1].payload.code == 'directive_failed'


def test_cancellation_while_strict_buffering_closes_strategy():
    closed = asyncio.Event()

    class SlowStrategy(Strategy):
        async def stream(self, ctx, services):
            try:
                yield 'buffered'
                await asyncio.Event().wait()
            finally:
                closed.set()

    async def run():
        stream = ExecutionEngine(host_output_mode=OutputMode.STRICT).run(
            context(), SlowStrategy([]), DirectiveRegistry().build(), HookRegistry().snapshot())
        assert (await stream.__anext__()).event_type == 'agent.started'
        pending = asyncio.create_task(stream.__anext__())
        await asyncio.sleep(0.01)
        pending.cancel()
        with pytest.raises(asyncio.CancelledError):
            await pending
        await stream.aclose()

    asyncio.run(run())
    assert closed.is_set()


def test_windowed_transformation_fails_closed_after_released_prefix():
    registry = DirectiveRegistry()
    registry.register(Redact('redact'), mandatory=True)
    result = events(Strategy(['abcdSECRET']), mode=OutputMode.WINDOWED, registry=registry)
    assert [event.event_type for event in result] == ['agent.started', 'agent.failed']
    assert result[-1].payload.code == 'transformation_requires_strict'
