"""Unit tests for action confirmation state machine (E28)."""

from __future__ import annotations

import pytest
from hoarfrost.domain.actions import (
    ActionStatus,
    InvalidTransition,
    summarize_actions,
    transition_action,
)


@pytest.mark.parametrize(
    ("current", "target", "expected_status", "expected_changed"),
    [
        (ActionStatus.PENDING, ActionStatus.DONE, ActionStatus.DONE, True),
        (ActionStatus.PENDING, ActionStatus.SKIPPED, ActionStatus.SKIPPED, True),
        (ActionStatus.DONE, ActionStatus.DONE, ActionStatus.DONE, False),
        (ActionStatus.SKIPPED, ActionStatus.SKIPPED, ActionStatus.SKIPPED, False),
    ],
)
def test_valid_transitions(
    current: ActionStatus,
    target: ActionStatus,
    expected_status: ActionStatus,
    expected_changed: bool,
) -> None:
    status, changed = transition_action(current, target)
    assert status == expected_status
    assert changed is expected_changed


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (ActionStatus.DONE, ActionStatus.SKIPPED),
        (ActionStatus.SKIPPED, ActionStatus.DONE),
        (ActionStatus.DONE, ActionStatus.PENDING),
        (ActionStatus.SKIPPED, ActionStatus.PENDING),
    ],
)
def test_invalid_transitions_raise(current: ActionStatus, target: ActionStatus) -> None:
    with pytest.raises(InvalidTransition):
        transition_action(current, target)


def test_summarize_actions_counts() -> None:
    summary = summarize_actions(
        [
            {"action_id": "a1", "status": "done"},
            {"action_id": "a2", "status": "done"},
            {"action_id": "a3", "status": "skipped"},
            {"action_id": "a4", "status": "pending"},
        ]
    )
    assert summary.total == 4
    assert summary.done == 2
    assert summary.skipped == 1
    assert summary.pending == 1
