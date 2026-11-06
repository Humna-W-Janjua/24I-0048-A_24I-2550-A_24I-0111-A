# LIFELINE: Approach Note (group seed 37)

**Members:** Humna Wasim (24I-0048-A), Aima Naveed (24I-2550-A), Raheen Adeeb (24I-0111-A)

All randomness comes from `random.Random(37*1_000_000 + case_no*100 + stream)`, with one stream per module, so any module of any case can be regenerated alone. Sizes are drawn uniformly inside the tier ranges. Minutes are uniform on 1-60, cable on 1-100, and capacity is a random 20-55% of total crate weight. Locations: HQ is 0 (type D, penalty 0), about 15% are shelters (S), about 8% hospitals (H), the rest junctions (J); the three targets are random distinct S/H locations; penalties come from {0,1,2,4,6}. The validator recomputes every rule from the workbook, and any case that fails is regenerated.

## 1. From story to numbers

| Study | Main choices | Story sentence that justifies them |
|---|---|---|
| 1 Delta Flood | Random spanning tree plus extra roads, E = round(1.3V), degree about 2.6 (limit 2.2-3.2). Penalty weights 0:.20, 1:.25, 2:.25, 4:.20, 6:.10, so 55% have penalty 2 or more (limit 40%). 4 waves of about E/10 roads. 60% of crates are cat 0/1 (limit 55%). | "Flat delta of small villages joined by raised roads"; "roads go under water in waves"; "Food and water matter most". |
| 2 Mountain Earthquake | Tree plus round(0.15V) extra roads, degree about 2.3 (limit 2.0-2.6). 55% of crates are cat 2/3 (limit 45%). Alarms come in bursts: 4-7 alarms in an "aftershock" tick, 0-1 between bursts. Priorities skewed to a mean of about 7.0 (limit 6.0), priority 1 always present. | "A few roads and almost no alternatives"; "the injured need medicine and tools"; "bursts of urgent calls follow each aftershock". |
| 3 Coastal Cyclone | 30% shelters (limit 25%). 4 waves. Tier S windows start in the first 600 minutes with durations 150-480; M/L durations are 40-200; mean overlap is at least 2.5 (limit 2). Log uniform over all 38 symbols (limit 30 distinct). | "Storm surge closes roads in waves"; "rescue windows are short and overlap"; "the radio is full of noise". |
| 4 Urban Flash Flood | E = 2V, degree about 4.0 (limit 3.5). On M/L, about 1.7 alarms per tick (limit 1.5; global range 1.2-1.8). 15% of crates are cat 4 (limit 10%). | "Many alternative routes"; "calls arrive faster than anyone can answer them"; "rare equipment is available". |
| 5 Landslide Corridor | A backbone path of at least V/2 nodes from the HQ, short spurs, degree capped at 4, E = V - 1 + round(0.1V), degree about 2.2 (limit 2.4). Farthest location at least floor(V/4) roads away. Wave 0 holds every road across one backbone cut that separates a target, so the union of waves strands a target. | "A single mountain highway along a gorge"; "a collapse cuts off whole communities". |
| 6 Outbreak Camp | 30% medicine plus 30% water crates (limit 55%). 60% of expiries drawn on 0-300, 40% on 301-999 (at least half by hour 300). One beacon symbol with probability 0.35 (limit 25%); the log is built from repeated 6-10 symbol messages. | "Medicine and water count and supplies spoil"; "radio beacons repeat the same messages". |

Measured on the final `cases.xlsx` (from the validator run):

| Study | Average degree | Key shares and rates |
|---|---|---|
| 1 | 2.6 | penalty >= 2: 40%; cat 0/1: 62%; waves: 4 |
| 2 | 2.4 | cat 2/3: 55; mean priority: 7.2|
| 3 |     | shelters: 30; mean window overlap: 3; distinct log symbols: 36 |
| 4 | 3.7 | alarms per tick (M/L): 1.7; cat 4: 12 |
| 5 | 3.1 (max degree 4) | farthest distance: V/2; targets stranded by all waves: 1 |
| 6 |     | cat 1/2: 55%; expiring by hour 300: 58; top log symbol: 35 |

Variety rules: tier-S cases with even case number are regenerated until greedy by value-per-kg is not optimal (limit 5). A cheap-detour gadget (a chain with minutes 1 against a short chain with minutes 60 and penalty 6) is added to enough tier-S cases that every fewest-roads route to a target costs more than a cheapest one (limit 5). Safety rules per switch on the 26 M/L cases are fixed by case number: 7 cases in 2.5-3.4, 12 in 3.5-4.8, 7 in 4.9-6.0. Every module of size 8 or more is compared across all pairs of cases. Final counts: greedy not optimal in [FILL] tier-S cases; costlier fewest-road route in [FILL]; rules per switch below 3.5 / 3.5-4.8 / above 4.8 in [FILL] / [FILL] / [FILL] cases.

## 2. Planted objects and claims

| Object | How it is correct by construction | Check |
|---|---|---|
| Tour | Random distinct sites; the planted tour starts from the nearest-neighbour tour and is improved by 2-opt, which never lengthens it, so on tiers L and X it is not longer than the nearest-neighbour tour. `tour_length` is its closed Manhattan length. | V6 |
| Sensor cover | A random node set K of size k (2 <= k <= n/2) is chosen first. Every edge gets at least one end in K. Each non-K node is linked to a K node, giving at least n-1 edges; extra edges are added without repeats. | V6 |
| Safety assignment | A random 0/1 assignment is drawn first. Each rule picks three distinct switches with random signs and is redrawn until the assignment satisfies it. | V6 |
| Rations | Random values (1-1000); each item is planted with probability 1/2 (at least one); `rations_target` is the sum of planted values. | V6 |
| Patterns and counts | Some patterns are cut from the log (they occur), others are random and rejected until absent. Counts use an overlap-aware scan; at least two occur and at least one is absent. | V5 |
| Edit bound | `report_b` is `report_a` after random insertions, deletions and replacements; `edit_bound` is the true Levenshtein distance from a DP. | V5 |
| Windows | Random windows, then two pairs are forced to touch by setting one start equal to another finish. | V7 |
| Claims (tier S) | Cargo, window count and value, drum, tour and cover optima are found by exhaustive search. The validator recomputes each with a different method (DP, Held-Karp, subset search) and rejects any mismatch. | V5 |

## 3. The traps

- **Case 46, dock-order trap.** 1,500-3,000 crates sorted so that value, serial and expiry are non-decreasing and weight is non-increasing (so value-per-kg is non-decreasing): all five fields are monotone (limit three). Hostile because pivot-first quicksort degrades to O(n^2) on sorted input, and the many equal weights (only 20 values) test the tie rule. Check: V8, monotone field count. Measured: 5 monotone fields, 1840 crates.
- **Case 47, best-looking-crate trap.** Capacity 40. One crate has weight 1 and value 10 (ratio 10); two have weight 20 and value 190 (ratio 9.5); all others have weight 20 and low value (10-60). With 12-20 crates, capacity stays within 10-70% of total weight. Greedy takes the small crate and one large crate for 200, the optimum is 380 (53%). Hostile because the highest ratio is the wrong first choice. Check: V8, greedy against exact DP, ratio at most 0.60. Measured: greedy 200 / optimum 380.
- **Case 48, shortest-looks-cheapest trap.** V in 1,500-3,000 with a backbone path of at least 520 nodes (longest distance at least 500 roads). HQ and a target are joined by a 3-road chain (minutes 60, penalty 6 on the middle nodes, cost about 198) and a 12-road chain (minutes 1, penalty 0, cost about 12), with no other shortcuts. Hostile because BFS returns the expensive route and deep paths overflow recursive code. Check: V8, cheapest cost by Dijkstra against the best fewest-roads cost over BFS levels, ratio at least 1.5. Measured: diameter 599, ratio 16.5.
- **Case 49, near-miss trap.** 50,000-100,000 symbols: the single symbol A repeated, with a rare noise symbol (never B) about every 2,000 symbols. Patterns of lengths 8, 12, 20 and 40 are A repeated length-1 times followed by B, so they never occur; lengths 2 and 4 are all-A and occur. Hostile because naive search compares nearly the full pattern at each start and then fails. Check: V8, repetition share at least 90% and, for at least four patterns, prefix match at half or more of all starts. Measured: repetition 87.3%, matching patterns 4.

## 4. What will be hard

| Study | Hardest relief decisions | Data property behind them |
|---|---|---|
| 1 Delta Flood | **B, route planning:** fewest roads is not cheapest. **F, cable layout:** only the reachable set. | Over half the locations carry penalty 2 or more and costs are directed. After a wave the sparse graph (degree about 2.6) can split, so the layout must be a spanning forest of the reachable part. |
| 2 Mountain Earthquake | **B:** an infeasible trip. **D, emergency queue:** ties and backlog. | Degree about 2.3 means one closed road can strand a target. Bursts put 4-7 alarms in one tick, mostly priorities 6-10, so many ties must follow the urgency rule exactly. |
| 3 Coastal Cyclone | **C, rescue scheduling:** best count and best value differ. **E, radio logs:** edit script and code. | Windows overlap by at least 2.5 on average, so greedy by finish is optimal for count only. The log is near-uniform over 38 symbols, so Huffman gains little over a fixed 6-bit code, and the edit script must be exactly right. |
| 4 Urban Flash Flood | **D:** the backlog grows. **B:** many equal-cost routes. | At about 1.7 alarms per tick with one release per tick, about 0.7 alarms per tick accumulate, giving thousands pending on tier L. Degree about 4.0 gives many tied routes, so tie rules decide the output. |
| 5 Landslide Corridor | **B:** deep paths and cut-off targets. **F:** a near-tree. | Depth reaches at least V/4 (at least 500 roads on tier L), so recursive search is dangerous. The union of waves strands a target, so Days 6 and 7 can be infeasible. With degree about 2.2 the minimum spanning tree holds almost every reachable road. |
| 6 Outbreak Camp | **E:** skewed code and repeated text. **A, relief inventory:** multipliers change the order. | One symbol holds at least 25% of the log and the text repeats, so Huffman lengths are very uneven and naive search does extra work. Medicine is about 30% of crates and is tripled on Day 5, which reorders the value-per-kg ranking greedy relies on. |
