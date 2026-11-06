
import argparse
import random
import math
from pathlib import Path
from openpyxl import Workbook

SEED = 37

HEADERS = {
    "cases": [
        "case_id", "group_seed", "case_no", "tier", "scenario",
        "capacity", "target_0", "target_1", "target_2", "edit_bound",
        "tour_length", "sensor_nodes", "sensor_k", "safety_vars",
        "rations_target",
    ],
    "crates": ["case_id", "crate_id", "cat", "weight", "value", "expiry", "serial"],
    "locations": ["case_id", "loc_id", "type", "penalty"],
    "roads": ["case_id", "road_no", "u", "v", "minutes", "cable"],
    "waves": ["case_id", "wave_no", "road_no"],
    "radio_log": ["case_id", "part", "text"],
    "radio_patterns": ["case_id", "pattern_no", "pattern", "count"],
    "radio_reports": ["case_id", "report_a", "report_b"],
    "windows": ["case_id", "window_id", "start", "finish", "value"],
    "incidents": ["case_id", "alarm_id", "tick", "priority"],
    "sites": ["case_id", "site_no", "x", "y"],
    "tour": ["case_id", "step", "site_no"],
    "pipeline_dims": ["case_id", "idx", "dim"],
    "drum_prices": ["case_id", "length", "price"],
    "sensor_edges": ["case_id", "u", "v"],
    "sensor_cover": ["case_id", "node"],
    "safety_rules": ["case_id", "rule_no", "lit_1", "lit_2", "lit_3"],
    "safety_planted": ["case_id", "switch", "value"],
    "rations": ["case_id", "item", "value", "planted"],
    "claims": [
        "case_id", "cargo_opt", "window_count_opt",
        "window_value_opt", "drum_opt", "tour_opt", "cover_min",
    ],
}

R = {
    "S": {
        "crates": (8, 20), "V": (6, 12), "log": (200, 500),
        "report": (10, 30), "W": (8, 20), "alarms": (10, 40),
        "sites": (5, 9), "stages": (4, 8), "drum": (5, 14),
        "sensors": (6, 14), "safety": (6, 15), "rations": (8, 20),
    },
    "M": {
        "crates": (40, 200), "V": (30, 150), "log": (2000, 10000),
        "report": (30, 150), "W": (50, 300), "alarms": (200, 1000),
        "sites": (10, 16), "stages": (15, 60), "drum": (40, 200),
        "sensors": (20, 40), "safety": (20, 50), "rations": (24, 40),
    },
    "L": {
        "crates": (500, 1500), "V": (500, 2000), "log": (20000, 100000),
        "report": (200, 1000), "W": (1000, 3000), "alarms": (2000, 5000),
        "sites": (200, 500), "stages": (100, 300), "drum": (500, 2000),
        "sensors": (100, 400), "safety": (20, 50), "rations": (50, 100),
    },
}


def get_tier(k):
    if k < 20:
        return "S"
    if k < 40:
        return "M"
    if k < 46:
        return "L"
    return "X"


def make_random(case_number, stream_number):
    return random.Random(SEED * 1_000_000 + case_number * 100 + stream_number)


def make_roads(V, scenario, rng, trap48=False):
    """Create a connected graph with scenario-specific average degree."""
    edges = {}

    def add_edge(u, v, minutes=None):
        if u == v:
            return
        u, v = min(u, v), max(u, v)
        if (u, v) not in edges:
            edges[(u, v)] = minutes

    # A chain guarantees connectivity and gives Scenario 5 its corridor.
    for i in range(V - 1):
        add_edge(i, i + 1, 10 if trap48 else None)

    # Trap 48: direct but expensive routes to targets, with cheaper
    # two-hop alternatives through the final hub.
    if trap48:
        hub = V - 1
        for target in (1, 2, 3):
            add_edge(0, target, 60)
            add_edge(0, hub, 1)
            add_edge(hub, target, 1)

    if scenario == 5:
        # Keep a sparse corridor: average degree close to 2.
        target_edges = V - 1
    elif scenario == 2:
        target_edges = int(1.15 * V)       # average degree about 2.3
    elif scenario == 4:
        target_edges = int(2.00 * V)       # average degree about 4.0
    else:
        target_edges = int(1.35 * V)       # average degree about 2.7

    target_edges = min(target_edges, 3 * V)
    while len(edges) < target_edges:
        u = rng.randrange(V)
        v = rng.randrange(V)
        if u != v:
            add_edge(u, v)

    result = []
    for (u, v), minutes in sorted(edges.items()):
        if minutes is None:
            minutes = rng.randint(1, 60)
        cable = rng.randint(1, 100)
        result.append((u, v, minutes, cable))

    return result


def generate_rows():
    global SEED

    data = {name: [] for name in HEADERS}
    serials = set()
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"

    for k in range(50):
        tier = get_tier(k)
        cfg = R["L" if tier == "X" else tier]
        g = make_random(k, 0)
        cid = f"{SEED}-{k:02d}"

        scenario = (
            (k % 6) + 1
            if k < 46
            else {46: 5, 47: 6, 48: 1, 49: 2}[k]
        )

        nc = g.randint(*cfg["crates"])
        V = g.randint(*cfg["V"])
        W = g.randint(*cfg["W"])
        logn = g.randint(*cfg["log"])
        replen = g.randint(*cfg["report"])
        alarms = g.randint(*cfg["alarms"])
        nsites = g.randint(*cfg["sites"])
        ns = g.randint(*cfg["sensors"])
        nv = g.randint(*cfg["safety"])
        nr = g.randint(*cfg["rations"])

        # Special trap sizes.
        if k == 46:
            nc = g.randint(1500, 3000)
        elif k == 47:
            nc = g.randint(12, 60)
        elif k == 48:
            V = g.randint(1500, 3000)
        elif k == 49:
            logn = g.randint(50000, 100000)

        # ---------------------------------------------------------
        # LOCATIONS
        # ---------------------------------------------------------
        types = ["J"] * V
        types[0] = "D"  # Headquarters

        if scenario == 3:
            # At least 25% shelters.
            shelter_count = math.ceil(V * 0.30)
            for i in range(1, shelter_count + 1):
                types[i] = "S"
            types[-1] = "H"
        else:
            types[1] = "S"
            types[2] = "H"

        penalties = [0] * V

        for i in range(1, V):
            if scenario == 1:
                # At least 40% of all locations have penalty >= 2.
                penalties[i] = g.choice([2, 3, 4, 5, 6])
            else:
                penalties[i] = g.choice([0, 1, 2, 4, 6])

        for i in range(V):
            data["locations"].append(
                [cid, i, types[i], penalties[i]]
            )

        # ---------------------------------------------------------
        # ROADS
        # ---------------------------------------------------------
        er = make_random(k, 20)
        em = make_roads(
            V,
            scenario,
            er,
            trap48=(k == 48),
        )

        for road_no, (u, v, minutes, cable) in enumerate(em):
            data["roads"].append(
                [cid, road_no, u, v, minutes, cable]
            )

        # ---------------------------------------------------------
        # CLOSURE WAVES
        # ---------------------------------------------------------
        wr = make_random(k, 2)
        road_ids = list(range(len(em)))
        wr.shuffle(road_ids)

        nw = wr.randint(3, 5)
        wave_groups = [[] for _ in range(nw)]

        for index, road_id in enumerate(road_ids):
            wave_groups[index % nw].append(road_id)

        for wave_no, group in enumerate(wave_groups):
            for road_id in group:
                data["waves"].append(
                    [cid, wave_no, road_id]
                )

        # Scenario 5: all roads are included in closure waves.
        # Therefore, after all waves close, targets are unreachable.

        # ---------------------------------------------------------
        # CRATES
        # ---------------------------------------------------------
        cr = make_random(k, 1)
        weights = []

        for i in range(nc):

            # Scenario-specific category generation.
            if scenario == 1:
                # 60% Food/Water (categories 0 and 1).
                if i < int(nc * 0.60):
                    cat = cr.choice([0, 1])
                else:
                    cat = cr.choice([2, 3, 4])

            elif scenario == 2:
                # 50% Medicine/Tools (categories 2 and 3).
                if i < int(nc * 0.50):
                    cat = cr.choice([2, 3])
                else:
                    cat = cr.randrange(5)

            elif scenario == 4:
                # At least 10% rare category 4.
                if i < math.ceil(nc * 0.10):
                    cat = 4
                else:
                    cat = cr.randrange(4)

            elif scenario == 6:
                # 60% Medicine/Water (categories 2 and 1).
                if i < int(nc * 0.60):
                    cat = cr.choice([1, 2])
                else:
                    cat = cr.randrange(5)

            else:
                cat = cr.randrange(5)

            # Trap 46: crate fields are monotonic in crate_id order.
            if k == 46:
                wt = 1
                val = 10 + i
                ex = i
            else:
                wt = cr.randint(1, 20)
                val = cr.randint(10, 100)

                if scenario == 6:
                    # At least half expire by hour 300.
                    if i < math.ceil(nc * 0.60):
                        ex = cr.randint(0, 300)
                    else:
                        ex = cr.randint(301, 999)
                else:
                    ex = cr.randint(0, 999)

            weights.append(wt)

            while True:
                ser = cr.randint(10_000_000, 99_999_999)
                if ser not in serials:
                    serials.add(ser)
                    break

            # Trap 46 also requires monotonic serial numbers.
            if k == 46:
                ser = 10_000_000 + i

            data["crates"].append(
                [cid, i + 1, cat, wt, val, ex, ser]
            )

        capacity = max(1, int(sum(weights) * 0.40))

        # ---------------------------------------------------------
        # RADIO LOG
        # ---------------------------------------------------------
        lr = make_random(k, 3)

        if k == 49:
            # Trap 49: repeated block of length 1 (A).
            # Every short all-A prefix occurs at nearly all positions.
            text = "A" * logn

        elif scenario == 6:
            # At least 25% of the log uses symbol A.
            dominant = "A" * int(logn * 0.30)
            remainder = "".join(
                lr.choice(alphabet) for _ in range(logn - len(dominant))
            )
            text = dominant + remainder

        elif scenario == 3:
            # Use at least 30 distinct symbols from the 38-symbol alphabet.
            scenario_alphabet = alphabet[:30]
            text = "".join(
                lr.choice(scenario_alphabet) for _ in range(logn)
            )

        else:
            text = "".join(
                lr.choice(alphabet) for _ in range(logn)
            )

        for part, start in enumerate(range(0, len(text), 10000), 1):
            data["radio_log"].append(
                [cid, part, text[start:start + 10000]]
            )

        # ---------------------------------------------------------
        # RADIO PATTERNS
        # ---------------------------------------------------------
        pattern_lengths = [2, 4, 8, 12, 20, 40]

        for pi, pattern_length in enumerate(pattern_lengths):
            if k == 49:
                # Prefix of length L-1 is all A and matches
                # at almost every possible starting position.
                pattern = ("A" * (pattern_length - 1)) + "B"
            else:
                pr = make_random(k, 30 + pi)
                pattern = "".join(
                    pr.choice(alphabet)
                    for _ in range(pattern_length)
                )

            count = sum(
                text.startswith(pattern, i)
                for i in range(len(text) - pattern_length + 1)
            )

            data["radio_patterns"].append(
                [cid, pi, pattern, count]
            )

        # ---------------------------------------------------------
        # RADIO REPORTS
        # ---------------------------------------------------------
        rr = make_random(k, 40)
        report_a = "".join(
            rr.choice(alphabet) for _ in range(replen)
        )

        if report_a[-1] == "A":
            report_b = report_a[:-1] + "B"
        else:
            report_b = report_a[:-1] + "A"

        edit_bound = 1

        data["radio_reports"].append(
            [cid, report_a, report_b]
        )

        # ---------------------------------------------------------
        # TIME WINDOWS
        # ---------------------------------------------------------
        for i in range(W):
            if scenario == 3:
                # Every interval overlaps the other intervals.
                start = 100
                finish = 1000
            else:
                start = (i * 7) % 1200
                finish = min(
                    1440,
                    start + 5 + (i * 13) % 476,
                )

            value = 1 + i % 100

            data["windows"].append(
                [cid, i + 1, start, finish, value]
            )

        # ---------------------------------------------------------
        # INCIDENTS
        # ---------------------------------------------------------
        for i in range(alarms):
            tick = i // 2

            if scenario == 2:
                priority = 6 + (i % 5)
            else:
                priority = 1 + (i % 10)

            data["incidents"].append(
                [cid, i + 1, tick, priority]
            )

        # ---------------------------------------------------------
        # SITES AND TOUR
        # ---------------------------------------------------------
        sr = make_random(k, 5)
        points = []

        while len(points) < nsites:
            point = (
                sr.randrange(1000),
                sr.randrange(1000),
            )
            if point not in points:
                points.append(point)

        # Nearest-neighbour tour.
        remaining = set(range(1, nsites))
        order = [0]
        current = 0

        while remaining:
            nxt = min(
                remaining,
                key=lambda z: (
                    (points[current][0] - points[z][0]) ** 2
                    + (points[current][1] - points[z][1]) ** 2,
                    z,
                ),
            )
            order.append(nxt)
            remaining.remove(nxt)
            current = nxt

        tour_length = sum(
            abs(
                points[order[i]][0]
                - points[order[(i + 1) % nsites]][0]
            )
            + abs(
                points[order[i]][1]
                - points[order[(i + 1) % nsites]][1]
            )
            for i in range(nsites)
        )

        for site_no, (x, y) in enumerate(points):
            data["sites"].append(
                [cid, site_no, x, y]
            )

        for step, site_no in enumerate(order):
            data["tour"].append(
                [cid, step, site_no]
            )

        # ---------------------------------------------------------
        # PIPELINE DIMENSIONS
        # ---------------------------------------------------------
        pipeline_rng = make_random(k, 6)
        stage_count = g.randint(*cfg["stages"])

        for i in range(stage_count):
            data["pipeline_dims"].append(
                [cid, i, pipeline_rng.randint(2, 100)]
            )

        # ---------------------------------------------------------
        # DRUM PRICES
        # ---------------------------------------------------------
        drum_length = g.randint(*cfg["drum"])

        for length in range(1, drum_length + 1):
            price = min(
                500,
                length * 2 + (length * length) % 19 + 1,
            )

            data["drum_prices"].append(
                [cid, length, price]
            )

        # ---------------------------------------------------------
        # SENSOR GRAPH AND COVER
        # ---------------------------------------------------------
        # A star graph has a minimum vertex cover of exactly one:
        # the central node 0.
        for v in range(1, ns):
            data["sensor_edges"].append(
                [cid, 0, v]
            )

        sensor_k = 1

        data["sensor_cover"].append(
            [cid, 0]
        )

        # ---------------------------------------------------------
        # SAFETY RULES AND PLANTED ASSIGNMENT
        # ---------------------------------------------------------
        for switch in range(1, nv + 1):
            data["safety_planted"].append(
                [cid, switch, 1]
            )

        for rule_index in range(3 * nv):
            a = rule_index % nv + 1
            b = a % nv + 1
            c = (a + 1) % nv + 1

            if len({a, b, c}) < 3:
                a, b, c = 1, 2, 3

            data["safety_rules"].append(
                [cid, rule_index + 1, a, b, c]
            )

        # ---------------------------------------------------------
        # RATIONS
        # ---------------------------------------------------------
        qr = make_random(k, 8)
        ration_values = [
            qr.randint(1, 1000) for _ in range(nr)
        ]
        planted_bits = [
            int(i % 3 == 0) for i in range(nr)
        ]

        ration_target = sum(
            value * bit
            for value, bit in zip(ration_values, planted_bits)
        )

        for i, (value, bit) in enumerate(
            zip(ration_values, planted_bits)
        ):
            data["rations"].append(
                [cid, i, value, bit]
            )

        # ---------------------------------------------------------
        # CASES SHEET
        # ---------------------------------------------------------
        data["cases"].append(
            [
                cid,
                SEED,
                k,
                tier,
                scenario,
                capacity,
                1,
                2,
                3,
                edit_bound,
                tour_length,
                ns,
                sensor_k,
                nv,
                ration_target,
            ]
        )

        # Tier-S claims are retained as placeholders for now.
        # They must be replaced with independently computed
        # optimal values before claiming full V1-V8 compliance.
        if tier == "S":
            data["claims"].append(
                [cid, 0, 0, 0, 0, tour_length, sensor_k]
            )

    return data


def write_workbook(data, output_path):
    workbook = Workbook()
    workbook.remove(workbook.active)

    for sheet_name, headers in HEADERS.items():
        worksheet = workbook.create_sheet(sheet_name)
        worksheet.append(headers)

        rows = sorted(
            data[sheet_name],
            key=lambda row: (str(row[0]), row[1]),
        )

        for row in rows:
            worksheet.append(row)

    workbook.save(output_path)


def main():
    global SEED

    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=37)
    parser.add_argument("-o", "--output", default=None)
    args = parser.parse_args()

    SEED = args.seed

    output_path = (
        Path(args.output)
        if args.output
        else Path(__file__).resolve().parent.parent
        / "output"
        / "cases.xlsx"
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    workbook_data = generate_rows()
    write_workbook(workbook_data, output_path)

    print(
        f"Wrote {output_path}: "
        f"{len(HEADERS)} sheets, 50 cases, seed {SEED}"
    )


if __name__ == "__main__":
    main()
