import asyncio
import random
from typing import Optional


class HumanPacer:
    def __init__(self, seed: Optional[int] = None) -> None:
        self._rng = random.Random(seed)

    def pick_delay(self, min_s: float, max_s: float) -> float:
        mode = (min_s + max_s) / 2.0
        return round(self._rng.triangular(min_s, max_s, mode), 2)

    async def sleep_jitter(self, min_s: float, max_s: float, stop_event: asyncio.Event) -> bool:
        delay = self.pick_delay(min_s, max_s)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=delay)
            return False
        except asyncio.TimeoutError:
            return True

    async def backoff_sleep(self, attempt: int, stop_event: asyncio.Event) -> bool:
        base = min(120.0, (2 ** attempt) * 3.0)
        jitter = self._rng.uniform(0.5, 3.0)
        return await self.sleep_jitter(base, base + jitter, stop_event)
        
