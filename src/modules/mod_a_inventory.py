from functools import cmp_to_key
from src.validator import compare_ratios_exact, verify_knapsack_invariant


def knapsack_dp(crates: list, capacity: int) -> dict:
    """
    Primary Algorithm (Module A): 0/1 Knapsack DP in O(n * W) time.
    Uses an integer bitmask per capacity state to reconstruct the exact subset.
    """
    W = int(capacity)
    if W <= 0 or not crates:
        return {
            "chosen": [],
            "total_value": 0,
            "total_weight": 0,
            "ops": 0,
            "prep_ops": 0,
        }

    # Sort by crate_id ascending for deterministic tie-breaking
    ordered = sorted(crates, key=lambda c: int(c["crate_id"]))
    n = len(ordered)

    dp = [0] * (W + 1)
    masks = [0] * (W + 1)

    items_examined = 0
    table_cells = 0

    for idx, crate in enumerate(ordered):
        w = int(crate["weight"])
        v = int(crate["value"])
        items_examined += 1
        if w > W or v <= 0:
            continue
        bit = 1 << idx
        for cap in range(W, w - 1, -1):
            table_cells += 1
            cand = dp[cap - w] + v
            if cand > dp[cap]:
                dp[cap] = cand
                masks[cap] = masks[cap - w] | bit

    best_cap = 0
    for cap in range(1, W + 1):
        if dp[cap] > dp[best_cap]:
            best_cap = cap

    chosen_mask = masks[best_cap]
    chosen = [ordered[i] for i in range(n) if (chosen_mask >> i) & 1]
    verify_knapsack_invariant(chosen, W)

    return {
        "chosen": chosen,
        "total_value": dp[best_cap],
        "total_weight": sum(int(c["weight"]) for c in chosen),
        "ops": items_examined + table_cells,
        "prep_ops": n,
    }


def knapsack_greedy_ratio(crates: list, capacity: int) -> dict:
    """
    Baseline Algorithm (Module A): Greedy by exact value/weight descending,
    breaking ties by crate_id ascending (Section 4.4).
    """
    W = int(capacity)
    if W <= 0 or not crates:
        return {
            "chosen": [],
            "total_value": 0,
            "total_weight": 0,
            "ops": 0,
            "prep_ops": 0,
        }

    prep_comparisons = 0

    def _cmp(a: dict, b: dict) -> int:
        nonlocal prep_comparisons
        prep_comparisons += 1
        res = compare_ratios_exact(a["value"], a["weight"], b["value"], b["weight"])
        if res != 0:
            return -res  # descending ratio
        return -1 if int(a["crate_id"]) < int(b["crate_id"]) else 1

    ordered = sorted(crates, key=cmp_to_key(_cmp))
    chosen = []
    rem = W
    total_val = 0
    items_examined = 0

    for crate in ordered:
        items_examined += 1
        w = int(crate["weight"])
        v = int(crate["value"])
        if w <= rem and v > 0:
            chosen.append(crate)
            rem -= w
            total_val += v

    chosen.sort(key=lambda c: int(c["crate_id"]))
    verify_knapsack_invariant(chosen, W)

    return {
        "chosen": chosen,
        "total_value": total_val,
        "total_weight": W - rem,
        "ops": items_examined,
        "prep_ops": prep_comparisons,
    }