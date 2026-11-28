import pytest
from src.loader import MasterDataset
from src.sampler import sample_tier_cases
from src.validator import (
    compare_ratios_exact,
    directed_step_cost,
    validate_case_inputs,
)
from src.modules.mod_a_inventory import knapsack_dp, knapsack_greedy_ratio
from src.modules.mod_b_routing import dijkstra_heap_and_bfs, bellman_ford_route
from src.modules.mod_c_scheduling import (
    schedule_max_count_greedy,
    schedule_max_value_dp_bsearch,
)
from src.modules.mod_d_queue import release_alarms_max_heap
from src.modules.mod_e_radio import kmp_search_overlapping, edit_distance_dp, huffman_encode
from src.modules.mod_f_network import kruskal_mst_reachable


@pytest.fixture(scope="module")
def dataset():
    return MasterDataset("data/master/dataset")


def test_exact_ratio_cross_multiplication():
    # 10/3 > 33/10 (100 > 99) without floating point rounding
    assert compare_ratios_exact(10, 3, 33, 10) == 1
    assert compare_ratios_exact(2, 4, 3, 6) == 0
    with pytest.raises(ValueError):
        compare_ratios_exact(10, 0, 5, 2)


def test_directed_step_cost_asymmetry():
    # u -> v uses minutes + penalty(v), v -> u uses minutes + penalty(u)
    assert directed_step_cost(10, 6) == 16
    assert directed_step_cost(10, 0) == 10


def test_boundary_empty_and_zero_capacity():
    assert knapsack_dp([], 50)["total_value"] == 0
    assert knapsack_dp([{"crate_id": 1, "weight": 5, "value": 20}], 0)["total_value"] == 0
    assert schedule_max_count_greedy([])["count"] == 0
    assert schedule_max_value_dp_bsearch([])["total_value"] == 0
    assert release_alarms_max_heap([])["release_order"] == []
    assert kmp_search_overlapping("ABC", "")["positions"] == []
    assert huffman_encode("")["total_bits"] == 0
    assert huffman_encode("AAAA")["total_bits"] == 4


def test_unreachable_destination_handled_explicitly():
    locs = [{"loc_id": 0, "penalty": 0}, {"loc_id": 1, "penalty": 2}]
    roads = [{"road_no": 1, "u": 0, "v": 1, "minutes": 10, "cable": 5}]
    res = dijkstra_heap_and_bfs(locs, roads, 0, 1, blocked_road_nos={1})
    assert res["reachable"] is False
    assert res["cost"] is None
    assert res["cheapest_path"] == []
    assert res["fewest_roads_path"] == []


def test_malformed_case_inputs_detected():
    bad_case = {
        "meta": {"capacity": -10},
        "locations": [{"loc_id": 1, "penalty": 0}],  # HQ 0 missing
        "roads": [{"road_no": 1, "u": 1, "v": 99, "minutes": -5, "cable": 10}],
        "crates": [{"crate_id": 1, "weight": 0, "value": 10}],
        "windows": [{"window_id": 1, "start": 50, "finish": 10}],
    }
    valid, errors = validate_case_inputs(bad_case)
    assert valid is False
    assert len(errors) >= 4


def test_touching_rescue_windows_are_compatible():
    wins = [
        {"window_id": 1, "start": 0, "finish": 10, "value": 20},
        {"window_id": 2, "start": 10, "finish": 20, "value": 25},
        {"window_id": 3, "start": 20, "finish": 30, "value": 30},
    ]
    res_cnt = schedule_max_count_greedy(wins)
    res_val = schedule_max_value_dp_bsearch(wins)
    assert res_cnt["count"] == 3
    assert res_val["total_value"] == 75


def test_overlapping_radio_pattern_search():
    res = kmp_search_overlapping("ABABABA", "ABA")
    assert res["positions"] == [0, 2, 4]


def test_tier_x_trap_cases_from_master_dataset(dataset):
    x_cases = sample_tier_cases(dataset, "X", 4, seed=37)
    assert len(x_cases) >= 2
    for case in x_cases:
        cap = int(case["meta"]["capacity"])
        dp_res = knapsack_dp(case["crates"], cap)
        gr_res = knapsack_greedy_ratio(case["crates"], cap)
        assert dp_res["total_value"] >= gr_res["total_value"]

        dest = int(case["meta"]["target_0"])
        r_dij = dijkstra_heap_and_bfs(case["locations"], case["roads"], 0, dest)
        r_bf = bellman_ford_route(case["locations"], case["roads"], 0, dest)
        assert r_dij["reachable"] == r_bf["reachable"]
        assert r_dij["cost"] == r_bf["cost"]