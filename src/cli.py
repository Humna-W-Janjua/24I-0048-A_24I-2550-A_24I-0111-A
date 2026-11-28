import argparse
import os
import re
from src.loader import MasterDataset
from src.sampler import sample_tier_cases
from src.campaign import run_seven_day_campaign

# High-contrast Crimson, Gold, Emerald & Cyan ANSI palette for LIFELINE HUD
CRIMSON = "\033[38;2;220;38;38m"
BOLD_WHITE = "\033[1;97m"
GOLD = "\033[38;2;250;204;21m"
EMERALD = "\033[38;2;52;211;153m"
CYAN = "\033[38;2;56;189;248m"
DIM = "\033[2m"
RESET = "\033[0m"

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)

def _box_row(content: str, color: str, width: int = 112) -> str:
    inner_w = width - 2
    clipped = content[:inner_w]
    return f"{CRIMSON}║{color}{clipped:<{inner_w}}{CRIMSON}║{RESET}"


def format_campaign_hud(res: dict) -> str:
    """Renders a pixel-aligned tactical command dashboard for one 7-day campaign."""
    lines = []
    w = 112
    lines.append(f"{CRIMSON}╔{'═' * (w - 2)}╗{RESET}")
    header = (
        f" LIFELINE TACTICAL RELIEF COMMAND  |  CASE: {res['case_id']} (Tier {res['tier']})  |  "
        f"SCENARIO: {res['scenario']}  |  TRUCK CAP: {res['capacity']}"
    )
    lines.append(_box_row(header, BOLD_WHITE, w))
    lines.append(f"{CRIMSON}╠{'═' * (w - 2)}╣{RESET}")

    rad = res["radio_summary"]
    rad_line = (
        f" [MOD-E RADIO INTEL] Log Len: {rad['log_length']} chars | Report Edit Dist: {rad['edit_distance']} | "
        f"Huffman: {rad['huffman_bits']}b vs 6-bit: {rad['fixed_6bit_bits']}b ({rad['compression_ratio']*100:.1f}%)"
    )
    lines.append(_box_row(rad_line, CYAN, w))
    lines.append(f"{CRIMSON}╠{'─' * (w - 2)}╣{RESET}")

    col_hdr = (
        f" {'DAY':<4} {'EVENT':<18} {'STATUS':<20} {'ROUTE (Cost | Path)':<25} "
        f"{'CARGO (DP/Base)':<16} {'WIN VAL (DP/Base)':<18} {'MST':<6}"
    )
    lines.append(_box_row(col_hdr, GOLD, w))
    lines.append(f"{CRIMSON}╠{'─' * (w - 2)}╣{RESET}")

    for d in res["days"]:
        day_lbl = f"D{d['day']}"
        if d["reachable"]:
            path_str = "->".join(str(x) for x in d["cheapest_path"])
            if len(path_str) > 15:
                path_str = path_str[:12] + "..."
            route_col = f"{d['primary_route_cost']} ({path_str})"
            st_color = EMERALD if d["trip_status"] == "DISPATCHED" else CYAN
        else:
            route_col = "UNREACHABLE"
            st_color = CRIMSON

        cargo_col = f"{d['primary_cargo_val']} / {d['baseline_cargo_val']}"
        win_col = f"{d['primary_win_val']} / {d['baseline_win_val']}"
        mst_col = str(d["mst_cable_cost"])

        row_str = (
            f" {day_lbl:<4} {d['event']:<18} {d['trip_status']:<20} {route_col:<25} "
            f"{cargo_col:<16} {win_col:<18} {mst_col:<6}"
        )
        lines.append(_box_row(row_str, st_color, w))

    lines.append(f"{CRIMSON}╠{'═' * (w - 2)}╣{RESET}")
    tot = res["totals"]
    summary_str = (
        f" 7-DAY TOTALS  |  Cargo Value: {tot['primary_cargo_value']} vs Baseline {tot['baseline_cargo_value']} "
        f"(+{tot['cargo_gain']})  |  Window Value: {tot['primary_window_value']} vs {tot['baseline_window_value']} "
        f"(+{tot['window_value_gain']})"
    )
    lines.append(_box_row(summary_str, BOLD_WHITE, w))
    lines.append(f"{CRIMSON}╚{'═' * (w - 2)}╝{RESET}\n")
    return "\n".join(lines)

def select_campaign_suite(dataset: MasterDataset, seed: int) -> list:
    """
    Selects 5 cases deterministically from seed 37 covering S, M, L, and X (trap cases).
    """
    s_case = sample_tier_cases(dataset, "S", 1, seed=seed)[0]
    m_case = sample_tier_cases(dataset, "M", 1, seed=seed)[0]
    l_case = sample_tier_cases(dataset, "L", 1, seed=seed)[0]
    x_cases = sample_tier_cases(dataset, "X", 2, seed=seed)
    return [s_case, m_case, l_case] + x_cases


def main():
    parser = argparse.ArgumentParser(
        description="LIFELINE: Algorithmic Relief-Command Engine (Group 37)"
    )
    parser.add_argument("--master-dir", default="data/master/dataset", help="Path to Master Dataset CSVs")
    parser.add_argument("--seed", type=int, default=37, help="Deterministic group seed (default: 37)")
    parser.add_argument("--case-id", type=str, default=None, help="Run a single specific case_id")
    parser.add_argument("--out-dir", default="results/sample_outputs", help="Directory for saved output logs")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    ds = MasterDataset(args.master_dir)

    if args.case_id:
        cases = [ds.get_case(args.case_id)]
    else:
        cases = select_campaign_suite(ds, seed=args.seed)

    print(f"\n{BOLD_WHITE}>>> OPERATION LIFELINE ENGINE INITIALIZED (Seed={args.seed}, Cases={len(ds.cases_index)}){RESET}")
    print(f"{DIM}>>> Checksums Verified: {ds.checksum_status['verified']} ({ds.checksum_status['checked_files']} sheets){RESET}\n")

    plain_report_chunks = []
    for case in cases:
        res = run_seven_day_campaign(case)
        hud = format_campaign_hud(res)
        print(hud)
        plain_report_chunks.append(strip_ansi(hud))

    out_path = os.path.join(args.out_dir, f"campaign_suite_seed{args.seed}.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"LIFELINE 7-DAY CAMPAIGN SUITE REPORT (Group Seed = {args.seed})\n")
        f.write("=" * 104 + "\n\n")
        f.write("\n".join(plain_report_chunks))

    print(f"{EMERALD}[SAVED] Clean plain-text campaign telemetry written to: {out_path}{RESET}\n")


if __name__ == "__main__":
    main()