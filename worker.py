import asyncio
from typing import Awaitable, Callable, Dict, List

from anti_ban import HumanPacer
from config import SETTINGS
from storage import StateStore

NotifyFn = Callable[[str], Awaitable[None]]


class SquadOrchestrator:
    def __init__(self, store: StateStore, notify: NotifyFn) -> None:
        self.store = store
        self.notify = notify
        self.pacer = HumanPacer()
        self.stop_event = asyncio.Event()
        self._task: asyncio.Task | None = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        if self.is_running:
            return
        self.stop_event.clear()
        state = self.store.load_state()
        state["running"] = True
        self.store.save_state(state)
        self._task = asyncio.create_task(self._watch_loop())

    async def stop(self) -> None:
        self.stop_event.set()
        if self._task:
            await self._task
        state = self.store.load_state()
        state["running"] = False
        self.store.save_state(state)

    async def _watch_loop(self) -> None:
        """يراقب الحسابات المرفوعة ويرسل إشعاراً فور وصول أي حساب إلى لفل 10."""
        while not self.stop_event.is_set():
            accounts = self.store.load_accounts()
            state = self.store.load_state()
            notified = set(state.get("notified_level10", []))
            levels = dict(state.get("levels", {}))
            matches = dict(state.get("matches_done", {}))
            statuses = dict(state.get("status_map", {}))

            newly_reached: List[str] = []
            for acc in accounts:
                uid = str(acc.get("uid"))
                lvl = int(acc.get("level", 1))
                m = int(acc.get("matches", 0))
                st = str(acc.get("status", "ready"))

                levels[uid] = lvl
                matches[uid] = m
                statuses[uid] = st

                if lvl >= SETTINGS.target_level and uid not in notified:
                    notified.add(uid)
                    newly_reached.append(uid)

            state["levels"] = levels
            state["matches_done"] = matches
            state["status_map"] = statuses
            state["notified_level10"] = sorted(notified)
            self.store.save_state(state)

            if newly_reached:
                await self.notify(
                    f"🎉 حساباتك وصلت للفل {SETTINGS.target_level}:\n"
                    + "\n".join(f"• {u}" for u in newly_reached)
                )

            if not await self.pacer.sleep_jitter(
                SETTINGS.match_jitter_min, SETTINGS.match_jitter_max, self.stop_event
            ):
                break
                
