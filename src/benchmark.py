import csv
import math
import multiprocessing as mp
import os
import statistics
import time
import tracemalloc
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats

from src.loader import MasterDataset
from src.sampler import (
    sample_tier_cases,
    pool_crates,
    pool_windows,
    generate_synthetic_network,
)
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
    naive_search_overlapping,
    edit_distance_dp,
    edit_distance_memoized,
    huffman_encode,
    fixed_6bit_encode,
)
from src.modules.mod_f_network import kruskal_mst_reachable, prim_mst_reachable


DNF_TIMEOUT_S = 300.0  # 5-minute DNF cutoff (Section 7.3)


def _worker_measure(func, args, out_q):
    """Runs 1 discarded warm-up + 5 timed single-threaded runs + tracemalloc peak memory."""
    try:
        # 1 discarded warm-up run
        res = func(*args)
        ops = int(res.get("ops", 0))

        # Peak memory beyond input
        tracemalloc.start()
        func(*args)
        _, peak_mem = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        # 5 timed runs (excluding data loading)
        times = []
        for _ in range(5):
            t0 = time.perf_counter()
            func(*args)
            t1 = time.perf_counter()
            times.append(t1 - t0)

        med = statistics.median(times)
        q75, q25 = np.percentile(times, [75, 25])
        iqr = float(q75 - q25)
        out_q.put(("OK", med, iqr, ops, int(peak_mem), ""))
    except Exception as exc:
        out_q.put(("FAIL", 0.0, 0.0, 0, 0, str(exc)))


def measure_with_dnf(func, args, timeout_s: float = DNF_TIMEOUT_S) -> tuple:
    """Enforces the 5-minute (300s) DNF rule cleanly using a child process."""
    q = mp.Queue()
    p = mp.Process(target=_worker_measure, args=(func, args, q))
    p.start()
    p.join(timeout=timeout_s)
    if p.is_alive():
        p.terminate()
        p.join()
        return ("DNF", timeout_s, 0.0, 0, 0, f"Exceeded {timeout_s}s DNF cutoff")
    if not q.empty():
        return q.get()
    return ("FAIL", 0.0, 0.0, 0, 0, "Worker exited without result")


def fit_loglog_regression(sizes: list, times: list) -> dict:
    """Least-squares log-log regression with slope, 95% CI, and R^2."""
    xs = np.log10(np.array(sizes, dtype=float))
    ys = np.log10(np.maximum(np.array(times, dtype=float), 1e-9))
    res = stats.linregress(xs, ys)
    n = len(xs)
    t_crit = stats.t.ppf(0.975, df=max(1, n - 2))
    ci_half = t_crit * res.stderr
    return {
        "slope": float(res.slope),
        "intercept": float(res.intercept),
        "ci_low": float(res.slope - ci_half),
        "ci_high": float(res.slope + ci_half),
        "r_squared": float(res.rvalue ** 2),
    }


def make_comparison_plot(
    rows: list,
    module_code: str,
    experiment_name: str,
    title: str,
    xlabel: str,
    out_path: str,
    series_labels: dict,
):
    """Generates publication-ready log-log runtime + operation count dual-panel plots."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.0), dpi=160)
    palette = ["#B91C1C", "#1D4ED8", "#047857", "#D97706"]

    algos = list(series_labels.keys())
    for idx, alg in enumerate(algos):
        sub = [
            r for r in rows
            if r["module"] == module_code and r["experiment"] == experiment_name
            and r["algorithm"] == alg and r["status"] == "OK"
        ]
        if not sub:
            continue
        sub.sort(key=lambda r: r["size"])
        sz = [r["size"] for r in sub]
        tm = [r["time_s"] * 1000.0 for r in sub]  # milliseconds
        iqr = [r["time_iqr_s"] * 1000.0 for r in sub]
        ops = [r["ops"] for r in sub]

        fit = fit_loglog_regression(sz, [r["time_s"] for r in sub])
        lbl = f"{series_labels[alg]} (slope={fit['slope']:.2f}, R²={fit['r_squared']:.3f})"
        color = palette[idx % len(palette)]

        ax1.errorbar(sz, tm, yerr=iqr, marker="o", linewidth=2, capsize=3, color=color, label=lbl)
        ax2.plot(sz, ops, marker="s", linestyle="--", linewidth=2, color=color, label=series_labels[alg])

    ax1.set_xscale("log")
    ax1.set_yscale("log")
    ax1.set_xlabel(xlabel, fontsize=10, fontweight="bold")
    ax1.set_ylabel("Median Runtime (ms, log scale)", fontsize=10, fontweight="bold")
    ax1.set_title("Runtime Scaling (Median ± IQR)", fontsize=11, fontweight="bold")
    ax1.grid(True, which="both", linestyle=":", alpha=0.6)
    ax1.legend(fontsize=8.5)

    ax2.set_xscale("log")
    ax2.set_yscale("log")
    ax2.set_xlabel(xlabel, fontsize=10, fontweight="bold")
    ax2.set_ylabel("Family Operation Count (log scale)", fontsize=10, fontweight="bold")
    ax2.set_title("Exact Operation Count Growth", fontsize=11, fontweight="bold")
    ax2.grid(True, which="both", linestyle=":", alpha=0.6)
    ax2.legend(fontsize=8.5)

    fig.suptitle(title, fontsize=12.5, fontweight="bold", y=0.99)
    fig.text(
        0.5, 0.01,
        "Group 37 (Seed=37) | Single-threaded Python 3.11 | 1 warm-up + median of 5 runs",
        ha="center", fontsize=8.5, style="italic", color="#4B5563"
    )
    plt.tight_layout(rect=[0, 0.03, 1, 0.94])
    plt.savefig(out_path)
    plt.close(fig)


def run_all_benchmarks(dataset_dir: str = "data/master/dataset", seed: int = 37):
    os.makedirs("results/plots", exist_ok=True)
    ds = MasterDataset(dataset_dir)

    # Pool Tier M & L cases deterministically using seed 37 for large input pools
    base_pool_cases = (
        sample_tier_cases(ds, "M", 10, seed=seed)
        + sample_tier_cases(ds, "L", 6, seed=seed)
    )
    pooled_crates_all, _ = pool_crates(base_pool_cases)
    pooled_windows_all = pool_windows(base_pool_cases)

    rows = []

    def _record(mod, exp, alg, inst, sz, sz2, func, args):
        print(f"  Running {mod} | {exp} | {alg} | size={sz} ...")
        status, med, iqr, ops, mem, note = measure_with_dnf(func, args)
        rows.append({
            "module": mod,
            "experiment": exp,
            "algorithm": alg,
            "instance": inst,
            "size": sz,
            "size2": sz2,
            "time_s": round(med, 8),
            "time_iqr_s": round(iqr, 8),
            "ops": ops,
            "mem_bytes": mem,
            "status": status,
            "note": note,
        })

    # 1. MODULE A: Relief Inventory (5 geometric sizes)
    print("\n[1/6] Benchmarking Module A (Relief Inventory)...")
    for n in [50, 125, 312, 780, 1950]:
        sub_crates = pooled_crates_all[:n]
        W = 10 * n
        _record("A", "cargo_scaling", "knapsack_dp", f"pooled_seed{seed}", n, W, knapsack_dp, (sub_crates, W))
        _record("A", "cargo_scaling", "knapsack_greedy_ratio", f"pooled_seed{seed}", n, W, knapsack_greedy_ratio, (sub_crates, W))

    # 2. MODULE B: Route Planning (5 geometric sizes on synthetic connected graphs from seed 37)
    print("\n[2/6] Benchmarking Module B (Route Planning)...")
    for V in [100, 250, 625, 1560, 3900]:
        E_extra = 2 * V + 1  # Total edges E = 3V
        net = generate_synthetic_network(V, E_extra, seed=seed + V)
        E_tot = len(net["roads"])
        _record("B", "route_scaling", "dijkstra_heap_and_bfs", f"synth_seed{seed}", V, E_tot,
                dijkstra_heap_and_bfs, (net["locations"], net["roads"], 0, V - 1))
        _record("B", "route_scaling", "bellman_ford_route", f"synth_seed{seed}", V, E_tot,
                bellman_ford_route, (net["locations"], net["roads"], 0, V - 1))

    # 3. MODULE C: Rescue Scheduling (5 geometric sizes)
    print("\n[3/6] Benchmarking Module C (Rescue Scheduling)...")
    for n in [100, 250, 625, 1560, 3900]:
        sub_wins = pooled_windows_all[:n]
        _record("C", "window_scaling", "schedule_max_value_dp_bsearch", f"pooled_seed{seed}", n, 0,
                schedule_max_value_dp_bsearch, (sub_wins,))
        _record("C", "window_scaling", "schedule_value_greedy_baseline", f"pooled_seed{seed}", n, 0,
                schedule_value_greedy_baseline, (sub_wins,))
        _record("C", "window_scaling", "schedule_max_count_greedy", f"pooled_seed{seed}", n, 0,
                schedule_max_count_greedy, (sub_wins,))

    # 4. MODULE D: Emergency Queue (5 geometric sizes, burst arrival 1.5 alarms/tick)
    print("\n[4/6] Benchmarking Module D (Emergency Queue)...")
    for n in [200, 500, 1250, 3125, 7800]:
        burst_incidents = [
            {"alarm_id": i + 1, "tick": (i * 2) // 3, "priority": ((i * 7 + seed) % 10) + 1}
            for i in range(n)
        ]
        _record("D", "queue_burst_scaling", "release_alarms_max_heap", f"burst_seed{seed}", n, 0,
                release_alarms_max_heap, (burst_incidents,))
        _record("D", "queue_burst_scaling", "release_alarms_linear_scan", f"burst_seed{seed}", n, 0,
                release_alarms_linear_scan, (burst_incidents,))

    # 5. MODULE E: Radio Logs (E1 Phrase Search & E2 Edit Distance)
    print("\n[5/6] Benchmarking Module E (Radio Logs)...")
    for m in [2000, 5000, 12500, 31250, 78000]:
        p = 40
        hostile_text = ("A" * (m - 1)) + "B"
        hostile_pat = ("A" * (p - 1)) + "B"
        _record("E", "radio_search_scaling", "kmp_search_overlapping", "hostile_nearmiss", m, p,
                kmp_search_overlapping, (hostile_text, hostile_pat))
        _record("E", "radio_search_scaling", "naive_search_overlapping", "hostile_nearmiss", m, p,
                naive_search_overlapping, (hostile_text, hostile_pat))

    for length in [40, 80, 160, 320, 640]:
        rep_a = "".join(chr(65 + ((i * 3 + seed) % 26)) for i in range(length))
        rep_b = "".join(chr(65 + ((i * 5 + seed + 1) % 26)) for i in range(length))
        _record("E", "edit_distance_scaling", "edit_distance_dp", "garbled_reports", length, length,
                edit_distance_dp, (rep_a, rep_b))
        _record("E", "edit_distance_scaling", "edit_distance_memoized", "garbled_reports", length, length,
                edit_distance_memoized, (rep_a, rep_b))

    # 6. MODULE F: Network Planning (5 geometric sizes on synthetic connected graphs)
    print("\n[6/6] Benchmarking Module F (Network Planning)...")
    for V in [100, 250, 625, 1560, 3900]:
        E_extra = 2 * V + 1
        net = generate_synthetic_network(V, E_extra, seed=seed + 1000 + V)
        E_tot = len(net["roads"])
        _record("F", "mst_scaling", "kruskal_mst_reachable", f"synth_seed{seed}", V, E_tot,
                kruskal_mst_reachable, (net["locations"], net["roads"]))
        _record("F", "mst_scaling", "prim_mst_reachable", f"synth_seed{seed}", V, E_tot,
                prim_mst_reachable, (net["locations"], net["roads"]))

    # Save exact required results.csv
    csv_path = "results/results.csv"
    fieldnames = [
        "module", "experiment", "algorithm", "instance", "size", "size2",
        "time_s", "time_iqr_s", "ops", "mem_bytes", "status", "note"
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n[SAVED] {csv_path} ({len(rows)} rows)")

    # Print statistical log-log regression table for Prediction Log & Report
    print("\n=== LOG-LOG REGRESSION SUMMARY (95% CI & R^2) ===")
    grouped = {}
    for r in rows:
        if r["status"] == "OK":
            grouped.setdefault((r["module"], r["experiment"], r["algorithm"]), []).append(r)

    for (mod, exp, alg), sub in sorted(grouped.items()):
        sub.sort(key=lambda x: x["size"])
        fit = fit_loglog_regression([x["size"] for x in sub], [x["time_s"] for x in sub])
        max_row = sub[-1]
        print(
            f"Mod {mod} | {alg:<32} | slope={fit['slope']:.3f} "
            f"[{fit['ci_low']:.3f}, {fit['ci_high']:.3f}] | R^2={fit['r_squared']:.4f} | "
            f"max_size={max_row['size']} -> {max_row['time_s']*1000:.2f} ms"
        )

    # Generate all 7 labelled plots
    make_comparison_plot(
        rows, "A", "cargo_scaling",
        "Module A (Relief Inventory): 0/1 Knapsack DP vs Exact-Ratio Greedy",
        "Number of Crates n (with W = 10n)",
        "results/plots/mod_a_inventory_scaling.png",
        {"knapsack_dp": "0/1 Knapsack DP (Primary)", "knapsack_greedy_ratio": "Exact-Ratio Greedy (Baseline)"},
    )
    make_comparison_plot(
        rows, "B", "route_scaling",
        "Module B (Route Planning): Binary-Heap Dijkstra vs Bellman-Ford (E = 3V)",
        "Number of Locations V",
        "results/plots/mod_b_routing_scaling.png",
        {"dijkstra_heap_and_bfs": "Min-Heap Dijkstra + BFS (Primary)", "bellman_ford_route": "Bellman-Ford (Baseline)"},
    )
    make_comparison_plot(
        rows, "C", "window_scaling",
        "Module C (Rescue Scheduling): Weighted Interval DP vs Greedy Baselines",
        "Number of Rescue Windows n",
        "results/plots/mod_c_scheduling_scaling.png",
        {
            "schedule_max_value_dp_bsearch": "Weighted Interval DP + BSearch (Primary)",
            "schedule_value_greedy_baseline": "Value-First Greedy (Baseline)",
            "schedule_max_count_greedy": "Earliest-Finish Greedy (Count Primary)",
        },
    )
    make_comparison_plot(
        rows, "D", "queue_burst_scaling",
        "Module D (Emergency Queue): Custom Binary Max-Heap vs Linear Scan",
        "Number of Burst Alarms n",
        "results/plots/mod_d_queue_scaling.png",
        {"release_alarms_max_heap": "Binary Max-Heap (Primary)", "release_alarms_linear_scan": "Linear Scan (Baseline)"},
    )
    make_comparison_plot(
        rows, "E", "radio_search_scaling",
        "Module E1 (Radio Phrase Search): KMP vs Naive on Hostile Near-Miss Logs",
        "Radio Log Length m (p = 40)",
        "results/plots/mod_e1_kmp_vs_naive.png",
        {"kmp_search_overlapping": "KMP Overlapping Search (Primary)", "naive_search_overlapping": "Naive Search (Baseline)"},
    )
    make_comparison_plot(
        rows, "E", "edit_distance_scaling",
        "Module E2 (Report Comparison): Wagner-Fischer DP vs Recursive Memoized",
        "Report Length a = b (characters)",
        "results/plots/mod_e2_edit_distance.png",
        {"edit_distance_dp": "Wagner-Fischer DP (Primary)", "edit_distance_memoized": "Recursive Memoized (Baseline)"},
    )
    make_comparison_plot(
        rows, "F", "mst_scaling",
        "Module F (Network Planning): Kruskal (Union-Find) vs Prim (Min-Heap)",
        "Number of Reachable Locations V (E = 3V)",
        "results/plots/mod_f_mst_scaling.png",
        {"kruskal_mst_reachable": "Kruskal + Union-Find (Primary)", "prim_mst_reachable": "Prim + Min-Heap (Baseline)"},
    )
    print("[SAVED] All 7 regression plots written to results/plots/")


if __name__ == "__main__":
    run_all_benchmarks()