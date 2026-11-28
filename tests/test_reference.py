import itertools
import pytest
from src.loader import MasterDataset
from src.sampler import sample_tier_cases
from src.modules.mod_a_inventory import knapsack_dp
from src.modules.mod_b_routing import dijkstra_heap_and_bfs, bellman_ford_route
from src.modules.mod_c_scheduling import (
    schedule_max_count_greedy,
    schedule_max_value_dp_bsearch,
)
from src.modules.mod_d_queue import release_alarms_max_heap, release_alarms_linear_scan
from src.modules.mod_e_radio import (
    kmp_search_overlapping,
    naive_search_overlapping,
    edit_distance_dp,
    edit_distance_memoized,
)
from src.modules.mod_f_network import kruskal_mst_reachable, prim_mst_reachable


@pytest.fixture(scope="module")
def tier_s_cases():
    ds = MasterDataset("data/master/dataset")
    return sample_tier_cases(ds, "S", 5, seed=37)


def _brute_force_knapsack(crates: list, capacity: int) -> int:
    """Independent exhaustive oracle kept strictly in tests/."""
    best = 0
    for r in range(len(crates) + 1):
        for comb in itertools.combinations(crates, r):
            if sum(int(c["weight"]) for c in comb) <= capacity:
                best = max(best, sum(int(c["value"]) for c in comb))
    return best


def test_tier_s_matches_master_claims(tier_s_cases):
    for case in tier_s_cases:
        claims = case["claims"][0]
        cap = int(case["meta"]["capacity"])

        # Module A vs cargo_opt claim
        a_res = knapsack_dp(case["crates"], cap)
        assert a_res["total_value"] == int(claims["cargo_opt"])

        # Module C vs window_count_opt and window_value_opt claims
        c_cnt = schedule_max_count_greedy(case["windows"])
        c_val = schedule_max_value_dp_bsearch(case["windows"])
        assert c_cnt["count"] == int(claims["window_count_opt"])
        assert c_val["total_value"] == int(claims["window_value_opt"])


def test_small_knapsack_against_brute_force_oracle():
    crates = [
        {"crate_id": 1, "weight": 6, "value": 30},
        {"crate_id": 2, "weight": 3, "value": 14},
        {"crate_id": 3, "weight": 4, "value": 16},
        {"crate_id": 4, "weight": 2, "value": 9},
    ]
    assert knapsack_dp(crates, 10)["total_value"] == _brute_force_knapsack(crates, 10)


def test_all_primary_vs_baseline_exact_agreements(tier_s_cases):
    for case in tier_s_cases:
        # Module B: Dijkstra == Bellman-Ford
        dest = int(case["meta"]["target_0"])
        b1 = dijkstra_heap_and_bfs(case["locations"], case["roads"], 0, dest)
        b2 = bellman_ford_route(case["locations"], case["roads"], 0, dest)
        assert b1["reachable"] == b2["reachable"]
        assert b1["cost"] == b2["cost"]

        # Module D: Max-Heap == Linear Scan
        d1 = release_alarms_max_heap(case["incidents"])
        d2 = release_alarms_linear_scan(case["incidents"])
        assert d1["release_order"] == d2["release_order"]

        # Module E: KMP == Naive and Edit DP == Memoized
        log = case["radio_log"][0]["text"]
        pat = case["radio_patterns"][0]["pattern"]
        assert kmp_search_overlapping(log, pat)["positions"] == naive_search_overlapping(log, pat)["positions"]

        rep = case["radio_reports"][0]
        assert edit_distance_dp(rep["report_a"], rep["report_b"])["distance"] == (
            edit_distance_memoized(rep["report_a"], rep["report_b"])["distance"]
        )

        # Module F: Kruskal == Prim
        f1 = kruskal_mst_reachable(case["locations"], case["roads"])
        f2 = prim_mst_reachable(case["locations"], case["roads"])
        assert f1["total_cable_cost"] == f2["total_cable_cost"]