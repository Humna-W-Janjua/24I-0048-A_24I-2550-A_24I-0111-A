# LIFELINE — Pre-Run & Post-Run Prediction Log (Group 37)

**Group Seed:** `37`  
**Members:** `24I-0048-A`, `24I-2550-A`, `24I-0111-A`  
**Hardware / Software Environment:** Windows 11 (64-bit), Miniconda Python 3.11.18, single-threaded execution (`time.perf_counter()` + `tracemalloc`), Master Dataset v1.0.

---

## Pre-Run Predictions (Committed Before Execution)

### Entry 1 — Module A: Relief Inventory (`knapsack_dp` vs `knapsack_greedy_ratio`)
- **Date & Time:** 2026-11-28 22:00 PKT
- **Experiment Setup:** Pooled crate instances across geometrically spaced item counts $n \in \{50, 125, 312, 780, 1950\}$ with capacity $W = 10 \cdot n$ (reflecting average crate weight $\approx 10$ and $50\%$ capacity ratio).
- **Predicted Winner:**
  - **Runtime:** `knapsack_greedy_ratio` ($O(n \log n)$) will be significantly faster than `knapsack_dp` ($O(nW) = O(n^2)$ under $W \propto n$).
  - **Solution Quality:** `knapsack_dp` will achieve strictly higher or equal total cargo value on every size, beating greedy by $0.5\%$–$4.0\%$ on pooled instances and up to $40\%$ on Trap 47.
- **Numerical Prediction & Tolerance:**
  - `knapsack_dp` log-log runtime slope: **$1.95 \pm 0.20$** ($R^2 \ge 0.96$), reaching **$0.35\text{ s} \pm 35\%$** at $n = 1950, W = 19500$.
  - `knapsack_greedy_ratio` log-log runtime slope: **$1.05 \pm 0.15$**, completing $n = 1950$ in **$< 0.008\text{ s}$** ($> 40\times$ faster than DP).
- **Reasoning:** With $W = 10n$, the 1D DP table evaluates $n \cdot W = 10n^2$ inner loop transitions, yielding quadratic scaling in $n$, whereas exact cross-multiplication sorting performs $O(n \log n)$ integer comparisons.

---

### Entry 2 — Module B: Route Planning (`dijkstra_heap_and_bfs` vs `bellman_ford_route`)
- **Date & Time:** 2026-11-28 22:00 PKT
- **Experiment Setup:** Synthetic connected graphs generated from seed `37` (Section 4.3) across 5 geometrically spaced vertex sizes $V \in \{100, 250, 625, 1560, 3900\}$ with sparse edge density $E = 3V$.
- **Predicted Winner:** `dijkstra_heap_and_bfs` ($O((V+E)\log V)$) will decisively beat `bellman_ford_route` ($O(VE)$) at all sizes $V \ge 250$, while returning identical shortest path costs.
- **Numerical Prediction & Tolerance:**
  - `dijkstra_heap_and_bfs` log-log runtime slope: **$1.12 \pm 0.15$** ($R^2 \ge 0.97$), completing $V = 3900, E = 11700$ in **$0.035\text{ s} \pm 35\%$**.
  - `bellman_ford_route` log-log runtime slope: **$1.85 \pm 0.25$** (early-exit optimization saves passes on random positive weights, keeping slope slightly below 2.0), taking **$0.45\text{ s} \pm 40\%$** at $V = 3900$ ($> 10\times$ slower than Dijkstra).
- **Reasoning:** Because all directed step costs `minutes(u, v) + penalty(v)` are non-negative, Dijkstra settles each vertex once via binary min-heap extractions, whereas Bellman-Ford scans all $2E$ directed edges across multiple passes.

---

### Entry 3 — Module C: Rescue Scheduling (`schedule_max_value_dp_bsearch` vs `schedule_value_greedy_baseline`)
- **Date & Time:** 2026-11-28 22:00 PKT
- **Experiment Setup:** Pooled rescue windows across $n \in \{100, 250, 625, 1560, 3900\}$ with timestamps shifted by $1440 \cdot i$ minutes per pooled case.
- **Predicted Winner:**
  - **Runtime:** Both run under $0.05\text{ s}$ up to $n = 3900$, with `schedule_max_value_dp_bsearch` ($O(n \log n)$) scaling cleaner than `schedule_value_greedy_baseline` ($O(n^2)$ worst-case compatibility scans).
  - **Solution Quality:** `schedule_max_value_dp_bsearch` will outperform greedy value-first scheduling by **$+40\%$ to $+110\%$** in total scheduled value.
- **Numerical Prediction & Tolerance:**
  - `schedule_max_value_dp_bsearch` log-log runtime slope: **$1.08 \pm 0.15$** ($R^2 \ge 0.96$), finishing $n = 3900$ in **$0.015\text{ s} \pm 35\%$**.
  - `schedule_value_greedy_baseline` log-log runtime slope: **$1.45 \pm 0.30$** (linear compatibility scans over accepted intervals), finishing $n = 3900$ in **$0.045\text{ s} \pm 40\%$**.
- **Reasoning:** Sorting by finish time plus binary search (`_bisect_right_finish`) bounds each DP transition to $\lceil \log_2 n \rceil$ comparisons, whereas value-first greedy checks every previously selected interval for overlap and gets trapped by long high-value windows.

---

### Entry 4 — Module D: Emergency Queue (`release_alarms_max_heap` vs `release_alarms_linear_scan`)
- **Date & Time:** 2026-11-28 22:00 PKT
- **Experiment Setup:** Burst alarm streams ($1.5$ alarms per tick so backlog grows continuously) across $n \in \{200, 500, 1250, 3125, 7800\}$.
- **Predicted Winner:** `release_alarms_max_heap` ($O(n \log n)$) will vastly outperform `release_alarms_linear_scan` ($O(n^2)$) while producing identical release sequences.
- **Numerical Prediction & Tolerance:**
  - `release_alarms_max_heap` log-log runtime slope: **$1.10 \pm 0.15$** ($R^2 \ge 0.97$), completing $n = 7800$ in **$0.030\text{ s} \pm 35\%$**.
  - `release_alarms_linear_scan` log-log runtime slope: **$1.98 \pm 0.15$** ($R^2 \ge 0.98$), completing $n = 7800$ in **$1.60\text{ s} \pm 35\%$** ($> 40\times$ slower than Max-Heap).
- **Reasoning:** When arrival rate exceeds the 1-alarm-per-tick release rate, the pending backlog grows linearly to $\Theta(n)$, forcing linear scan to perform $\sum_{k=1}^n k = \Theta(n^2)$ tuple comparisons vs. $O(n \log n)$ heap sift operations.

---

### Entry 5 — Module E: Radio Logs (`kmp_search_overlapping` vs `naive_search_overlapping` & `edit_distance_dp` vs `edit_distance_memoized`)
- **Date & Time:** 2026-11-28 22:00 PKT
- **Experiment Setup:**
  - **E1 (Phrase Search):** Hostile near-miss repeated text `A^(m-1)B` with near-miss pattern `A^(p-1)B` ($p = 40$) across $m \in \{2000, 5000, 12500, 31250, 78000\}$.
  - **E2 (Edit Distance):** Garbled radio reports of equal lengths $a = b \in \{40, 80, 160, 320, 640\}$.
- **Predicted Winner:**
  - **E1:** `kmp_search_overlapping` ($O(m + p)$) will crush `naive_search_overlapping` ($O(mp)$) by $> 15\times$ on hostile near-miss strings.
  - **E2:** Bottom-up `edit_distance_dp` ($O(ab)$) will beat top-down `edit_distance_memoized` ($O(ab)$) by $2.5\times$–$4.0\times$ due to lower Python function-call and hash-lookup overhead.
- **Numerical Prediction & Tolerance:**
  - E1 `kmp_search_overlapping` log-log slope: **$1.02 \pm 0.12$** ($R^2 \ge 0.98$), finishing $m = 78000$ in **$0.018\text{ s} \pm 35\%$** vs. naive **$0.38\text{ s} \pm 35\%$** (slope **$1.02 \pm 0.12$** at fixed $p = 40$, shifted upward by a $\sim 20\times$ constant factor).
  - E2 `edit_distance_dp` log-log slope: **$1.98 \pm 0.15$** ($R^2 \ge 0.98$), finishing $a = b = 640$ in **$0.14\text{ s} \pm 35\%$** vs. memoized **$0.45\text{ s} \pm 35\%$**.
- **Reasoning:** KMP never backtracks the text pointer `i`, whereas naive search compares $p - 1 = 39$ characters before failing at every position.

---

### Entry 6 — Module F: Network Planning (`kruskal_mst_reachable` vs `prim_mst_reachable`)
- **Date & Time:** 2026-11-28 22:00 PKT
- **Experiment Setup:** Synthetic connected graphs from seed `37` across $V \in \{100, 250, 625, 1560, 3900\}$ with $E = 3V$, returning identical minimum cable cost.
- **Predicted Winner:** `kruskal_mst_reachable` ($O(E \log E)$) will run **$1.5\times$–$2.5\times$ faster** than `prim_mst_reachable` ($O(E \log V)$ with heap tuple allocations) on sparse graphs ($E = 3V$).
- **Numerical Prediction & Tolerance:**
  - `kruskal_mst_reachable` log-log runtime slope: **$1.10 \pm 0.15$** ($R^2 \ge 0.97$), finishing $V = 3900, E = 11700$ in **$0.016\text{ s} \pm 35\%$**.
  - `prim_mst_reachable` log-log runtime slope: **$1.15 \pm 0.15$** ($R^2 \ge 0.97$), finishing $V = 3900, E = 11700$ in **$0.032\text{ s} \pm 35\%$**.
- **Reasoning:** Python's Timsort sorts $E$ edge references in C once, followed by near-$O(1)$ path-compressed Union-Find operations, whereas Prim's pure-Python binary heap performs up to $2E$ sift-up/sift-down tuple swaps.

---

## Post-Run Outcomes & Error Analysis (Recorded After Execution)

**Execution Timestamp:** 2026-11-28 22:38 PKT  
**Benchmark Artifact:** `results/results.csv` (75 rows across Modules A–F) & `results/plots/*.png`

### Summary Comparison Table (Predicted vs. Observed)

| Module | Algorithm | Predicted Slope | Observed Slope [95% CI] | $R^2$ | Predicted Max-Size Time | Observed Max-Size Time | Verdict & Explanation |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **A** | `knapsack_dp` | $1.95 \pm 0.20$ | **2.018** [1.984, 2.052] | 0.9999 | $0.35\text{ s} \pm 35\%$ | **6.331 s** ($n=1950$) | **Slope Hit / Constant Higher:** Exact $O(nW)=O(n^2)$ scaling confirmed ($R^2=0.9999$), though Python `bytearray` inner-loop indexing cost $\sim 18\times$ more per cell than C-level estimates. |
| **A** | `knapsack_greedy_ratio` | $1.05 \pm 0.15$ | **0.992** [0.629, 1.355] | 0.9618 | $< 0.008\text{ s}$ | **0.0175 s** ($n=1950$) | **Confirmed ($361\times$ faster):** Near-linear scaling; `functools.cmp_to_key` Python callback overhead added $\sim 9\text{ ms}$ at $n=1950$. |
| **B** | `dijkstra_heap_and_bfs` | $1.12 \pm 0.15$ | **1.153** [1.132, 1.174] | 0.9999 | $0.035\text{ s} \pm 35\%$ | **0.0914 s** ($V=3900$) | **Slope Hit:** Clean $O((V+E)\log V)$ growth ($R^2=0.9999$). |
| **B** | `bellman_ford_route` | $1.85 \pm 0.25$ | **1.141** [1.060, 1.221] | 0.9985 | $0.45\text{ s} \pm 40\%$ | **0.0948 s** ($V=3900$) | **Notable Miss (Early-Exit Effect):** On uniform random positive edge weights ($E=3V$), shortest-path hop depth stays $O(\log V)$, so early-exit Bellman-Ford terminated in only 4–6 passes instead of $V-1$ passes. On adversarial high-diameter chains (e.g., Tier L `1-42` in `test_campaign.py`), Bellman-Ford degrades toward $\Theta(VE)$. |
| **C** | `schedule_max_value_dp_bsearch` | $1.08 \pm 0.15$ | **1.209** [1.105, 1.314] | 0.9978 | $0.015\text{ s} \pm 35\%$ | **0.0172 s** ($n=3900$) | **Exact Hit:** Both slope and runtime ($17.18\text{ ms}$) landed inside our pre-run tolerance window. |
| **C** | `schedule_value_greedy_baseline` | $1.45 \pm 0.30$ | **1.622** [1.199, 2.045] | 0.9803 | $0.045\text{ s} \pm 40\%$ | **0.0363 s** ($n=3900$) | **Exact Hit:** Pairwise overlap checks pushed slope to $1.622$ ($2.1\times$ slower than DP while losing $>50\%$ value). |
| **D** | `release_alarms_max_heap` | $1.10 \pm 0.15$ | **1.157** [1.095, 1.219] | 0.9992 | $0.030\text{ s} \pm 35\%$ | **0.0897 s** ($n=7800$) | **Slope Hit:** Clean $O(n \log n)$ heap scaling under continuous backlog growth. |
| **D** | `release_alarms_linear_scan` | $1.98 \pm 0.15$ | **1.976** [1.909, 2.042] | 0.9997 | $1.60\text{ s} \pm 35\%$ | **4.869 s** ($n=7800$) | **Slope Hit ($54.3\times$ slower):** Quadratic $\Theta(n^2)$ backlog scan confirmed to 3 significant digits ($1.976$ vs $1.98$). |
| **E1** | `kmp_search_overlapping` | $1.02 \pm 0.12$ | **1.013** [0.977, 1.049] | 0.9996 | $0.018\text{ s} \pm 35\%$ | **0.0362 s** ($m=78000$) | **Slope Hit ($9.7\times$ faster):** Strictly linear $O(m+p)$ scan immune to near-miss backtracking. |
| **E1** | `naive_search_overlapping` | $1.02 \pm 0.12$ | **0.987** [0.962, 1.013] | 0.9998 | $0.38\text{ s} \pm 35\%$ | **0.3493 s** ($m=78000$) | **Exact Hit:** Both slope ($0.987$) and runtime ($349.34\text{ ms}$) matched pre-run prediction within $8\%$. |
| **E2** | `edit_distance_dp` | $1.98 \pm 0.15$ | **2.025** [1.958, 2.092] | 0.9997 | $0.14\text{ s} \pm 35\%$ | **0.2142 s** ($a=b=640$) | **Slope Hit:** Clean $\Theta(ab)$ DP scaling across all 5 sizes without stack limits. |
| **E2** | `edit_distance_memoized` | $1.98 \pm 0.15$ | **2.068** [2.041, 2.095] | 1.0000 | $0.45\text{ s} \pm 35\%$ | **FAIL** at $a=b=640$ | **Baseline Failure Mode:** Exceeded Python's default recursion depth ($1000$) at $a=b=640$ (`RecursionError`), proving bottom-up DP's structural reliability. |
| **F** | `kruskal_mst_reachable` | $1.10 \pm 0.15$ | **1.113** [1.043, 1.183] | 0.9988 | $0.016\text{ s} \pm 35\%$ | **0.0449 s** ($V=3900$) | **Slope Hit ($3.6\times$ faster):** Timsort + path-compressed Union-Find outperformed pure-Python binary heap Prim ($163.76\text{ ms}$). |
| **F** | `prim_mst_reachable` | $1.15 \pm 0.15$ | **1.190** [1.136, 1.243] | 0.9994 | $0.032\text{ s} \pm 35\%$ | **0.1638 s** ($V=3900$) | **Slope Hit:** Higher constant factor due to custom Python binary heap tuple sift operations. |