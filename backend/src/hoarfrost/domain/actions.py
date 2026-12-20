"""Pure action confirmation state machine and summary helpers (L8, E28)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict

from hoarfrost.domain.errors import DomainError


class ActionStatus(StrEnum):
    """Lifecycle status for a household action item."""

    PENDING = "pending"
    DONE = "done"
    SKIPPED = "skipped"


class InvalidTransition(DomainError):
    """Raised when attempting an illegal status change (e.g. done <-> skipped)."""


class ActionSummary(BaseModel):
    """Text-friendly counts summarizing action completion for a night."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    total: int
    done: int
    skipped: int
    pending: int


def transition_action(current: ActionStatus, target: ActionStatus) -> tuple[ActionStatus, bool]:
    """Validate an action status transition.

    Returns ``(new_status, changed)``. Re-sending the same status is an idempotent no-op
    (``changed=False``). Switching between ``done`` and ``skipped`` raises ``InvalidTransition``.
    """
    if current == target:
        return current, False
    if current == ActionStatus.PENDING and target in {ActionStatus.DONE, ActionStatus.SKIPPED}:
        return target, True
    raise InvalidTransition(f"Cannot transition action from '{current}' to '{target}'")


def summarize_actions(actions: Sequence[Mapping[str, Any]]) -> ActionSummary:
    """Compute total, done, skipped, and pending counts across an action list."""
    done = 0
    skipped = 0
    pending = 0
    for action in actions:
        status = str(action.get("status", ActionStatus.PENDING))
        if status == ActionStatus.DONE:
            done += 1
        elif status == ActionStatus.SKIPPED:
            skipped += 1
        else:
            pending += 1
    return ActionSummary(total=len(actions), done=done, skipped=skipped, pending=pending)
