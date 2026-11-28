import math
import random


def sample_tier_cases(dataset, tier: str, n: int, seed: int) -> list:
    """
    Section 4.3: Samples N cases of a tier at positions:
    s mod 7, (s mod 7) + 7, (s mod 7) + 14, ... in master order.
    """
    tier_ids = dataset.list_case_ids_by_tier(tier)
    if not tier_ids:
        raise ValueError(f"No cases found for tier '{tier}'.")
    start = seed % 7
    positions = [start + 7 * k for k in range(n)]
    sampled = []
    for pos in positions:
        if pos >= len(tier_ids):
            break
        sampled.append(dataset.get_case(tier_ids[pos]))
    return sampled


def pool_crates(cases: list) -> tuple:
    """Appends crates across cases, renumbering crate_id from 1, and sums capacity."""
    pooled = []
    total_capacity = 0
    next_id = 1
    for case in cases:
        total_capacity += int(case["meta"].get("capacity", 0))
        for row in case.get("crates", []):
            item = dict(row)
            item["crate_id"] = next_id
            pooled.append(item)
            next_id += 1
    return pooled, total_capacity


def pool_windows(cases: list) -> list:
    """Shifts windows of the i-th case (0-indexed) by 1440 * i minutes and renumbers from 1."""
    pooled = []
    next_id = 1
    for i, case in enumerate(cases):
        shift = 1440 * i
        for row in case.get("windows", []):
            item = dict(row)
            item["window_id"] = next_id
            item["start"] = int(item["start"]) + shift
            item["finish"] = int(item["finish"]) + shift
            pooled.append(item)
            next_id += 1
    return pooled


def pool_incidents(cases: list) -> list:
    """Shifts alarm ticks past the last tick of the previous case and renumbers from 1."""
    pooled = []
    next_id = 1
    tick_offset = 0
    for case in cases:
        incidents = case.get("incidents", [])
        if not incidents:
            continue
        max_tick_in_case = 0
        for row in incidents:
            item = dict(row)
            orig_tick = int(item["tick"])
            if orig_tick > max_tick_in_case:
                max_tick_in_case = orig_tick
            item["alarm_id"] = next_id
            item["tick"] = orig_tick + tick_offset
            pooled.append(item)
            next_id += 1
        tick_offset += max_tick_in_case + 1
    return pooled


def pool_sites(cases: list) -> list:
    """Shifts site coordinates of i-th case by (1000*(i mod 100), 1000*floor(i/100))."""
    pooled = []
    next_id = 1
    for i, case in enumerate(cases):
        dx = 1000 * (i % 100)
        dy = 1000 * (i // 100)
        for row in case.get("sites", []):
            item = dict(row)
            item["site_no"] = next_id
            item["x"] = int(item["x"]) + dx
            item["y"] = int(item["y"]) + dy
            pooled.append(item)
            next_id += 1
    return pooled


def pool_radio_logs(cases: list) -> str:
    """Joins radio logs across cases separated by a single underscore."""
    logs = []
    for case in cases:
        for row in case.get("radio_log", []):
            if "text" in row and row["text"] is not None:
                logs.append(str(row["text"]))
    return "_".join(logs)


def generate_synthetic_network(num_vertices: int, extra_edges: int, seed: int) -> dict:
    """
    Section 4.3: Networks are NEVER pooled. Builds a connected synthetic graph
    from seed s: random spanning tree + extra roads, minutes in [1, 60],
    penalties in {0, 1, 2, 4, 6}.
    """
    if num_vertices < 2:
        raise ValueError("num_vertices must be at least 2.")
    rng = random.Random(seed)
    penalty_choices = [0, 1, 2, 4, 6]

    locations = []
    for v in range(num_vertices):
        loc_type = "depot" if v == 0 else ("target" if v <= 3 else "junction")
        penalty = 0 if v == 0 else rng.choice(penalty_choices)
        locations.append({"loc_id": v, "type": loc_type, "penalty": penalty})

    roads = []
    existing_pairs = set()
    road_id = 1

    # 1. Build a random spanning tree for guaranteed connectivity
    order = list(range(num_vertices))
    rng.shuffle(order)
    for idx in range(1, num_vertices):
        u = order[idx]
        v = order[rng.randint(0, idx - 1)]
        pair = (min(u, v), max(u, v))
        existing_pairs.add(pair)
        roads.append({
            "road_no": road_id,
            "u": u,
            "v": v,
            "minutes": rng.randint(1, 60),
            "cable": rng.randint(5, 100)
        })
        road_id += 1

    # 2. Add extra roads without duplicating undirected pairs
    max_possible = (num_vertices * (num_vertices - 1)) // 2
    target_edges = min(max_possible, (num_vertices - 1) + extra_edges)
    while len(existing_pairs) < target_edges:
        u = rng.randint(0, num_vertices - 1)
        v = rng.randint(0, num_vertices - 1)
        if u == v:
            continue
        pair = (min(u, v), max(u, v))
        if pair in existing_pairs:
            continue
        existing_pairs.add(pair)
        roads.append({
            "road_id": road_id,
            "u": u,
            "v": v,
            "minutes": rng.randint(1, 60),
            "cable_cost": rng.randint(5, 100)
        })
        road_id += 1

    return {
        "locations": locations,
        "roads": roads,
        "target_0": 1,
        "target_1": min(2, num_vertices - 1),
        "target_2": min(3, num_vertices - 1),
    }