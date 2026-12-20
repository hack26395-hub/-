import asyncio
import random
from typing import Optional


class HumanPacer:
    def __init__(self, seed: Optional[int] = None) -> None:
        self._rng = random.Random(seed)

    def pick_delay(self, min_s: float, max_s: float) -> float:
        low = max(0.0, min(min_s, max_s))
        high = max(low, max(min_s, max_s))
        mode = (low + high) / 2.0
        return round(self._rng.triangular(low, high, mode), 2)

    async def sleep_jitter(self, min_s: float, max_s: float, stop_event: asyncio.Event) -> bool:
        delay = self.pick_delay(min_s, max_s)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=delay)
            return False
        except asyncio.TimeoutError:
            return True

    async def backoff_sleep(self, attempt: int, stop_event: asyncio.Event) -> bool:
        base = min(180.0, (2 ** max(0, attempt)) * 4.0)
        jitter = self._rng.uniform(1.0, 6.0)
        return await self.sleep_jitter(base, base + jitter, stop_event)
        
