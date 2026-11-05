
import argparse
import random
from pathlib import Path

from openpyxl import Workbook

SEED = 37
HEADERS = {
    "cases": [
        "case_id",
        "group_seed",
        "case_no",
        "tier",
        "scenario",
        "capacity",
        "target_0",
        "target_1",
        "target_2",
        "edit_bound",
        "tour_length",
        "sensor_nodes",
        "sensor_k",
        "safety_vars",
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
        "case_id",
        "cargo_opt",
        "window_count_opt",
        "window_value_opt",
        "drum_opt",
        "tour_opt",
        "cover_min",
    ],
}
R = {
    "S": {
        "crates": (8, 20),
        "V": (6, 12),
        "log": (200, 500),
        "report": (10, 30),
        "W": (8, 20),
        "alarms": (10, 40),
        "sites": (5, 9),
        "stages": (4, 8),
        "drum": (5, 14),
        "sensors": (6, 14),
        "safety": (6, 15),
        "rations": (8, 20),
    },
    "M": {
        "crates": (40, 200),
        "V": (30, 150),
        "log": (2000, 10000),
        "report": (30, 150),
        "W": (50, 300),
        "alarms": (200, 1000),
        "sites": (10, 16),
        "stages": (15, 60),
        "drum": (40, 200),
        "sensors": (20, 40),
        "safety": (20, 50),
        "rations": (24, 40),
    },
    "L": {
        "crates": (500, 1500),
        "V": (500, 2000),
        "log": (20000, 100000),
        "report": (200, 1000),
        "W": (1000, 3000),
        "alarms": (2000, 5000),
        "sites": (200, 500),
        "stages": (100, 300),
        "drum": (500, 2000),
        "sensors": (100, 400),
        "safety": (20, 50),
        "rations": (50, 100),
    },
}


def get_tier(case_number):
    """Return the size tier assigned to a case number."""
    return (
        "S"
        if case_number < 20
        else "M" if case_number < 40 else "L" if case_number < 46 else "X"
    )


def make_random(case_number, stream_number):
    """Create an independent, repeatable random stream for one case."""
    return random.Random(SEED * 1_000_000 + case_number * 100 + stream_number)


def generate_rows():
    """Build all workbook rows, keeping each case's random streams independent."""
    global SEED
    data = {s: [] for s in HEADERS}
    serials = set()
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
    for k in range(50):
        t = get_tier(k)
        cfg = R["L" if t == "X" else t]
        g = make_random(k, 0)
        cid = f"{SEED}-{k:02d}"
        scenario = (k % 6) + 1 if k < 46 else {46: 5, 47: 6, 48: 1, 49: 2}[k]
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
        if k == 46:
            nc = g.randint(1500, 3000)
        if k == 47:
            nc = g.randint(12, 60)
        if k == 48:
            V = g.randint(1500, 3000)
        if k == 49:
            logn = g.randint(50000, 100000)
        types = ["D", "S", "H", "S"] + ["J"] * (V - 4)
        pen = [0] + [g.choice([0, 1, 2, 4, 6]) for _ in range(V - 1)]
        for i in range(V):
            data["locations"].append([cid, i, types[i], pen[i]])
        targets = [1, 2, 3]
        er = make_random(k, 20)
        edges = {(i, i + 1) for i in range(V - 1)}
        want = min(3 * V - 1, max(V - 1, int(2.5 * V)))
        while len(edges) < want:
            u, v = er.randrange(V), er.randrange(V)
            if u != v:
                edges.add((min(u, v), max(u, v)))
        em = []
        for j, (u, v) in enumerate(sorted(edges)):
            m, c = er.randint(1, 60), er.randint(1, 100)
            em.append((u, v, m, c))
            data["roads"].append([cid, j, u, v, m, c])
        cr = make_random(k, 1)
        weights = []
        for i in range(nc):
            cat = (
                i % 2
                if scenario == 1
                else (
                    2 + i % 2
                    if scenario == 2
                    else 4 if scenario == 4 and i < nc // 10 else cr.randrange(5)
                )
            )
            wt = cr.randint(1, 20)
            val = cr.randint(10, 100)
            ex = cr.randint(0, 999)
            weights.append(wt)
            while True:
                ser = cr.randint(10_000_000, 99_999_999)
                if ser not in serials:
                    serials.add(ser)
                    break
            data["crates"].append([cid, i + 1, cat, wt, val, ex, ser])
        capacity = max(1, int(sum(weights) * 0.4))
        wr = make_random(k, 2)
        pool = list(range(len(em)))
        wr.shuffle(pool)
        nw = wr.randint(2, 5)
        lim = max(1, len(em) // 4)
        cur = 0
        for wi in range(nw):
            n = min(lim, max(1, (len(pool) - cur) // (nw - wi)))
            for e in pool[cur : cur + n]:
                data["waves"].append([cid, wi, e])
            cur += n
        lr = make_random(k, 3)
        text = "".join(lr.choice(alphabet) for _ in range(logn))
        for p, start in enumerate(range(0, len(text), 10000), 1):
            data["radio_log"].append([cid, p, text[start : start + 10000]])
        for pi, L in enumerate([2, 4, 8, 12, 20, 40]):
            pat = "".join(make_random(k, 30 + pi).choice(alphabet) for _ in range(L))
            cnt = sum(text.startswith(pat, i) for i in range(len(text) - L + 1))
            data["radio_patterns"].append([cid, pi, pat, cnt])
        ra = "".join(make_random(k, 40).choice(alphabet) for _ in range(replen))
        rb = ra[:-1] + "A"
        data["radio_reports"].append([cid, ra, rb])
        edit = int(ra != rb)
        for i in range(W):
            st = (i * 7) % 1200
            fn = min(1440, st + 5 + (i * 13) % 476)
            data["windows"].append([cid, i + 1, st, fn, 1 + i % 100])
        for i in range(alarms):
            data["incidents"].append([cid, i + 1, i // 2, 1 + i % 10])
        sr = make_random(k, 5)
        points = []
        while len(points) < nsites:
            p = (sr.randrange(1000), sr.randrange(1000))
            if p not in points:
                points.append(p)
        # nearest-neighbor tour
        left = set(range(1, nsites))
        order = [0]
        cur = 0
        while left:
            q = min(
                left,
                key=lambda z: (
                    (points[cur][0] - points[z][0]) ** 2
                    + (points[cur][1] - points[z][1]) ** 2,
                    z,
                ),
            )
            order.append(q)
            left.remove(q)
            cur = q
        tl = sum(
            abs(points[order[i]][0] - points[order[(i + 1) % nsites]][0])
            + abs(points[order[i]][1] - points[order[(i + 1) % nsites]][1])
            for i in range(nsites)
        )
        for i, (x, y) in enumerate(points):
            data["sites"].append([cid, i, x, y])
        for i, s in enumerate(order):
            data["tour"].append([cid, i, s])
        for i in range(g.randint(*cfg["stages"]) + 1):
            data["pipeline_dims"].append([cid, i, g.randint(2, 100)])
        drum = g.randint(*cfg["drum"])
        for j in range(1, drum + 1):
            data["drum_prices"].append([cid, j, min(500, j * 2 + j * j % 19 + 1)])
        for v in range(1, ns):
            data["sensor_edges"].append([cid, 0, v])
        sk = max(2, min(ns // 2, ns // 3))
        for v in range(sk):
            data["sensor_cover"].append([cid, v])
        for sw in range(1, nv + 1):
            data["safety_planted"].append([cid, sw, 1])
        for ri in range(3 * nv):
            a1 = ri % nv + 1
            b = a1 % nv + 1
            c = (a1 + 1) % nv + 1
            if len({a1, b, c}) < 3:
                a1, b, c = 1, 2, 3
            data["safety_rules"].append([cid, ri + 1, a1, b, c])
        q = make_random(k, 8)
        vals = [q.randint(1, 1000) for _ in range(nr)]
        bits = [int(i % 3 == 0) for i in range(nr)]
        target = sum(v * b for v, b in zip(vals, bits))
        for i, (v, b) in enumerate(zip(vals, bits)):
            data["rations"].append([cid, i, v, b])
        data["cases"].append(
            [
                cid,
                SEED,
                k,
                t,
                scenario,
                capacity,
                *targets,
                edit,
                tl,
                ns,
                sk,
                nv,
                target,
            ]
        )
        if t == "S":
            data["claims"].append([cid, 0, 0, 0, 0, tl, sk])
    return data


def write_workbook(data, output_path):
    """Write generated rows to sheets in the required order."""
    workbook = Workbook()
    workbook.remove(workbook.active)
    for sheet_name, headers in HEADERS.items():
        worksheet = workbook.create_sheet(sheet_name)
        worksheet.append(headers)
        data[sheet_name].sort(key=lambda row: (row[0], row[1]))
        for row in data[sheet_name]:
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
        else Path(__file__).resolve().parent / "output" / "cases.xlsx"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook_data = generate_rows()
    write_workbook(workbook_data, output_path)
    print(f"Wrote {output_path}: {len(HEADERS)} sheets, 50 cases, seed {SEED}")


if __name__ == "__main__":
    main()
