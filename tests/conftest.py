"""
Shared pytest config.

Parallelism:  pytest -n 4  (set in pytest.ini — 4 xdist workers)
Rate limiting: Semaphore(1) per worker process caps each worker to 1 concurrent
               API call. With 4 workers that's max 4 simultaneous Anthropic calls.
               A small random jitter between tests spreads bursts further.

To run:
  pytest tests/                                  # parallel (default)
  pytest tests/ -n 0                             # sequential (debug)
  pytest tests/test_tm_classifiers.py -n 0 -s   # single test, live output
"""

import asyncio
import random
import pytest

# One semaphore per worker process — serialises calls within the worker.
# Initialised lazily on first use so it's always in the current event loop.
_semaphore: asyncio.Semaphore | None = None


def _get_semaphore() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(1)
    return _semaphore


@pytest.fixture(autouse=True)
async def rate_limit():
    """Serialise API calls per worker and add jitter to spread load across workers."""
    async with _get_semaphore():
        await asyncio.sleep(random.uniform(0.05, 0.3))
        yield
