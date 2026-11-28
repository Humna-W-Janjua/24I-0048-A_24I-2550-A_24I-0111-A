def compare_ratios_exact(val1: int, wt1: int, val2: int, wt2: int) -> int:
    """
    Section 4.4: Compares val1/wt1 vs val2/wt2 by exact integer cross-multiplication.
    Returns 1 if ratio 1 > ratio 2, -1 if ratio 1 < ratio 2, 0 if equal.
    """
    if wt1 <= 0 or wt2 <= 0:
        raise ValueError("Crate weights must be strictly positive for ratio comparison.")
    lhs = int(val1) * int(wt2)
    rhs = int(val2) * int(wt1)
    if lhs > rhs:
        return 1
    if lhs < rhs:
        return -1
    return 0


def directed_step_cost(minutes: int, dest_penalty: int) -> int:
    """Section 4.4: Travel cost of directed step u -> v is minutes(u, v) + penalty(v)."""
    return int(minutes) + int(dest_penalty)


def manhattan_distance(x1: int, y1: int, x2: int, y2: int) -> int:
    return abs(int(x1) - int(x2)) + abs(int(y1) - int(y2))


def squared_euclidean_distance(x1: int, y1: int, x2: int, y2: int) -> int:
    dx = int(x1) - int(x2)
    dy = int(y1) - int(y2)
    return dx * dx + dy * dy


def validate_case_inputs(case_data: dict) -> tuple:
    """
    Validates structural invariants of a loaded case before running decision modules.
    Returns (is_valid: bool, errors: list[str]).
    """
    errors = []
    meta = case_data.get("meta", {})
    capacity = meta.get("capacity", -1)
    if capacity is None or int(capacity) < 0:
        errors.append(f"Invalid truck capacity: {capacity}")

    loc_ids = {int(loc["loc_id"]) for loc in case_data.get("locations", [])}
    if 0 not in loc_ids and loc_ids:
        errors.append("HQ location (loc_id=0) missing from locations.")

    for road in case_data.get("roads", []):
        u, v = int(road["u"]), int(road["v"])
        r_id = road.get("road_no", road.get("road_id"))
        if u not in loc_ids or v not in loc_ids:
            errors.append(f"Road {r_id} references missing node ({u}, {v}).")
        if int(road["minutes"]) < 0 or int(road["cable"]) < 0:
            errors.append(f"Road {r_id} has negative cost/minutes.")
    
    for crate in case_data.get("crates", []):
        if int(crate["weight"]) <= 0 or int(crate["value"]) < 0:
            errors.append(f"Crate {crate.get('crate_id')} has invalid weight/value.")

    for win in case_data.get("windows", []):
        if int(win["start"]) > int(win["finish"]):
            errors.append(f"Window {win.get('window_id')} has start > finish.")

    return (len(errors) == 0, errors)


def verify_knapsack_invariant(chosen_crates: list, capacity: int) -> None:
    """Invariant check: chosen crates are unique and total weight <= capacity."""
    seen = set()
    total_w = 0
    for c in chosen_crates:
        cid = int(c["crate_id"])
        if cid in seen:
            raise AssertionError(f"Duplicate crate_id {cid} loaded on truck.")
        seen.add(cid)
        total_w += int(c["weight"])
    if total_w > int(capacity):
        raise AssertionError(f"Capacity exceeded: {total_w} > {capacity}")


def verify_route_invariant(path: list, source: int, target: int, active_edges: set) -> None:
    """Invariant check: path starts at source, ends at target, and uses only unblocked edges."""
    if not path:
        raise AssertionError("Empty route returned for reachable claim.")
    if path[0] != source or path[-1] != target:
        raise AssertionError(f"Route endpoints invalid: {path[0]}->{path[-1]} != {source}->{target}")
    for i in range(len(path) - 1):
        if (path[i], path[i + 1]) not in active_edges:
            raise AssertionError(f"Blocked or nonexistent edge used: ({path[i]}, {path[i+1]})")


def verify_windows_invariant(chosen_windows: list) -> None:
    """Invariant check: pairwise compatible windows (touching endpoints finish == start allowed)."""
    ordered = sorted(chosen_windows, key=lambda w: (int(w["start"]), int(w["finish"]), int(w["window_id"])))
    for i in range(len(ordered) - 1):
        if int(ordered[i]["finish"]) > int(ordered[i + 1]["start"]):
            raise AssertionError(
                f"Overlapping windows: {ordered[i]['window_id']} finishes at {ordered[i]['finish']} "
                f"> {ordered[i+1]['window_id']} starts at {ordered[i+1]['start']}"
            )