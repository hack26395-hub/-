import asyncio
from typing import Awaitable, Callable, List

from anti_ban import HumanPacer
from config import SETTINGS
from storage import StateStore, utc_now_iso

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
            try:
                await self._task
            except Exception:
                pass
        state = self.store.load_state()
        state["running"] = False
        self.store.save_state(state)

    async def _watch_loop(self) -> None:
        consecutive_errors = 0
        while not self.stop_event.is_set():
            try:
                accounts = self.store.load_accounts()
                state = self.store.load_state()

                notified = set(state.get("notified_level10", []))
                levels = dict(state.get("levels", {}))
                matches = dict(state.get("matches_done", {}))
                statuses = dict(state.get("status_map", {}))

                newly_reached: List[str] = []
                for acc in accounts:
                    uid = str(acc.get("uid", ""))
                    if not uid:
                        continue
                    lvl = int(acc.get("level", 1) or 1)
                    m = int(acc.get("matches", 0) or 0)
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
                state["last_poll_at"] = utc_now_iso()
                self.store.save_state(state)

                if newly_reached:
                    msg = (
                        f"🎉 حساباتك وصلت للفل {SETTINGS.target_level} ({len(newly_reached)}):\n"
                        + "\n".join(f"• {u}" for u in newly_reached[:60])
                    )
                    await self.notify(msg)

                consecutive_errors = 0
                if not await self.pacer.sleep_jitter(
                    SETTINGS.match_jitter_min, SETTINGS.match_jitter_max, self.stop_event
                ):
                    break
            except Exception as exc:
                consecutive_errors += 1
                state = self.store.load_state()
                state["errors"] = int(state.get("errors", 0)) + 1
                self.store.save_state(state)
                if consecutive_errors >= SETTINGS.max_retries_per_step:
                    await self.notify(f"⚠️ تكررت الأخطاء في المراقبة: {exc}")
                if not await self.pacer.backoff_sleep(consecutive_errors, self.stop_event):
                    break
                    
