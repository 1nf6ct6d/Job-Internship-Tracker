import time
from typing import Callable, TypeVar

T = TypeVar("T")


def run_with_retry(
    *,
    action: Callable[[], T],
    attempts: int,
    initial_delay_sec: float,
    backoff_factor: float,
) -> T:
    last_error: Exception | None = None
    delay = max(initial_delay_sec, 0.0)

    for attempt in range(1, max(attempts, 1) + 1):
        try:
            return action()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt >= attempts:
                break
            if delay > 0:
                time.sleep(delay)
                delay *= backoff_factor if backoff_factor > 0 else 1

    if last_error is None:
        raise RuntimeError("run_with_retry failed without captured exception")
    raise last_error

