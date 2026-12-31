"""All attempts for one question share a deadline."""
import time

import httpx


class GaveUp(Exception):
    pass


class BudgetExhausted(Exception):
    pass


def call(send, cfg):
    deadline = time.monotonic() + cfg["DEADLINE_S"]
    delay = cfg["BACKOFF_BASE_S"]
    for attempt in range(cfg["MAX_ATTEMPTS"]):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        retry_after = 0
        try:
            response = send(remaining)
        except httpx.TransportError:
            # The server may have finished before the connection dropped. Reuse the key.
            pass
        else:
            if response.status_code == 200:
                return response
            if response.status_code not in (409, 429, 502, 503):
                raise GaveUp(f"tax-model returned {response.status_code}")
            hint = response.headers.get("Retry-After", "")
            if hint.isdecimal():
                retry_after = int(hint)

        wait = max(retry_after, min(delay, cfg["BACKOFF_CAP_S"]))
        if attempt + 1 == cfg["MAX_ATTEMPTS"] or wait >= deadline - time.monotonic():
            break
        time.sleep(wait)
        delay *= 2
    raise GaveUp("tax-model attempt or time limit reached")
