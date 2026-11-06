"""Smoke-test accepted valid data and rejection of deliberately broken copies.

Run from the project root:
    python validator/tests/test_validator.py --input output/cases.xlsx
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = ROOT / "validator" / "validate_dataset.py"
CREATE_BROKEN = ROOT / "validator" / "tests" / "create_broken_copies.py"


def run_validator(workbook_path):
    return subprocess.run(
        [sys.executable, str(VALIDATOR), str(workbook_path)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Path to the generated valid workbook")
    args = parser.parse_args()
    valid_workbook = Path(args.input).resolve()
    test_dir = ROOT / "validator" / "tests"

    if not valid_workbook.exists():
        raise SystemExit(f"Valid workbook not found: {valid_workbook}")

    creation = subprocess.run(
        [sys.executable, str(CREATE_BROKEN), "--input", str(valid_workbook)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    print(creation.stdout, end="")
    if creation.returncode:
        print(creation.stderr, file=sys.stderr)
        return creation.returncode

    good_result = run_validator(valid_workbook)
    print("\n=== Valid workbook ===")
    print(good_result.stdout, end="")
    if good_result.returncode != 0:
        print("FAIL: the current validator rejected the generated workbook.")
        return 1

    # Require that the validator finds at least five distinct issue messages
    # for each deliberately damaged workbook, not merely a nonzero exit code.
    for filename in ("broken_case_1.xlsx", "broken_case_2.xlsx"):
        broken_path = test_dir / filename
        result = run_validator(broken_path)
        output = result.stdout + result.stderr
        issue_lines = [
            line for line in output.splitlines()
            if line.lstrip().startswith("-")
        ]
        print(f"\n=== {filename} ===")
        print(output, end="")
        if result.returncode == 0:
            print(f"FAIL: validator accepted {filename}.")
            return 1
        if len(issue_lines) < 5:
            print(
                f"FAIL: expected at least 5 reported issues; found {len(issue_lines)}."
            )
            return 1
        print(f"PASS: rejected with {len(issue_lines)} reported issues.")

    print("\nBROKEN-COPY TEST RESULT: PASS (both copies rejected with at least 5 issues).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())