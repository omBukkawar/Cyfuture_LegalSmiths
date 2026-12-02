"""Runs a blocking AI pipeline with a hard time limit."""
import concurrent.futures
from typing import Any, Callable

# A shared pool, so a timed-out pipeline finishes in the background instead of
# making the caller wait for it (which `with ThreadPoolExecutor()` would do on exit).
_pool = concurrent.futures.ThreadPoolExecutor(max_workers=16, thread_name_prefix="pipeline")


def run_with_timeout(func: Callable[..., Any], timeout: float, *args: Any) -> Any:
    """Raises concurrent.futures.TimeoutError as soon as `timeout` seconds have passed."""
    future = _pool.submit(func, *args)
    try:
        return future.result(timeout=timeout)
    except concurrent.futures.TimeoutError:
        future.cancel()  # Only has an effect if it was still queued
        raise
