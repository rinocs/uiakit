import asyncio

import pytest

from uai_core.output import (OutputLimitError, OutputMode, OutputPublisher,
                             OutputValidationResult, effective_mode)


async def chunks(*parts):
    for part in parts:
        yield part


async def allow(value):
    return OutputValidationResult(text=value)


async def reject_secret(value):
    if 'SECRET' in value:
        raise ValueError('rejected')
    return OutputValidationResult(text=value)


def collect(publisher, mode, guard, *parts):
    async def run():
        return [item async for item in publisher.stream(chunks(*parts), guard, mode)]
    return asyncio.run(run())


def test_host_policy_wins_and_structured_output_is_strict():
    assert effective_mode(OutputMode.STRICT, OutputMode.DIRECT) is OutputMode.STRICT
    assert effective_mode(OutputMode.DIRECT, OutputMode.WINDOWED) is OutputMode.WINDOWED
    assert effective_mode(OutputMode.DIRECT, OutputMode.DIRECT, True) is OutputMode.STRICT


def test_direct_streams_before_rejection():
    publisher = OutputPublisher(max_chars=100)
    seen = []

    async def guarded(value):
        seen.append(value)
        if 'SECRET' in value:
            raise ValueError('rejected')
        return allow(value)

    async def run():
        stream = publisher.stream(chunks('safe', ' SECRET'), guarded, OutputMode.DIRECT)
        first = await stream.__anext__()
        second = await stream.__anext__()
        with pytest.raises(ValueError):
            await stream.__anext__()
        return first, second

    assert asyncio.run(run()) == ('safe', ' SECRET')
    assert seen == ['safe SECRET']


def test_strict_rejection_releases_nothing_after_the_fact():
    publisher = OutputPublisher(max_chars=100)
    with pytest.raises(ValueError):
        collect(publisher, OutputMode.STRICT, reject_secret, 'safe', ' SECRET')


def test_windowed_rejects_secret_spanning_retained_overlap():
    publisher = OutputPublisher(max_chars=100, window_chars=8, overlap_chars=4)
    emitted = []

    async def run():
        stream = publisher.stream(chunks('abcdSECR', 'ET'), reject_secret, OutputMode.WINDOWED)
        with pytest.raises(ValueError):
            async for item in stream:
                emitted.append(item)

    asyncio.run(run())
    assert ''.join(emitted) == 'abcd'


def test_strict_preserves_unicode_and_enforces_limit():
    publisher = OutputPublisher(max_chars=5)
    assert collect(publisher, OutputMode.STRICT, allow, 'hé', 'llo') == ['héllo']
    with pytest.raises(OutputLimitError):
        collect(publisher, OutputMode.STRICT, allow, 'héllo!')
