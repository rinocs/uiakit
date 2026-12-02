"""Bounded output publication. Direct streams early; strict releases only accepted text."""
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum


class OutputMode(StrEnum):
    DIRECT = 'direct'
    WINDOWED = 'windowed'
    STRICT = 'strict'

    @property
    def rank(self) -> int:
        return {'direct': 0, 'windowed': 1, 'strict': 2}[self.value]


def effective_mode(host: OutputMode, assistant: OutputMode = OutputMode.DIRECT,
                   structured: bool = False) -> OutputMode:
    """Deployment policy wins; schema validation always needs the complete output."""
    if structured:
        return OutputMode.STRICT
    return host if host.rank >= assistant.rank else assistant


class OutputLimitError(Exception):
    pass


class OutputRejectedError(Exception):
    pass


@dataclass(frozen=True)
class OutputValidationResult:
    text: str


OutputGuard = Callable[[str], Awaitable[OutputValidationResult]]


@dataclass(frozen=True)
class OutputPublisher:
    """Publishes accepted text only within configured bounds.

    Windowed keeps an overlap tail for the next validation window. A pattern that
    starts in an already released window and ends in the overlap can still leak
    its released prefix; use strict mode where prevention is required.
    """
    max_chars: int
    window_chars: int = 1024
    overlap_chars: int = 128

    def __post_init__(self):
        if (self.max_chars <= 0 or self.window_chars <= 0
                or not 0 <= self.overlap_chars < self.window_chars):
            raise ValueError('invalid_output_publisher')

    async def stream(self, chunks: AsyncIterator[str], guard: OutputGuard,
                     mode: OutputMode) -> AsyncIterator[str]:
        if mode is OutputMode.DIRECT:
            async for text in self._direct(chunks, guard):
                yield text
        elif mode is OutputMode.WINDOWED:
            async for text in self._windowed(chunks, guard):
                yield text
        else:
            yield await self._strict(chunks, guard)

    async def _direct(self, chunks, guard):
        parts = []
        size = 0
        async for chunk in chunks:
            size += len(chunk)
            if size > self.max_chars:
                raise OutputLimitError
            parts.append(chunk)
            yield chunk
        text = ''.join(parts)
        await guard(text)

    async def _windowed(self, chunks, guard):
        buffer = ''
        released = 0
        async for chunk in chunks:
            if released + len(buffer) + len(chunk) > self.max_chars:
                raise OutputLimitError
            buffer += chunk
            while len(buffer) >= self.window_chars:
                window = buffer[:self.window_chars]
                accepted = await guard(window)
                if accepted.text != window:
                    raise OutputRejectedError('transformation_requires_strict')
                cut = self.window_chars - self.overlap_chars
                yield window[:cut]
                released += cut
                buffer = buffer[cut:]
        if released + len(buffer) > self.max_chars:
            raise OutputLimitError
        if buffer:
            accepted = await guard(buffer)
            if accepted.text != buffer:
                raise OutputRejectedError('transformation_requires_strict')
            yield buffer

    async def _strict(self, chunks, guard) -> str:
        buffer = ''
        async for chunk in chunks:
            if len(buffer) + len(chunk) > self.max_chars:
                raise OutputLimitError
            buffer += chunk
        accepted = (await guard(buffer)).text
        if len(accepted) > self.max_chars:
            raise OutputLimitError
        return accepted
