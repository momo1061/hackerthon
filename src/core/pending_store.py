"""In-memory store for actions that wait for user confirmation."""

from __future__ import annotations

import copy
import hmac
import threading
from collections import OrderedDict
from dataclasses import dataclass

from src.guardrail.schemas import ActionRequest, PolicyDecision

MAX_PENDING = 256


@dataclass(frozen=True)
class PendingAction:
    action: ActionRequest
    decision: PolicyDecision


class PendingStore:
    """Holds at most one pending action per request_id; the oldest entries are evicted first."""

    def __init__(self, max_items: int = MAX_PENDING):
        self._max_items = max_items
        self._items: OrderedDict[str, PendingAction] = OrderedDict()
        self._lock = threading.Lock()

    def put(self, action: ActionRequest, decision: PolicyDecision) -> None:
        # Deep copy so later changes to the caller's dicts cannot alter the stored action.
        entry = PendingAction(copy.deepcopy(action), decision)
        with self._lock:
            self._items.pop(action.request_id, None)
            self._items[action.request_id] = entry
            while len(self._items) > self._max_items:
                self._items.popitem(last=False)

    def get(self, request_id: str) -> PendingAction | None:
        with self._lock:
            return self._items.get(request_id)

    def discard(self, request_id: str) -> None:
        with self._lock:
            self._items.pop(request_id, None)

    def take_if_hash(self, request_id: str, action_hash: str) -> PendingAction | None:
        """Atomically remove and return the entry if its hash matches, so it is confirmed only once."""
        with self._lock:
            entry = self._items.get(request_id)
            if entry is None or not hmac.compare_digest(
                entry.decision.action_hash.encode(), action_hash.encode()
            ):
                return None
            del self._items[request_id]
            return entry
