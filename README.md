# LIFELINE — Algorithmic Relief-Command Engine (Group 37)

**Course:** Design and Analysis of Algorithms (Phase 2)  
**Group Members:** `24I-0048-A` (Humna Wasim Janjua), `24I-2550-A` (Aima Naveed), `24I-0111-A` (Raheen Adeeb)  
**Group Seed (`s`):** `37`  

---

## 1. Repository Structure

```text
24I-0048-A_24I-2550-A_24I-0111-A/
├── data/
│   ├── master/dataset/          # Official Master Dataset (20 CSVs + manifest.json + sha256)
│   └── phase1/                  # Phase 1 generator, validator, cases.xlsx, approach.md
├── proposal/
│   └── proposal.pdf             # Phase 2 Algorithm Selection Proposal
├── src/
│   ├── __init__.py
│   ├── loader.py                # SHA-256 manifest verifier & MasterDataset CSV loader
│   ├── sampler.py               # Deterministic seed-37 sampler, pooler & synthetic graph builder
│   ├── validator.py             # Input & output contract/invariant checks + exact integer math
│   ├── modules/
│   │   ├── mod_a_inventory.py   # Module A: 0/1 Knapsack DP (primary) vs Exact-Ratio Greedy (baseline)
│   │   ├── mod_b_routing.py     # Module B: Binary Min-Heap Dijkstra + BFS vs Bellman-Ford
│   │   ├── mod_c_scheduling.py  # Module C: Weighted Interval DP + BSearch & Earliest-Finish Greedy
│   │   ├── mod_d_queue.py       # Module D: Custom Binary Max-Heap vs Linear Scan
│   │   ├── mod_e_radio.py       # Module E: KMP, Wagner-Fischer DP (edit script), Huffman Min-Heap
│   │   └── mod_f_network.py     # Module F: Kruskal MST (Union-Find) vs Prim MST (Min-Heap)
│   ├── campaign.py              # 7-Day Campaign Coordinator (events, wave closures, window blackouts)
│   ├── cli.py                   # Single documented CLI entry point & Tactical Command HUD
│   ├── benchmark.py             # Controlled scaling harness (1 warm-up + median/IQR of 5 runs)
│   ├── ui.py                    # +10 Bonus Interactive Tactical Web HUD (SVG network + Gantt)
│   └── build_report.py          # Compiles publication-grade report.pdf with embedded plots & UI
├── tests/
│   ├── test_unit.py             # Normal, boundary, malformed, and Tier X trap cases
│   ├── test_reference.py        # Tier S claims.csv & independent brute-force oracle verification
│   ├── test_invariants.py       # Output invariant & edit-script/prefix-free contract tests
│   ├── test_campaign.py         # End-to-end 7-day campaign integration tests
│   └── test_fault_injection.py  # 4 deliberate fault-injection verification tests
├── results/
│   ├── results.csv              # 75 benchmark measurements across Modules A–F
│   ├── plots/                   # 7 log-log runtime & operation-count regression plots
│   └── sample_outputs/          # Saved 7-day campaign logs (campaign_suite_seed37.txt)
├── prediction_log.md            # Pre-run quantitative predictions & post-run error analysis
├── report.pdf                   # Final Phase 2 Technical Report
├── requirements.txt
└── README.md

---

## 2. Environment Setup & Reproduction

```cmd
conda create -n lifeline python=3.11 -y
conda activate lifeline
pip install -r requirements.txt

---

python -m src.cli --master-dir data/master/dataset --seed 37

python -m pytest -v

python -m src.benchmark

python -m src.ui --master-dir data/master/dataset --port 8737