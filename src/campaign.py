import copy
import math
from src.modules.mod_a_inventory import knapsack_dp, knapsack_greedy_ratio
from src.modules.mod_b_routing import dijkstra_heap_and_bfs, bellman_ford_route
from src.modules.mod_c_scheduling import (
    schedule_max_count_greedy,
    schedule_max_value_dp_bsearch,
    schedule_value_greedy_baseline,
)
from src.modules.mod_d_queue import release_alarms_max_heap, release_alarms_linear_scan
from src.modules.mod_e_radio import (
    kmp_search_overlapping,
    edit_distance_dp,
    huffman_encode,
    fixed_6bit_encode,
)
from src.modules.mod_f_network import kruskal_mst_reachable, prim_mst_reachable


DAY_SPECS = [
    {"day": 1, "event": "Normal", "dest_key": "target_0", "wave_mode": "none"},
    {"day": 2, "event": "Storm", "dest_key": "target_1", "wave_mode": "single", "wave_idx": 0},
    {"day": 3, "event": "Food shortage", "dest_key": "target_2", "wave_mode": "single", "wave_idx": 1},
    {"day": 4, "event": "Dangerous area", "dest_key": "target_0", "wave_mode": "single", "wave_idx": 2},
    {"day": 5, "event": "Medical emergency", "dest_key": "target_1", "wave_mode": "single", "wave_idx": 3},
    {"day": 6, "event": "Flood", "dest_key": "target_2", "wave_mode": "union"},
    {"day": 7, "event": "Evacuation", "dest_key": "target_0", "wave_mode": "union"},
]


def _get_blocked_roads_for_day(waves: list, spec: dict) -> set:
    if spec["wave_mode"] == "none" or not waves:
        return set()

    wave_map = {}
    for row in waves:
        w_no = int(row["wave_no"])
        r_no = int(row["road_no"])
        wave_map.setdefault(w_no, set()).add(r_no)

    if not wave_map:
        return set()

    if spec["wave_mode"] == "union":
        blocked = set()
        for rset in wave_map.values():
            blocked |= rset
        return blocked

    ordered_wave_keys = sorted(wave_map.keys())
    target_wave_key = ordered_wave_keys[spec["wave_idx"] % len(ordered_wave_keys)]
    return set(wave_map[target_wave_key])


def _apply_daily_world_changes(case_data: dict, day: int) -> dict:
    """Applies Section 7.4 world modifications cleanly without mutating the master case."""
    locations = copy.deepcopy(case_data["locations"])
    roads = copy.deepcopy(case_data["roads"])
    crates = copy.deepcopy(case_data["crates"])
    incidents = copy.deepcopy(case_data["incidents"])
    all_windows = copy.deepcopy(case_data["windows"])

    max_alarm_id = max((int(a["alarm_id"]) for a in incidents), default=0)

    if day == 2:  # Storm
        for r in roads:
            r["minutes"] = int(math.ceil(int(r["minutes"]) * 1.5))
        for c in crates:
            if int(c["cat"]) == 3:  # Tool crates
                c["value"] = int(math.floor(int(c["value"]) * 2))
        incidents.append({"alarm_id": max_alarm_id + 1, "tick": 0, "priority": 9})

    elif day == 3:  # Food shortage
        for c in crates:
            if int(c["cat"]) == 0:  # Food crates
                c["value"] = int(math.floor(int(c["value"]) * 2))

    elif day == 4:  # Dangerous area
        for loc in locations:
            pen = int(loc["penalty"])
            if pen >= 2:
                loc["penalty"] = pen * 2

    elif day == 5:  # Medical emergency
        for c in crates:
            if int(c["cat"]) == 2:  # Medicine crates
                c["value"] = int(math.floor(int(c["value"]) * 3))
        incidents.append({"alarm_id": max_alarm_id + 1, "tick": 0, "priority": 10})

    # Filter rescue windows: (window_id + day) % 5 == 0 are unavailable
    available_windows = [
        w for w in all_windows if (int(w["window_id"]) + day) % 5 != 0
    ]

    return {
        "locations": locations,
        "roads": roads,
        "crates": crates,
        "incidents": incidents,
        "windows": available_windows,
        "total_windows_before_filter": len(all_windows),
    }


def run_seven_day_campaign(case_data: dict) -> dict:
    """
    Runs the 7-day LIFELINE campaign on a single master case using both
    Primary and Baseline algorithms across all 7 days, returning full daily telemetry.
    """
    meta = case_data["meta"]
    case_id = str(meta["case_id"])
    capacity = int(meta["capacity"])
    waves = case_data.get("waves", [])

    # Module E: Radio intelligence diagnostics on case radio logs/reports
    radio_logs = case_data.get("radio_log", [])
    full_log = "_".join(str(r["text"]) for r in sorted(radio_logs, key=lambda x: int(x.get("part", 0))))
    patterns = [str(p["pattern"]) for p in case_data.get("radio_patterns", [])]
    pattern_hits = {
        pat: len(kmp_search_overlapping(full_log, pat)["positions"]) for pat in patterns[:3]
    }
    reports = case_data.get("radio_reports", [])
    ed_res = (
        edit_distance_dp(str(reports[0]["report_a"]), str(reports[0]["report_b"]))
        if reports
        else {"distance": 0, "script": []}
    )
    huf_res = huffman_encode(full_log)
    fix_res = fixed_6bit_encode(full_log)

    daily_records = []
    tot_primary_cargo = 0
    tot_baseline_cargo = 0
    tot_primary_win_val = 0
    tot_baseline_win_val = 0
    tot_primary_route_cost = 0
    tot_baseline_route_cost = 0

    for spec in DAY_SPECS:
        day = spec["day"]
        dest = int(meta[spec["dest_key"]])
        blocked = _get_blocked_roads_for_day(waves, spec)
        world = _apply_daily_world_changes(case_data, day)

        # Module B: Route Planning (HQ = 0 -> dest)
        route_pri = dijkstra_heap_and_bfs(world["locations"], world["roads"], 0, dest, blocked)
        route_base = bellman_ford_route(world["locations"], world["roads"], 0, dest, blocked)

        # Module F: Emergency Cable Layout on reachable subgraph
        mst_pri = kruskal_mst_reachable(world["locations"], world["roads"], 0, blocked)
        mst_base = prim_mst_reachable(world["locations"], world["roads"], 0, blocked)

        # Module A: Truck Loading (Days 1..6 only if destination is reachable)
        if day <= 6 and route_pri["reachable"]:
            cargo_pri = knapsack_dp(world["crates"], capacity)
            cargo_base = knapsack_greedy_ratio(world["crates"], capacity)
            trip_status = "DISPATCHED"
        elif day == 7 and route_pri["reachable"]:
            cargo_pri = {"chosen": [], "total_value": 0, "total_weight": 0, "ops": 0}
            cargo_base = {"chosen": [], "total_value": 0, "total_weight": 0, "ops": 0}
            trip_status = "EVACUATION_ONE_WAY"
        else:
            cargo_pri = {"chosen": [], "total_value": 0, "total_weight": 0, "ops": 0}
            cargo_base = {"chosen": [], "total_value": 0, "total_weight": 0, "ops": 0}
            trip_status = "SKIPPED_UNREACHABLE"

        # Module C: Rescue Window Scheduling (value + count)
        win_val_pri = schedule_max_value_dp_bsearch(world["windows"])
        win_cnt_pri = schedule_max_count_greedy(world["windows"])
        win_val_base = schedule_value_greedy_baseline(world["windows"])

        # Module D: Emergency Alarm Stream
        alarm_pri = release_alarms_max_heap(world["incidents"])
        alarm_base = release_alarms_linear_scan(world["incidents"])

        if route_pri["reachable"]:
            tot_primary_route_cost += route_pri["cost"]
            tot_baseline_route_cost += route_base["cost"]
        tot_primary_cargo += cargo_pri["total_value"]
        tot_baseline_cargo += cargo_base["total_value"]
        tot_primary_win_val += win_val_pri["total_value"]
        tot_baseline_win_val += win_val_base["total_value"]

        daily_records.append({
            "day": day,
            "event": spec["event"],
            "dest": dest,
            "blocked_count": len(blocked),
            "trip_status": trip_status,
            "reachable": route_pri["reachable"],
            "reachable_nodes_count": len(route_pri["reachable_nodes"]),
            "primary_route_cost": route_pri["cost"],
            "baseline_route_cost": route_base["cost"],
            "cheapest_path": route_pri["cheapest_path"],
            "fewest_roads_path": route_pri["fewest_roads_path"],
            "primary_cargo_val": cargo_pri["total_value"],
            "baseline_cargo_val": cargo_base["total_value"],
            "primary_cargo_wt": cargo_pri["total_weight"],
            "capacity": capacity,
            "avail_windows": len(world["windows"]),
            "total_windows": world["total_windows_before_filter"],
            "primary_win_val": win_val_pri["total_value"],
            "baseline_win_val": win_val_base["total_value"],
            "primary_win_cnt": win_cnt_pri["count"],
            "alarms_processed": len(alarm_pri["release_order"]),
            "first_alarm_id": alarm_pri["release_order"][0]["alarm_id"] if alarm_pri["release_order"] else None,
            "first_alarm_prio": alarm_pri["release_order"][0]["priority"] if alarm_pri["release_order"] else None,
            "alarm_orders_identical": alarm_pri["release_order"] == alarm_base["release_order"],
            "mst_cable_cost": mst_pri["total_cable_cost"],
            "mst_matches_prim": mst_pri["total_cable_cost"] == mst_base["total_cable_cost"],
            "daily_ops_primary": (
                route_pri["ops"] + cargo_pri["ops"] + win_val_pri["ops"] + alarm_pri["ops"] + mst_pri["ops"]
            ),
            "daily_ops_baseline": (
                route_base["ops"] + cargo_base["ops"] + win_val_base["ops"] + alarm_base["ops"] + mst_base["ops"]
            ),
        })

    return {
        "case_id": case_id,
        "tier": meta.get("tier", "?"),
        "scenario": meta.get("scenario", "?"),
        "capacity": capacity,
        "radio_summary": {
            "log_length": len(full_log),
            "pattern_hits": pattern_hits,
            "edit_distance": ed_res["distance"],
            "huffman_bits": huf_res["total_bits"],
            "fixed_6bit_bits": fix_res["total_bits"],
            "compression_ratio": round(huf_res["total_bits"] / max(1, fix_res["total_bits"]), 3),
        },
        "totals": {
            "primary_cargo_value": tot_primary_cargo,
            "baseline_cargo_value": tot_baseline_cargo,
            "cargo_gain": tot_primary_cargo - tot_baseline_cargo,
            "primary_window_value": tot_primary_win_val,
            "baseline_window_value": tot_baseline_win_val,
            "window_value_gain": tot_primary_win_val - tot_baseline_win_val,
            "primary_route_cost": tot_primary_route_cost,
            "baseline_route_cost": tot_baseline_route_cost,
        },
        "days": daily_records,
    }