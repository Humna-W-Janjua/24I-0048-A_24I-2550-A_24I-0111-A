from src.loader import MasterDataset
from src.sampler import sample_tier_cases
from src.campaign import run_seven_day_campaign


def test_seven_day_campaign_end_to_end():
    ds = MasterDataset("data/master/dataset")
    cases = (
        sample_tier_cases(ds, "S", 1, seed=37)
        + sample_tier_cases(ds, "L", 1, seed=37)
        + sample_tier_cases(ds, "X", 1, seed=37)
    )

    for case in cases:
        res = run_seven_day_campaign(case)
        assert len(res["days"]) == 7

        # Day 7 is one-way evacuation with zero truck loading
        day7 = res["days"][6]
        assert day7["day"] == 7
        assert day7["event"] == "Evacuation"
        assert day7["primary_cargo_val"] == 0

        # Primary DP never scores worse than baseline across the 7-day campaign
        assert res["totals"]["primary_cargo_value"] >= res["totals"]["baseline_cargo_value"]
        assert res["totals"]["primary_window_value"] >= res["totals"]["baseline_window_value"]

        for d in res["days"]:
            assert d["alarm_orders_identical"] is True
            assert d["mst_matches_prim"] is True
            if not d["reachable"]:
                assert d["trip_status"] == "SKIPPED_UNREACHABLE"
                assert d["primary_cargo_val"] == 0