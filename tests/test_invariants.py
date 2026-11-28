import pytest
from src.loader import MasterDataset
from src.sampler import sample_tier_cases
from src.validator import (
    verify_knapsack_invariant,
    verify_route_invariant,
    verify_windows_invariant,
)
from src.modules.mod_a_inventory import knapsack_dp
from src.modules.mod_b_routing import dijkstra_heap_and_bfs
from src.modules.mod_c_scheduling import schedule_max_value_dp_bsearch
from src.modules.mod_e_radio import huffman_encode, edit_distance_dp
from src.modules.mod_f_network import kruskal_mst_reachable


@pytest.fixture(scope="module")
def sample_cases():
    ds = MasterDataset("data/master/dataset")
    return (
        sample_tier_cases(ds, "S", 2, seed=37)
        + sample_tier_cases(ds, "M", 2, seed=37)
        + sample_tier_cases(ds, "L", 1, seed=37)
    )


def _apply_edit_script(src: str, script: list) -> str:
    chars = list(src)
    offset = 0
    for op in script:
        if op.startswith("REPLACE("):
            # REPLACE('a'->'b' at idx)
            new_ch = op.split("->'")[1][0]
            idx = int(op.split(" at ")[1].rstrip(")")) + offset
            chars[idx] = new_ch
        elif op.startswith("DELETE("):
            idx = int(op.split(" at ")[1].rstrip(")")) + offset
            chars.pop(idx)
            offset -= 1
        elif op.startswith("INSERT("):
            new_ch = op.split("INSERT('")[1][0]
            idx = int(op.split(" at ")[1].rstrip(")")) + offset
            chars.insert(idx, new_ch)
            offset += 1
    return "".join(chars)


def test_output_invariants_across_tiers(sample_cases):
    for case in sample_cases:
        cap = int(case["meta"]["capacity"])
        a_res = knapsack_dp(case["crates"], cap)
        verify_knapsack_invariant(a_res["chosen"], cap)

        dest = int(case["meta"]["target_0"])
        b_res = dijkstra_heap_and_bfs(case["locations"], case["roads"], 0, dest)
        if b_res["reachable"]:
            active = set()
            for r in case["roads"]:
                active.add((int(r["u"]), int(r["v"])))
                active.add((int(r["v"]), int(r["u"])))
            verify_route_invariant(b_res["cheapest_path"], 0, dest, active)
            verify_route_invariant(b_res["fewest_roads_path"], 0, dest, active)

        c_res = schedule_max_value_dp_bsearch(case["windows"])
        verify_windows_invariant(c_res["chosen"])

        # Prefix-free property on Huffman codes
        log = case["radio_log"][0]["text"]
        huf = huffman_encode(log)
        codes = list(huf["codes"].values())
        for i in range(len(codes)):
            for j in range(len(codes)):
                if i != j:
                    assert not codes[i].startswith(codes[j]), "Huffman code is not prefix-free!"

        # Edit script transforms report_a into report_b
        rep = case["radio_reports"][0]
        ed = edit_distance_dp(rep["report_a"], rep["report_b"])
        assert len(ed["script"]) == ed["distance"]
        assert _apply_edit_script(rep["report_a"], ed["script"]) == rep["report_b"]

        # MST spans all reachable locations with |V_reach| - 1 edges
        f_res = kruskal_mst_reachable(case["locations"], case["roads"])
        assert len(f_res["mst_edges"]) == max(0, f_res["reachable_count"] - 1)