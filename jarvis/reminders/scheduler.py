# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L26-108 class ReminderScheduler
#   L27-44 __init__
#   L46-52 start
#   L54-58 stop
#   L60-66 _run
#   L68-79 tick: Deliver everything due at `now`; returns what was delivered.
#   L81-108 _deliver
# ==== END FILE MAP ====
"""Delivers reminders when they come due: laptop toast, phone push, then Jarvis speaks it (on_due)."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta
from typing import Callable

from jarvis.reminders import notify, store

log = logging.getLogger(__name__)

SNOOZE_MINUTES = 10


class ReminderScheduler:
    def __init__(
        self,
        on_due: Callable[[dict], None],
        *,
        clock: Callable[[], datetime] | None = None,
        notify_laptop: Callable[..., bool] | None = None,
        notify_phone: Callable[..., bool] | None = None,
        interval: float = 5.0,
    ):
        self.on_due = on_due
        self.clock = clock or (lambda: datetime.now().astimezone())
        self.notify_laptop = notify_laptop or notify.notify_laptop
        self.notify_phone = notify_phone or notify.notify_phone
        self.interval = interval
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._started_at: datetime | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._started_at = self.clock()
        self._thread = threading.Thread(target=self._run, name="reminders", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=self.interval + 1)
            self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:
                log.exception("reminder check failed")
            self._stop.wait(self.interval)

    def tick(self, now: datetime | None = None) -> list[dict]:
        """Deliver everything due at `now`; returns what was delivered."""
        with self._lock:
            now = now or self.clock()
            started = self._started_at or now
            delivered = []
            for item in store.due_now(now):
                # due before Jarvis started (laptop off / asleep): deliver once, marked as missed
                item["missed"] = item["due_dt"] < started - timedelta(seconds=30)
                self._deliver(item, now)
                delivered.append(item)
            return delivered

    def _deliver(self, item: dict, now: datetime) -> None:
        text = item["text"]
        if item["missed"]:
            text = f"{text} (missed at {item['due_dt'].strftime('%H:%M')})"
        item["message"] = text
        reminder_id = item["id"]

        def snooze() -> None:
            if item["repeat"]:  # keep the series on schedule; the snooze is a one-off copy
                store.add(item["text"], self.clock() + timedelta(minutes=SNOOZE_MINUTES))
            else:
                store.snooze(reminder_id, SNOOZE_MINUTES, now=self.clock())

        def mark_done() -> None:
            # delivery already marked it done (or advanced a repeating one; doing that again would skip one)
            if not item["repeat"]:
                store.done(reminder_id)

        for name, send in (
            ("laptop", lambda: self.notify_laptop("Jarvis reminder", text, on_snooze=snooze, on_done=mark_done)),
            ("phone", lambda: self.notify_phone("Jarvis reminder", text)),
            ("voice", lambda: self.on_due(item)),
        ):
            try:
                send()
            except Exception:
                log.exception("reminder %s delivery failed", name)
        store.done(reminder_id, now=now)
