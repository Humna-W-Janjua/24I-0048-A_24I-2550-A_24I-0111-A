#!/usr/bin/env python3
"""LIFELINE Phase 1 V1–V8 workbook validator.

Usage from the project root:
    python validator/validate_dataset_complete.py output/cases.xlsx

This recomputes checks from workbook data; it does not trust claims, pattern
counts, edit bounds, planted-object lengths, or trap labels. Exact exhaustive
checks are limited to the Tier-S sizes specified by the assignment.
"""
from __future__ import annotations

import argparse
import heapq
import itertools
import math
import re
import sys
from collections import Counter, defaultdict, deque
from functools import lru_cache
from pathlib import Path

from openpyxl import load_workbook

HEADERS = {
    "cases": ["case_id", "group_seed", "case_no", "tier", "scenario", "capacity", "target_0", "target_1", "target_2", "edit_bound", "tour_length", "sensor_nodes", "sensor_k", "safety_vars", "rations_target"],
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
    "claims": ["case_id", "cargo_opt", "window_count_opt", "window_value_opt", "drum_opt", "tour_opt", "cover_min"],
}
ALPHABET = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")
PATTERN_LENGTHS = [2, 4, 8, 12, 20, 40]
TIER_RANGES = {
    "S": {"crates": (8, 20), "locations": (6, 12), "log": (200, 500), "report": (10, 30), "windows": (8, 20), "incidents": (10, 40), "sites": (5, 9), "stages": (4, 8), "drum": (5, 14), "sensors": (6, 14), "safety": (6, 15), "rations": (8, 20)},
    "M": {"crates": (40, 200), "locations": (30, 150), "log": (2000, 10000), "report": (30, 150), "windows": (50, 300), "incidents": (200, 1000), "sites": (10, 16), "stages": (15, 60), "drum": (40, 200), "sensors": (20, 40), "safety": (20, 50), "rations": (24, 40)},
    "L": {"crates": (500, 3000), "locations": (500, 3000), "log": (20000, 100000), "report": (200, 1000), "windows": (1000, 3000), "incidents": (2000, 5000), "sites": (200, 500), "stages": (100, 300), "drum": (500, 2000), "sensors": (100, 400), "safety": (20, 50), "rations": (50, 100)},
}

def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)

def levenshtein(a, b):
    """Exact insertion/deletion/substitution distance, O(len(a)*len(b)) time."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(cur[-1] + 1, prev[j] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]

def kmp_count(text, pattern):
    if not pattern:
        return 0
    pi = [0] * len(pattern)
    j = 0
    for i in range(1, len(pattern)):
        while j and pattern[i] != pattern[j]:
            j = pi[j - 1]
        if pattern[i] == pattern[j]:
            j += 1
            pi[i] = j
    count = j = 0
    for ch in text:
        while j and ch != pattern[j]:
            j = pi[j - 1]
        if ch == pattern[j]:
            j += 1
            if j == len(pattern):
                count += 1
                j = pi[j - 1]
    return count

def connected(n, edges, removed=frozenset()):
    if n <= 0:
        return set()
    adj = [[] for _ in range(n)]
    for idx, (u, v, *_) in enumerate(edges):
        if idx not in removed and 0 <= u < n and 0 <= v < n:
            adj[u].append(v); adj[v].append(u)
    seen = {0}; stack = [0]
    while stack:
        u = stack.pop()
        for v in adj[u]:
            if v not in seen:
                seen.add(v); stack.append(v)
    return seen

def route_metrics(n, roads, destination_penalties):
    """All-pairs hop distance and weighted shortest costs from each source."""
    adj = [[] for _ in range(n)]
    for u, v, minutes, _cable in roads:
        adj[u].append((v, minutes)); adj[v].append((u, minutes))
    hops, costs = [], []
    for source in range(n):
        hd = [10**18] * n; hd[source] = 0; q = deque([source])
        while q:
            u = q.popleft()
            for v, _ in adj[u]:
                if hd[v] == 10**18:
                    hd[v] = hd[u] + 1; q.append(v)
        hops.append(hd)
        dist = [10**30] * n; dist[source] = 0; pq = [(0, source)]
        while pq:
            d, u = heapq.heappop(pq)
            if d != dist[u]:
                continue
            for v, minutes in adj[u]:
                nd = d + minutes + destination_penalties[v]
                if nd < dist[v]:
                    dist[v] = nd; heapq.heappush(pq, (nd, v))
        costs.append(dist)
    return hops, costs, adj

def single_source_weighted(n, roads, destination_penalties, source=0):
    """Dijkstra distances for the specified source only."""
    adj = [[] for _ in range(n)]
    for u, v, minutes, _cable in roads:
        adj[u].append((v, minutes)); adj[v].append((u, minutes))
    dist = [10**30] * n
    dist[source] = 0
    pq = [(0, source)]
    while pq:
        d, u = heapq.heappop(pq)
        if d != dist[u]:
            continue
        for v, minutes in adj[u]:
            nd = d + minutes + destination_penalties[v]
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(pq, (nd, v))
    return dist

def exact_knapsack(crates, capacity):
    dp = [0] * (capacity + 1)
    for c in crates:
        w, v = c["weight"], c["value"]
        for cap in range(capacity, w - 1, -1):
            dp[cap] = max(dp[cap], dp[cap-w] + v)
    return max(dp)

def interval_claims(windows):
    ordered = sorted(windows, key=lambda x: (x["finish"], x["start"], x["window_id"]))
    finishes = [w["finish"] for w in ordered]
    dp_count = [0] * (len(ordered) + 1)
    dp_value = [0] * (len(ordered) + 1)
    import bisect
    for i, w in enumerate(ordered, 1):
        prev = bisect.bisect_right(finishes, w["start"], 0, i - 1)
        dp_count[i] = max(dp_count[i-1], dp_count[prev] + 1)
        dp_value[i] = max(dp_value[i-1], dp_value[prev] + w["value"])
    return dp_count[-1], dp_value[-1]

def tour_length(points, order):
    return sum(abs(points[order[i]][0] - points[order[(i+1) % len(order)]][0]) + abs(points[order[i]][1] - points[order[(i+1) % len(order)]][1]) for i in range(len(order))) if order else 0

def exact_tsp_manhattan(points):
    n = len(points)
    if n <= 1:
        return 0
    # Held-Karp rooted at site 0.
    dp = {(1 << j, j): abs(points[0][0]-points[j][0]) + abs(points[0][1]-points[j][1]) for j in range(1,n)}
    for size in range(2,n):
        for subset in itertools.combinations(range(1,n), size):
            mask = sum(1 << j for j in subset)
            for j in subset:
                prev = mask ^ (1 << j)
                dp[(mask,j)] = min(dp[(prev,k)] + abs(points[k][0]-points[j][0]) + abs(points[k][1]-points[j][1]) for k in subset if k != j)
    full = (1 << n) - 1
    return min(dp[(full ^ 1,j)] + abs(points[j][0]-points[0][0]) + abs(points[j][1]-points[0][1]) for j in range(1,n))

def min_vertex_cover(n, edges):
    for k in range(n+1):
        for chosen in itertools.combinations(range(n), k):
            s = set(chosen)
            if all(u in s or v in s for u,v in edges):
                return k
    return n

def maximum_rod_revenue(prices, length):
    dp = [0] * (length + 1)
    for x in range(1, length+1):
        dp[x] = max(prices[j] + dp[x-j] for j in range(1,x+1))
    return dp[length]

def validate(path):
    errors = []
    def err(cid, message):
        errors.append(f"{cid}: {message}")
    try:
        wb = load_workbook(path, read_only=False, data_only=False)
    except Exception as exc:
        return [f"cannot open workbook: {exc}"]
    if wb.sheetnames != list(HEADERS):
        errors.append(f"V1: expected exact sheet names/order; got {wb.sheetnames}")
    data = {}
    for sheet, expected in HEADERS.items():
        if sheet not in wb.sheetnames:
            errors.append(f"V1: missing sheet {sheet}"); data[sheet] = []; continue
        ws = wb[sheet]
        if ws.merged_cells.ranges:
            errors.append(f"V1: {sheet} contains merged cells")
        actual = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
        if list(actual) != expected:
            errors.append(f"V1: {sheet} header mismatch (got {list(actual)})")
        rows = []
        prior_key = None
        for values in ws.iter_rows(min_row=2, values_only=True):
            if not any(v is not None for v in values):
                errors.append(f"V1: {sheet} contains an empty row")
                continue
            for value in values:
                if isinstance(value, str):
                    if value.startswith("="):
                        errors.append(f"V1: {sheet} contains a formula; values must be written directly")
                    try:
                        value.encode("ascii")
                    except UnicodeEncodeError:
                        errors.append(f"V1: {sheet} contains non-ASCII text")
                        break
            if sheet != "cases" and len(values) >= 2:
                second = values[1]
                second_key = (0, second) if isinstance(second, (int, float)) else (1, str(second))
                key = (str(values[0]), second_key)
                if prior_key is not None and key < prior_key:
                    errors.append(f"V1: {sheet} rows are not sorted by case_id and second column")
                    prior_key = key
                else:
                    prior_key = key
            rows.append(dict(zip(expected, values)))
        data[sheet] = rows
    wb.close()

    cases = data["cases"]
    if len(cases) != 50:
        errors.append(f"V1: expected 50 case rows, found {len(cases)}")
    ids = [r.get("case_id") for r in cases]
    if len(set(ids)) != len(ids):
        errors.append("V1/V3: duplicate case_id values")
    c_by_id = {r.get("case_id"): r for r in cases}
    if len(c_by_id) != 50:
        errors.append("V1: expected 50 distinct case IDs")

    by = {s: defaultdict(list) for s in HEADERS if s != "cases"}
    for sheet in by:
        for row in data[sheet]:
            by[sheet][row.get("case_id")].append(row)
            if row.get("case_id") not in c_by_id:
                err(row.get("case_id", "?"), f"V3: orphan reference on {sheet}")

    case_summaries = {}
    for cid, c in c_by_id.items():
        k, seed = c.get("case_no"), c.get("group_seed")
        if not is_int(k) or not is_int(seed) or not isinstance(cid,str):
            err(cid, "V1: case_no/seed/id has invalid type"); continue
        if not re.fullmatch(rf"{seed}-\d{{2}}", cid) or cid != f"{seed}-{k:02d}":
            err(cid, "V1: case_id must be seed-hyphen-two-digit-case_no")
        if k not in range(50):
            err(cid, "V1: case_no outside 0..49"); continue
        expected_tier = "S" if k < 20 else "M" if k < 40 else "L" if k < 46 else "X"
        if c.get("tier") != expected_tier:
            err(cid, f"V1: expected tier {expected_tier}")
        expected_scenario = k % 6 + 1
        if c.get("scenario") != expected_scenario:
            err(cid, f"V1: scenario must be {expected_scenario}")
        if k < 46 and c.get("scenario") != (k % 6 + 1):
            err(cid, "V1: wrong study mapping")
        tier = "L" if expected_tier == "X" else expected_tier
        ranges = dict(TIER_RANGES[tier])
        if k == 47:
            ranges["crates"] = (12, 60)
        # X trap-specific sizes supersede L ranges only where specified.
        crates, locs, roads, waves = (by[x][cid] for x in ("crates","locations","roads","waves"))
        logs, patterns, reports = by["radio_log"][cid], by["radio_patterns"][cid], by["radio_reports"][cid]
        windows, alarms = by["windows"][cid], by["incidents"][cid]
        sites, tour = by["sites"][cid], by["tour"][cid]
        dims, prices = by["pipeline_dims"][cid], by["drum_prices"][cid]
        sedges, cover = by["sensor_edges"][cid], by["sensor_cover"][cid]
        srules, planted = by["safety_rules"][cid], by["safety_planted"][cid]
        rations, claims = by["rations"][cid], by["claims"][cid]
        # V2 size ranges, with exact X overrides.
        sizes = {"crates": len(crates), "locations": len(locs), "log": sum(len(x.get("text") or "") for x in logs), "report": min([len(reports[0].get("report_a") or ""), len(reports[0].get("report_b") or "")] if reports else [0]), "windows": len(windows), "incidents": len(alarms), "sites": len(sites), "stages": max(0,len(dims)-1), "drum": len(prices), "sensors": c.get("sensor_nodes"), "safety": c.get("safety_vars"), "rations": len(rations)}
        if k == 46: sizes["crates"] = len(crates)
        if k == 47: sizes["crates"] = len(crates)
        if k == 48: sizes["locations"] = len(locs)
        if k == 49: sizes["log"] = sizes["log"]
        for label, val in sizes.items():
            lo, hi = ranges[label]
            if not is_int(val) or not lo <= val <= hi:
                err(cid, f"V2: {label} count/size {val} outside {lo}..{hi}")
        for sheet in by:
            if cid not in by[sheet]:
                err(cid, f"V2: missing rows for {sheet}")
        # Correct IDs and per-row primitive ranges.
        if [r.get("crate_id") for r in crates] != list(range(1,len(crates)+1)):
            err(cid,"V3: crate_id must be consecutive from 1")
        for r in crates:
            if not all(is_int(r.get(x)) for x in ("cat","weight","value","expiry","serial")) or not 0 <= r["cat"] <= 4 or not 1 <= r["weight"] <= 20 or not 10 <= r["value"] <= 100 or not 0 <= r["expiry"] <= 999 or not 10_000_000 <= r["serial"] <= 99_999_999:
                err(cid,"V2: invalid crate category/value/weight/expiry/serial")
        if [r.get("loc_id") for r in locs] != list(range(len(locs))):
            err(cid,"V3: loc_id must be consecutive from zero")
        V=len(locs); types={r.get("loc_id"):r.get("type") for r in locs}; penalties={r.get("loc_id"):r.get("penalty") for r in locs}
        if not locs or types.get(0)!="D" or penalties.get(0)!=0 or not any(x=="S" for x in types.values()) or not any(x=="H" for x in types.values()):
            err(cid,"V3: invalid HQ or missing shelter/hospital")
        if any(t not in {"D","S","H","J"} for t in types.values()) or any(p not in {0,1,2,4,6} for p in penalties.values()):
            err(cid,"V2: invalid location type or penalty")
        targets=[c.get(f"target_{i}") for i in range(3)]
        if len(set(targets))!=3 or any(not is_int(t) or t==0 or types.get(t) not in {"S","H"} for t in targets):
            err(cid,"V3/V6: targets must be distinct existing shelters/hospitals, not HQ")
        if [r.get("road_no") for r in roads] != list(range(len(roads))): err(cid,"V3: road_no must be consecutive from zero")
        roadtuples=[]; pairs=set()
        for r in roads:
            u,v,m,cb=(r.get(x) for x in ("u","v","minutes","cable"))
            if not all(is_int(x) for x in (u,v,m,cb)) or not 0<=u<v<V or not 1<=m<=60 or not 1<=cb<=100:
                err(cid,"V2/V3: invalid road endpoint or cost"); continue
            if (u,v) in pairs: err(cid,"V3: duplicate road pair")
            pairs.add((u,v)); roadtuples.append((u,v,m,cb))
        if not V-1 <= len(roads) <= 3*V: err(cid,"V2: road count outside V-1..3V")
        if len(connected(V,roadtuples)) != V: err(cid,"V4: road network not connected before closures")
        # Closure waves: consecutive IDs, 2..5 nonempty disjoint waves and max size.
        wave_groups=defaultdict(list)
        for r in waves:
            wave_groups[r.get("wave_no")].append(r.get("road_no"))
        wave_numbers = sorted(wave_groups)
        # The brief requires 2–5 waves, but does not prescribe whether labels
        # start at zero or one; accept either consecutive convention.
        valid_wave_labels = wave_numbers in (list(range(len(wave_numbers))), list(range(1,len(wave_numbers)+1)))
        if not 2<=len(wave_groups)<=5 or not valid_wave_labels:
            err(cid,"V2/V3: wave numbers must identify 2..5 consecutive nonempty waves")
        used=set(); maxwave=max(1,len(roads)//4)
        for wn, refs in wave_groups.items():
            if not 1<=len(refs)<=maxwave: err(cid,f"V2/V4: wave {wn} size outside 1..{maxwave}")
            for ref in refs:
                if not is_int(ref) or not 0<=ref<len(roads): err(cid,f"V3: wave {wn} references missing road {ref}")
                if ref in used: err(cid,"V4: closure waves are not disjoint")
                used.add(ref)
        # Capacity, crate serial uniqueness.
        total_weight=sum(r.get("weight",0) for r in crates if is_int(r.get("weight")))
        if not is_int(c.get("capacity")) or total_weight<=0 or not .10*total_weight <= c["capacity"] <= .70*total_weight:
            err(cid,"V2: capacity must be 10%-70% of total crate weight")
        if len({r.get("serial") for r in crates}) != len(crates): err(cid,"V3: duplicate serial within case")
        # Radio log, patterns and reports.
        if [r.get("part") for r in logs] != list(range(1,len(logs)+1)): err(cid,"V3/V5: radio parts must be consecutive from 1")
        log="".join((r.get("text") or "") for r in sorted(logs,key=lambda r:(r.get("part") or 0)))
        if any(not isinstance(r.get("text"),str) or len(r["text"])>10000 or any(ch not in ALPHABET for ch in r["text"]) for r in logs): err(cid,"V2/V5: log cell exceeds limit or uses invalid alphabet")
        if [r.get("pattern_no") for r in patterns] != list(range(6)) or len(patterns)!=6: err(cid,"V3/V5: require exactly six pattern_no values 0..5")
        actual_counts=[]
        for i,r in enumerate(sorted(patterns,key=lambda x:x.get("pattern_no",-1))):
            pat=r.get("pattern") or ""
            expected_len=PATTERN_LENGTHS[i] if i<6 else -1
            if len(pat)!=expected_len or any(ch not in ALPHABET for ch in pat): err(cid,f"V2/V5: pattern {i} has invalid length/alphabet")
            count=kmp_count(log,pat) if pat else 0; actual_counts.append(count)
            if r.get("count")!=count: err(cid,f"V5: pattern {i} count incorrect (reported {r.get('count')}, recomputed {count})")
        if sum(x>0 for x in actual_counts)<2 or not any(x==0 for x in actual_counts): err(cid,"V5: pattern occurrence mix requires >=2 occurring and >=1 absent")
        if len(reports)!=1: err(cid,"V2/V5: require one radio_reports row")
        elif isinstance(reports[0].get("report_a"),str) and isinstance(reports[0].get("report_b"),str):
            a,b=reports[0]["report_a"],reports[0]["report_b"]
            if min(len(a),len(b))<ranges["report"][0] or max(len(a),len(b))>ranges["report"][1]: err(cid,"V2: report lengths outside tier range")
            if any(ch not in ALPHABET for ch in a+b): err(cid,"V5: report uses invalid alphabet")
            ed=levenshtein(a,b)
            if not is_int(c.get("edit_bound")) or not ed<=c["edit_bound"]<=len(a)+len(b): err(cid,f"V5: edit_bound must be between true distance {ed} and len(a)+len(b)")
        # Windows and incident checks.
        if [r.get("window_id") for r in windows] != list(range(1,len(windows)+1)): err(cid,"V3: window IDs must be consecutive from 1")
        for r in windows:
            s,f,v=r.get("start"),r.get("finish"),r.get("value")
            if not all(is_int(x) for x in (s,f,v)) or not 0<=s<f<=1440 or not 5<=f-s<=480 or not 1<=v<=100: err(cid,"V2: invalid window time/duration/value")
        if len(windows)>=8:
            touches=sum(1 for i,x in enumerate(windows) for y in windows[i+1:] if x.get("finish")==y.get("start") or y.get("finish")==x.get("start"))
            if touches<2: err(cid,"V7: at least two window pairs must touch")
        if [r.get("alarm_id") for r in alarms] != list(range(1,len(alarms)+1)): err(cid,"V3: alarm IDs must be consecutive from 1")
        ticks=[r.get("tick") for r in alarms]
        if any(not is_int(x) or x<0 for x in ticks) or ticks!=sorted(ticks): err(cid,"V2/V3: ticks must be nonnegative and nondecreasing")
        if any(not is_int(r.get("priority")) or not 1<=r["priority"]<=10 for r in alarms): err(cid,"V2: alarm priorities must be 1..10")
        if expected_tier in {"M","L"} and alarms:
            last=max(ticks) if all(is_int(x) for x in ticks) else 0
            rate=len(alarms)/(last+1)
            distinct={r.get("priority") for r in alarms}
            if not 1.2<=rate<=1.8 or len(distinct)<6 or 1 not in distinct: err(cid,f"V7: M/L incident density/priorities invalid (rate={rate:.3f})")
        # Sites/tour exact recomputation.
        if [r.get("site_no") for r in sites]!=list(range(len(sites))): err(cid,"V3: site_no must be consecutive from zero")
        points={r.get("site_no"):(r.get("x"),r.get("y")) for r in sites}
        if len(set(points.values()))!=len(points) or any(not all(is_int(x) and 0<=x<=999 for x in xy) for xy in points.values()): err(cid,"V2/V3: site coordinates duplicated or invalid")
        ordered_tour=sorted(tour,key=lambda r:(r.get("step") if is_int(r.get("step")) else -1))
        order=[r.get("site_no") for r in ordered_tour]
        if [r.get("step") for r in ordered_tour]!=list(range(len(sites))) or order!=list(range(len(sites))) and (len(order)!=len(sites) or set(order)!=set(range(len(sites))) or not order or order[0]!=0):
            err(cid,"V6: tour steps must be consecutive and tour a site permutation starting at 0")
        elif order:
            length=tour_length(points,order)
            if c.get("tour_length")!=length: err(cid,f"V5/V6: tour_length incorrect (reported {c.get('tour_length')}, recomputed {length})")
            if expected_tier in {"L","X"}:
                current=0; left=set(range(1,len(points))); nn=[0]
                while left:
                    nxt=min(left,key=lambda j:((points[current][0]-points[j][0])**2+(points[current][1]-points[j][1])**2,j)); nn.append(nxt); left.remove(nxt); current=nxt
                if length>tour_length(points,nn): err(cid,"V6: L/X planted tour longer than nearest-unvisited baseline")
        # Pipeline and drum.
        if [r.get("idx") for r in dims]!=list(range(len(dims))) or len(dims)<2 or any(not is_int(r.get("dim")) or not 2<=r["dim"]<=100 for r in dims): err(cid,"V2/V3: pipeline dims must be n+1 values 2..100 with idx 0..n")
        if [r.get("length") for r in prices]!=list(range(1,len(prices)+1)) or any(not is_int(r.get("price")) or not 1<=r["price"]<=500 for r in prices): err(cid,"V2/V3: drum lengths/prices invalid")
        if prices and all(r["price"]*prices[0]["length"]==prices[0]["price"]*r["length"] for r in prices): err(cid,"V7: drum prices must not all be proportional to length")
        # Sensor graph and planted cover.
        nn=c.get("sensor_nodes"); kk=c.get("sensor_k")
        if not is_int(nn) or not is_int(kk) or not 2<=kk<=nn/2: err(cid,"V2: invalid sensor_nodes or sensor_k")
        se=[]; spairs=set()
        for r in sedges:
            u,v=r.get("u"),r.get("v")
            if not is_int(u) or not is_int(v) or not 0<=u<v<nn: err(cid,"V3: invalid sensor edge endpoint"); continue
            if (u,v) in spairs: err(cid,"V3: duplicate sensor edge")
            spairs.add((u,v)); se.append((u,v))
        if len(se)<max(0,nn-1): err(cid,"V2: sensor graph must contain at least n-1 edges")
        cv=[r.get("node") for r in cover]; cvset=set(cv)
        if len(cv)!=kk or len(cvset)!=len(cv) or any(not is_int(x) or not 0<=x<nn for x in cv) or any(u not in cvset and v not in cvset for u,v in se): err(cid,"V3/V6: planted cover invalid or misses an edge")
        # Safety rules and planted assignment.
        nv=c.get("safety_vars")
        if not is_int(nv) or not 1<=nv: err(cid,"V2: safety_vars invalid")
        if [r.get("switch") for r in planted]!=list(range(1,nv+1)) or any(r.get("value") not in (0,1) for r in planted): err(cid,"V3/V6: planted safety assignment must define all switches 1..n with 0/1 values")
        assignment={r.get("switch"):r.get("value") for r in planted}
        for r in srules:
            lits=[r.get(f"lit_{i}") for i in (1,2,3)]
            if any(not is_int(x) or x==0 or abs(x)>nv for x in lits) or len({abs(x) for x in lits if is_int(x)})!=3: err(cid,"V2/V3: each safety clause needs 3 nonzero literals on different valid switches"); continue
            if not any(assignment.get(abs(x))==(1 if x>0 else 0) for x in lits): err(cid,"V6: planted safety assignment does not satisfy all rules")
        density=len(srules)/nv if is_int(nv) and nv else 0
        if not 2<=density<=6: err(cid,"V2: safety rules per variable must be 2..6")
        # Rations.
        if [r.get("item") for r in rations]!=list(range(len(rations))) or any(not is_int(r.get("value")) or not 1<=r["value"]<=1000 or r.get("planted") not in (0,1) for r in rations): err(cid,"V2/V3: invalid ration item/value/planted bit")
        total=sum(r["value"]*r["planted"] for r in rations if is_int(r.get("value")) and r.get("planted") in (0,1))
        if not rations or total<=0 or total!=c.get("rations_target"): err(cid,"V6: planted rations must sum to positive rations_target")
        # Claims for tier S: independently recompute all six optimum claims.
        if expected_tier=="S":
            if len(claims)!=1: err(cid,"V5: tier S needs exactly one claims row")
            else:
                cl=claims[0]
                optcargo=exact_knapsack(crates,c.get("capacity",0)) if is_int(c.get("capacity")) and c["capacity"]>=0 else None
                wc,wv=interval_claims(windows)
                optdrum=maximum_rod_revenue({r["length"]:r["price"] for r in prices},len(prices)) if prices and len(prices)==max(r["length"] for r in prices) else None
                opttour=exact_tsp_manhattan([points[i] for i in range(len(points))]) if len(points)<=12 and len(points)>=1 else None
                optcover=min_vertex_cover(nn,se) if is_int(nn) and 0<=nn<=20 else None
                actual={"cargo_opt":optcargo,"window_count_opt":wc,"window_value_opt":wv,"drum_opt":optdrum,"tour_opt":opttour,"cover_min":optcover}
                for key,val in actual.items():
                    if val is None or cl.get(key)!=val: err(cid,f"V5: incorrect {key} claim (expected {val}, found {cl.get(key)})")
        elif claims:
            err(cid,"V5: claims rows must be present only for tier S")
        # Story signatures cases 0..45.
        if k<46:
            scenario=k%6+1; E=len(roads); degree=2*E/V if V else 0; cats=Counter(r.get("cat") for r in crates); totalc=len(crates)
            if scenario==1:
                if not 2.2<=degree<=3.2 or sum(p>=2 for p in penalties.values())/max(1,V)<.40 or sum(cats[x] for x in (0,1))/max(1,totalc)<.55 or len(wave_groups)<3: err(cid,"V7: Delta Flood signature failed")
            elif scenario==2:
                if not 2.0<=degree<=2.6 or sum(cats[x] for x in (2,3))/max(1,totalc)<.45 or (sum(r["priority"] for r in alarms)/len(alarms) if alarms else 0)<6: err(cid,"V7: Mountain Earthquake signature failed")
            elif scenario==3:
                if sum(t=="S" for t in types.values())/max(1,V)<.25 or len(wave_groups)<3: err(cid,"V7: Coastal Cyclone shelter/wave signature failed")
                overlaps=sum(1 for i,x in enumerate(windows) for y in windows[i+1:] if max(x.get("start",0),y.get("start",0))<min(x.get("finish",0),y.get("finish",0)))
                # Average number of other windows overlapped by each window.
                if windows and (2*overlaps/len(windows))<2: err(cid,"V7: Coastal Cyclone average window-overlap requirement failed")
                if len(set(log))<30: err(cid,"V7: Coastal Cyclone log must use at least 30 symbols")
            elif scenario==4:
                if degree<3.5 or sum(r.get("cat")==4 for r in crates)/max(1,totalc)<.10: err(cid,"V7: Urban Flash Flood degree/rare-crate signature failed")
                if expected_tier in {"M","L"} and alarms:
                    rate=len(alarms)/(max(r["tick"] for r in alarms)+1)
                    if rate<1.5: err(cid,"V7: Urban Flash Flood alarm rate below 1.5 per tick")
            elif scenario==5:
                degree_seq=[0]*V
                for u,v,*_ in roadtuples: degree_seq[u]+=1; degree_seq[v]+=1
                if degree>2.4 or (degree_seq and max(degree_seq)>4) or len(wave_groups)<3: err(cid,"V7: Landslide Corridor degree/max-degree/wave signature failed")
                # Farthest unweighted distance from HQ.
                adj=[[] for _ in range(V)]
                for u,v,*_ in roadtuples: adj[u].append(v); adj[v].append(u)
                dist=[-1]*V; dist[0]=0; q=deque([0])
                while q:
                    u=q.popleft()
                    for v in adj[u]:
                        if dist[v]<0: dist[v]=dist[u]+1; q.append(v)
                if max(dist,default=0)<V//4: err(cid,"V7: landslide farthest road distance below floor(V/4)")
                closed={r["road_no"] for r in waves}
                if len(connected(V,roadtuples,closed))==V: err(cid,"V7: all-wave closures must make at least one target unreachable")
            elif scenario==6:
                if sum(cats[x] for x in (1,2))/max(1,totalc)<.55 or sum(r.get("expiry",1000)<=300 for r in crates)/max(1,totalc)<.50 or (Counter(log).most_common(1)[0][1]/len(log) if log else 0)<.25: err(cid,"V7: Outbreak Camp category/expiry/repeated-symbol signature failed")
        # Trap constraints.
        if k==46:
            if not 1500<=len(crates)<=3000: err(cid,"V8: trap 46 crate count outside 1500..3000")
            fields=[ [r.get("value") for r in crates], [r.get("weight") for r in crates], [r.get("expiry") for r in crates], [r.get("serial") for r in crates], [r.get("value",0)/r.get("weight",1) for r in crates] ]
            monotone=sum(all(a<=b for a,b in zip(xs,xs[1:])) or all(a>=b for a,b in zip(xs,xs[1:])) for xs in fields)
            if monotone<3: err(cid,"V8: trap 46 fewer than three monotone crate fields")
        if k==47:
            if not 12<=len(crates)<=60: err(cid,"V8: trap 47 crate count outside 12..60")
            cap=c.get("capacity",0); left=cap; greedy=0
            for item in sorted(crates,key=lambda x:(-x["value"]/x["weight"],x["crate_id"])):
                if item["weight"]<=left: greedy+=item["value"]; left-=item["weight"]
            best=exact_knapsack(crates,cap)
            if best<=0 or greedy>0.60*best: err(cid,f"V8: trap 47 greedy ratio {greedy}/{best} exceeds 60%")
        if k==48:
            if not 1500<=V<=3000: err(cid,"V8: trap 48 location count outside 1500..3000")
            if V<=3000:
                adj=[[] for _ in range(V)]
                for u,v,*_ in roadtuples: adj[u].append(v); adj[v].append(u)
                far=0
                for s in range(V):
                    d=[-1]*V; d[s]=0; q=deque([s])
                    while q:
                        u=q.popleft()
                        for v in adj[u]:
                            if d[v]<0: d[v]=d[u]+1; q.append(v)
                    far=max(far,max(d))
                if far<500: err(cid,f"V8: trap 48 graph diameter {far} < 500")
                # For each target, compare minimum cost among hop-minimal routes with weighted shortest cost.
                for target in targets:
                    hdist=[10**9]*V; hdist[0]=0; q=deque([0])
                    while q:
                        u=q.popleft()
                        for v in adj[u]:
                            if hdist[v]==10**9: hdist[v]=hdist[u]+1; q.append(v)
                    if hdist[target]>=10**9: continue
                    layer=[10**18]*V; layer[0]=0
                    for d in range(hdist[target]):
                        nxt=[10**18]*V
                        for u,v,m,_ in roadtuples:
                            if hdist[u]==d and hdist[v]==d+1: nxt[v]=min(nxt[v],layer[u]+m+penalties[v])
                            if hdist[v]==d and hdist[u]==d+1: nxt[u]=min(nxt[u],layer[v]+m+penalties[u])
                        layer=nxt
                    shortest_road_cost=layer[target]
                    weighted=single_source_weighted(V,roadtuples,penalties,0)[target]
                    if shortest_road_cost>=1.5*weighted:
                        break
                else: err(cid,"V8: trap 48 no target satisfies weighted-vs-fewest-road cost ratio")
        if k==49:
            if not 50000<=len(log)<=100000: err(cid,"V8: trap 49 log length outside 50000..100000")
            repetitive=False
            for period in range(1,9):
                if len(log)>=period and sum(log[i]==log[i%period] for i in range(len(log)))/len(log)>=.90:
                    repetitive=True; break
            if not repetitive: err(cid,"V8: trap 49 log is not >=90% repetition of a block <=8")
            matched=0
            for r in patterns:
                pat=r.get("pattern") or ""
                if len(pat)<2: continue
                # KMP-like scan for the prefix; positions where prefix occurs.
                if kmp_count(log,pat[:-1]) >= math.ceil(max(0,len(log)-len(pat)+2)/2):
                    matched+=1
            if matched<4: err(cid,f"V8: trap 49 only {matched} patterns meet near-miss prefix frequency")
        # Per-case data for cross-case novelty and study route/knapsack variation.
        case_summaries[cid]={"k":k,"scenario":c.get("scenario"),"crates":crates,"roads":roadtuples,"locations":locs,"windows":windows,"alarms":alarms,"sites":sites,"dims":dims,"prices":prices,"log":log,"sensors":(nn,se),"safety":(nv,srules)}

    # Global serial uniqueness, case numbering/seed consistency, claims scope.
    serials=[r.get("serial") for r in data["crates"]]
    if len(serials)!=len(set(serials)): errors.append("V3: serials must be globally unique")
    if cases:
        seeds={r.get("group_seed") for r in cases}
        if len(seeds)!=1: errors.append("V1: all cases must use one group seed")
        if sorted(r.get("case_no") for r in cases if is_int(r.get("case_no")))!=list(range(50)): errors.append("V1/V3: case_no must be exactly 0..49")
    # Variety: >=5 S cases where value/kg greedy fails to achieve optimum.
    s_cases=[(cid,c) for cid,c in c_by_id.items() if is_int(c.get("case_no")) and c["case_no"]<20]
    greedy_gap=0; route_gap=0
    for cid,c in s_cases:
        cs=by["crates"][cid]; cap=c.get("capacity",0); left=cap; got=0
        if is_int(cap) and cap>=0:
            for x in sorted(cs,key=lambda x:(-x.get("value",0)/max(1,x.get("weight",1)),x.get("crate_id",0))):
                if x.get("weight",cap+1)<=left: got+=x["value"]; left-=x["weight"]
            if got<exact_knapsack(cs,cap): greedy_gap+=1
        # Target route gap: a minimum-hop route is costlier than weighted shortest route.
        info=case_summaries.get(cid)
        if info and info["roads"]:
            V=len(info["locations"]); case_row=c; destpen={r["loc_id"]:r["penalty"] for r in info["locations"]}
            hops,costs,_=route_metrics(V,info["roads"],destpen)
            if any(hops[0][t]<10**18 and hops[0][t]>=0 and costs[0][t]<10**30 and _min_hop_cost(V,info["roads"],destpen,t)>costs[0][t] for t in [case_row.get(f"target_{j}") for j in range(3)] if is_int(t) and 0<=t<V): route_gap+=1
    if greedy_gap<5: errors.append(f"V7 variety: only {greedy_gap} tier-S cases have value/kg greedy suboptimal")
    if route_gap<5: errors.append(f"V7 variety: only {route_gap} tier-S cases have a costlier fewest-road route")
    ml=[(cid,c) for cid,c in c_by_id.items() if is_int(c.get("case_no")) and 20<=c["case_no"]<=45]
    densities=[]
    for cid,c in ml:
        n=c.get("safety_vars",0); d=len(by["safety_rules"][cid])/n if is_int(n) and n else 0; densities.append(d)
        if not 2.5<=d<=6: err(cid,"V7 variety: M/L rules per switch outside 2.5..6")
    if len([x for x in densities if x<3.5])<5: errors.append("V7 variety: fewer than 5 M/L cases below 3.5 rules/switch")
    if len([x for x in densities if 3.5<=x<=4.8])<8: errors.append("V7 variety: fewer than 8 M/L cases in 3.5..4.8 rules/switch")
    if len([x for x in densities if x>4.8])<5: errors.append("V7 variety: fewer than 5 M/L cases above 4.8 rules/switch")
    # Module novelty: compare exact normalized data per required decision module; only cases with >=8 records.
    modules={"A": ["crates"],"B":["locations","roads","waves"],"C":["windows"],"D":["incidents"],"E":["radio_log","radio_patterns","radio_reports"],"F":["roads"],"G":["pipeline_dims","drum_prices"],"H":["safety_rules","safety_planted","rations","sites","tour","sensor_edges","sensor_cover"],"I":["sites","crates"]}
    for module,sheets in modules.items():
        seen={}
        for cid in c_by_id:
            rows=[]
            for sh in sheets:
                rr=by[sh][cid]
                rows.append(tuple(tuple(r.get(h) for h in HEADERS[sh][1:]) for r in rr))
            # A module qualifies if any participating component has size at least 8.
            qualifies=any(len(by[sh][cid])>=8 for sh in sheets)
            if not qualifies: continue
            sig=repr(tuple(rows))
            if sig in seen: err(cid,f"V7 variety: module {module} duplicates {seen[sig]} for size >=8")
            else: seen[sig]=cid
    return errors

def _min_hop_cost(n, roads, penalties, target):
    """Minimum weighted cost among routes using the minimum number of roads."""
    adj=[[] for _ in range(n)]
    for u,v,m,_ in roads: adj[u].append((v,m)); adj[v].append((u,m))
    hops=[10**9]*n; hops[0]=0; q=deque([0])
    while q:
        u=q.popleft()
        for v,_ in adj[u]:
            if hops[v]==10**9: hops[v]=hops[u]+1; q.append(v)
    if hops[target]>=10**9: return 10**30
    dp=[10**30]*n; dp[0]=0
    for d in range(hops[target]):
        ndp=[10**30]*n
        for u in range(n):
            if hops[u]!=d: continue
            for v,m in adj[u]:
                if hops[v]==d+1: ndp[v]=min(ndp[v],dp[u]+m+penalties[v])
        dp=ndp
    return dp[target]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook",nargs="?",default=str(Path(__file__).resolve().parents[1]/"output"/"cases.xlsx"))
    args=parser.parse_args()
    errors=validate(args.workbook)
    print(f"Workbook: {args.workbook}")
    if errors:
        print(f"VALIDATION RESULT: FAIL ({len(errors)} broken rules)")
        for e in errors: print(" - "+e)
        return 1
    print("VALIDATION RESULT: PASS (V1–V8 checks implemented by this script)")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
