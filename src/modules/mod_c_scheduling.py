from src.validator import verify_windows_invariant


def schedule_max_count_greedy(windows: list) -> dict:
    """
    Primary Algorithm (Module C - Count Objective):
    Earliest-finish-time greedy in O(n log n). Touching endpoints (finish <= start) are compatible.
    """
    if not windows:
        return {"chosen": [], "count": 0, "total_value": 0, "ops": 0, "prep_ops": 0}

    ordered = sorted(windows, key=lambda w: (int(w["finish"]), int(w["start"]), int(w["window_id"])))
    chosen = []
    last_finish = -1
    ops = 0

    for w in ordered:
        ops += 1
        if int(w["start"]) >= last_finish:
            chosen.append(w)
            last_finish = int(w["finish"])

    verify_windows_invariant(chosen)
    return {
        "chosen": chosen,
        "count": len(chosen),
        "total_value": sum(int(w["value"]) for w in chosen),
        "ops": ops,
        "prep_ops": len(ordered),
    }


def _bisect_right_finish(finishes: list, target_start: int) -> tuple:
    """Custom binary search returning largest index i with finishes[i] <= target_start."""
    lo, hi = 0, len(finishes) - 1
    ans = -1
    comps = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        comps += 1
        if finishes[mid] <= target_start:
            ans = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return ans, comps


def schedule_max_value_dp_bsearch(windows: list) -> dict:
    """
    Primary Algorithm (Module C - Value Objective):
    Weighted Interval Scheduling DP with binary search in O(n log n).
    """
    if not windows:
        return {"chosen": [], "count": 0, "total_value": 0, "ops": 0, "prep_ops": 0}

    ordered = sorted(windows, key=lambda w: (int(w["finish"]), int(w["start"]), int(w["window_id"])))
    n = len(ordered)
    finishes = [int(w["finish"]) for w in ordered]

    dp = [0] * (n + 1)
    prev_idx = [-1] * n
    take = [False] * n
    ops = 0

    for i in range(n):
        p, comps = _bisect_right_finish(finishes, int(ordered[i]["start"]))
        prev_idx[i] = p
        ops += comps + 1
        incl = int(ordered[i]["value"]) + (dp[p + 1] if p != -1 else 0)
        excl = dp[i]
        if incl > excl:
            dp[i + 1] = incl
            take[i] = True
        else:
            dp[i + 1] = excl

    chosen = []
    idx = n - 1
    while idx >= 0:
        if take[idx]:
            chosen.append(ordered[idx])
            idx = prev_idx[idx]
        else:
            idx -= 1
    chosen.reverse()
    verify_windows_invariant(chosen)

    return {
        "chosen": chosen,
        "count": len(chosen),
        "total_value": dp[n],
        "ops": ops,
        "prep_ops": n,
    }


def schedule_value_greedy_baseline(windows: list) -> dict:
    """
    Baseline Algorithm (Module C): Greedy by value descending, then finish ascending,
    then window_id ascending.
    """
    if not windows:
        return {"chosen": [], "count": 0, "total_value": 0, "ops": 0, "prep_ops": 0}

    ordered = sorted(windows, key=lambda w: (-int(w["value"]), int(w["finish"]), int(w["window_id"])))
    chosen = []
    ops = 0

    for cand in ordered:
        cs, cf = int(cand["start"]), int(cand["finish"])
        compatible = True
        for sel in chosen:
            ops += 1
            ss, sf = int(sel["start"]), int(sel["finish"])
            if not (cf <= ss or sf <= cs):
                compatible = False
                break
        if compatible:
            chosen.append(cand)

    chosen.sort(key=lambda w: (int(w["start"]), int(w["window_id"])))
    verify_windows_invariant(chosen)
    return {
        "chosen": chosen,
        "count": len(chosen),
        "total_value": sum(int(w["value"]) for w in chosen),
        "ops": ops,
        "prep_ops": len(ordered),
    }