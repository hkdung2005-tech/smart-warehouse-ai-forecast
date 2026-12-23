"""Đối tượng giả cho PostgreSQL và RabbitMQ, dùng chung cho unit test."""
from contextlib import asynccontextmanager
from datetime import datetime, timezone

NOW = datetime(2026, 12, 23, 10, 0, tzinfo=timezone.utc)


class Conn:
    """Mỗi lần gọi lấy lần lượt một phần tử trong results; phần tử là Exception thì ném ra."""

    def __init__(self, *results):
        self.results = list(results)

    def _next(self):
        value = self.results.pop(0) if self.results else None
        if isinstance(value, BaseException):
            raise value
        return value

    async def fetchrow(self, *args):
        return self._next()

    async def fetchval(self, *args):
        return self._next()

    async def fetch(self, *args):
        return self._next() or []

    async def execute(self, *args):
        return self._next()

    @asynccontextmanager
    async def transaction(self):
        yield


class Pool:
    def __init__(self, conn):
        self.conn = conn
        self.closed = False

    @asynccontextmanager
    async def acquire(self):
        yield self.conn

    async def close(self):
        self.closed = True


class Rabbit:
    def __init__(self, error=None):
        self.error, self.published, self.queues = error, [], []
        self.default_exchange = self

    @asynccontextmanager
    async def channel(self, **kwargs):
        yield self

    async def declare_queue(self, name, **kwargs):
        self.queues.append(name)

    async def publish(self, message, routing_key, mandatory=False):
        if self.error:
            raise self.error
        self.published.append(routing_key)

    async def close(self):
        pass
