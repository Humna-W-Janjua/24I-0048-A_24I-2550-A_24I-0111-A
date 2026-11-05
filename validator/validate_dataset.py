
import argparse
import sys
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook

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


def validate(workbook_path):
    """Run the documented subset of structural and integrity checks."""
    errors = []
    wb = load_workbook(workbook_path, read_only=True, data_only=True)
    if wb.sheetnames != list(HEADERS):
        errors.append(
            f"Expected exact sheet order {list(HEADERS)}, got {wb.sheetnames}"
        )
    sheet_rows = {}
    for sheet_name, headers in HEADERS.items():
        if sheet_name not in wb.sheetnames:
            continue
        worksheet = wb[sheet_name]
        actual_headers = [
            cell.value for cell in next(worksheet.iter_rows(min_row=1, max_row=1))
        ]
        if actual_headers != headers:
            errors.append(f"{sheet_name}: incorrect header")
        sheet_rows[sheet_name] = [
            dict(zip(headers, row))
            for row in worksheet.iter_rows(min_row=2, values_only=True)
            if any(value is not None for value in row)
        ]
    cases = sheet_rows.get("cases", [])
    ids = {x.get("case_id") for x in cases}
    if len(cases) != 50 or len(ids) != 50:
        errors.append(
            f"cases: expected 50 distinct rows, got {len(cases)} rows/{len(ids)} IDs"
        )

    def rows_by_case(sheet_name):
        """Group a sheet's rows by their case ID for simple lookups."""
        grouped_rows = defaultdict(list)
        for row in sheet_rows.get(sheet_name, []):
            grouped_rows[row.get("case_id")].append(row)
        return grouped_rows

    crates, locs, roads, waves, rations, edges, covers, sites, tours, planted, rules = (
        map(
            rows_by_case,
            [
                "crates",
                "locations",
                "roads",
                "waves",
                "rations",
                "sensor_edges",
                "sensor_cover",
                "sites",
                "tour",
                "safety_planted",
                "safety_rules",
            ],
        )
    )
    serials = []
    for c in cases:
        cid = c["case_id"]
        k = c["case_no"]
        seed = c["group_seed"]
        want = f"{seed}-{k:02d}"
        tier = "S" if k < 20 else "M" if k < 40 else "L" if k < 46 else "X"
        if cid != want:
            errors.append(f"{cid}: ID does not match seed/case number")
        if c["tier"] != tier:
            errors.append(f"{cid}: wrong tier")
        if k < 46 and c["scenario"] != k % 6 + 1:
            errors.append(f"{cid}: wrong scenario")
        L = locs[cid]
        V = len(L)
        lids = {r["loc_id"] for r in L}
        if not L or L[0]["loc_id"] != 0 or L[0]["type"] != "D" or L[0]["penalty"] != 0:
            errors.append(f"{cid}: invalid HQ")
        if not any(x["type"] == "S" for x in L) or not any(x["type"] == "H" for x in L):
            errors.append(f"{cid}: missing shelter/hospital")
        for i in range(3):
            z = c[f"target_{i}"]
            if (
                z not in lids
                or z == 0
                or (
                    z in lids
                    and next(x for x in L if x["loc_id"] == z)["type"] not in ("S", "H")
                )
            ):
                errors.append(f"{cid}: invalid target {z}")
        E = roads[cid]
        adj = defaultdict(set)
        pairs = set()
        for e in E:
            u, v = e["u"], e["v"]
            if not isinstance(u, int) or not isinstance(v, int) or not 0 <= u < v < V:
                errors.append(f"{cid}: bad road endpoints/order")
                continue
            if (u, v) in pairs:
                errors.append(f"{cid}: duplicate road pair")
            pairs.add((u, v))
            adj[u].add(v)
            adj[v].add(u)
            if not 1 <= e["minutes"] <= 60 or not 1 <= e["cable"] <= 100:
                errors.append(f"{cid}: road fields outside range")
        seen = {0}
        stack = [0]
        while stack:
            u = stack.pop()
            for v in adj[u] - seen:
                seen.add(v)
                stack.append(v)
        if len(seen) != V:
            errors.append(f"{cid}: disconnected road network")
        used = set()
        for w in waves[cid]:
            n = w["road_no"]
            if not isinstance(n, int) or not 0 <= n < len(E):
                errors.append(f"{cid}: wave references missing road")
            if n in used:
                errors.append(f"{cid}: closure waves overlap")
            used.add(n)
        C = crates[cid]
        serials.extend(x["serial"] for x in C)
        if any(
            not (
                0 <= x["cat"] <= 4
                and 1 <= x["weight"] <= 20
                and 10 <= x["value"] <= 100
                and 0 <= x["expiry"] <= 999
            )
            for x in C
        ):
            errors.append(f"{cid}: crate value out of bounds")
        R = rations[cid]
        if (
            any(x["planted"] not in (0, 1) or not 1 <= x["value"] <= 1000 for x in R)
            or sum(x["value"] * x["planted"] for x in R) != c["rations_target"]
        ):
            errors.append(f"{cid}: ration selection invalid or target mismatch")
        cv = {x["node"] for x in covers[cid]}
        if len(cv) != c["sensor_k"] or any(
            e["u"] not in cv and e["v"] not in cv for e in edges[cid]
        ):
            errors.append(f"{cid}: sensor cover invalid")
        assignment = {x["switch"]: x["value"] for x in planted[cid]}
        for rule in rules[cid]:
            if not any(
                assignment.get(abs(rule[f"lit_{i}"])) == int(rule[f"lit_{i}"] > 0)
                for i in (1, 2, 3)
            ):
                errors.append(f"{cid}: safety assignment violates rule")
                break
        order = [x["site_no"] for x in sorted(tours[cid], key=lambda x: x["step"])]
        if sorted(order) != list(range(len(sites[cid]))) or (order and order[0] != 0):
            errors.append(f"{cid}: tour is not a permutation starting at zero")
    if len(serials) != len(set(serials)):
        errors.append("crate serials not globally unique")
    for sh, rs in sheet_rows.items():
        if any(r.get("case_id") not in ids for r in rs):
            errors.append(f"{sh}: orphan case reference")
    wb.close()
    return errors


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "workbook",
        nargs="?",
        default=str(
            Path(__file__).resolve().parents[1] / "generator/output/cases.xlsx"
        ),
    )
    a = p.parse_args()
    try:
        e = validate(a.workbook)
    except Exception as ex:
        print(f"ERROR opening/checking workbook: {ex}")
        return 2
    print(f"Workbook: {a.workbook}")
    print(
        "Implemented: sheet order/names/headers; case count/identity/tier/scenario; HQ and target validity; road endpoints/uniqueness/connectivity/basic bounds; wave road references/disjointness; crate bounds and serial uniqueness; ration target; sensor cover; planted safety assignment; tour permutation; orphan case references."
    )
    print(
        "Skipped (not PASSed): full tier ranges and IDs/consecutiveness; all story signatures and variety constraints; wave cardinalities; complete radio/pattern/edit-distance checks; window and incident checks; tour length/optimality; pipeline/drum constraints; optimal claims; all four trap guarantees; rejection tests/broken copies."
    )
    if e:
        print(f"CORE CHECK RESULT: FAIL ({len(e)} issues)")
        [print(" - " + x) for x in e]
        return 1
    print(
        "CORE CHECK RESULT: PASS (implemented checks only; full specification compliance NOT established)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
