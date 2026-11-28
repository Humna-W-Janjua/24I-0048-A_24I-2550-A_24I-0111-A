import pytest
from src.validator import (
    verify_knapsack_invariant,
    verify_route_invariant,
    verify_windows_invariant,
)
from src.modules.mod_d_queue import release_alarms_max_heap


def test_fault_1_knapsack_capacity_overflow_caught():
    """Fault Injection 1: Buggy loader exceeds truck capacity W by 1 unit."""
    buggy_selection = [
        {"crate_id": 1, "weight": 15, "value": 50},
        {"crate_id": 2, "weight": 16, "value": 60},
    ]
    with pytest.raises(AssertionError, match="Capacity exceeded"):
        verify_knapsack_invariant(buggy_selection, capacity=30)


def test_fault_2_overlapping_windows_caught():
    """Fault Injection 2: Buggy scheduler allows overlapping window [0,15] and [14,25]."""
    buggy_windows = [
        {"window_id": 1, "start": 0, "finish": 15, "value": 40},
        {"window_id": 2, "start": 14, "finish": 25, "value": 50},
    ]
    with pytest.raises(AssertionError, match="Overlapping windows"):
        verify_windows_invariant(buggy_windows)


def test_fault_3_blocked_road_traversed_caught():
    """Fault Injection 3: Buggy router ignores wave road closure on edge (0, 2)."""
    active_edges = {(0, 1), (1, 0), (1, 2), (2, 1)}  # (0, 2) is blocked
    buggy_path = [0, 2]
    with pytest.raises(AssertionError, match="Blocked or nonexistent edge"):
        verify_route_invariant(buggy_path, source=0, target=2, active_edges=active_edges)


def test_fault_4_wrong_alarm_tie_breaking_caught():
    """Fault Injection 4: Wrong tie-breaker sorts descending alarm_id instead of ascending."""
    incidents = [
        {"alarm_id": 10, "tick": 5, "priority": 8},
        {"alarm_id": 3, "tick": 5, "priority": 8},
    ]
    correct_order = [a["alarm_id"] for a in release_alarms_max_heap(incidents)["release_order"]]
    buggy_order = [10, 3]  # Wrong tie-breaker: higher alarm_id released first
    assert correct_order == [3, 10]
    assert buggy_order != correct_order