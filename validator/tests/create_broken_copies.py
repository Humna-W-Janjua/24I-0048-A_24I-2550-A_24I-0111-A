"""Create two deliberately invalid workbooks for testing the validator.

Run from the project root:
    python validator/tests/create_broken_copies.py --input output/cases.xlsx
"""
import argparse
from pathlib import Path

from openpyxl import load_workbook


def break_case_one(workbook):
    """Add seven different errors to case 37-00."""
    cases = workbook["cases"]
    # Case 37-00 is on worksheet row 2. Column numbers follow the cases header.
    cases.cell(row=2, column=4).value = "M"  # Wrong tier for case 00.
    cases.cell(row=2, column=7).value = 999999  # Target location does not exist.
    workbook["locations"].cell(row=2, column=4).value = 3  # HQ penalty must be 0.
    workbook["crates"].cell(row=2, column=3).value = 9  # Invalid crate category.
    cases.cell(row=2, column=15).value = 999999  # Wrong ration target.
    workbook["tour"].cell(row=2, column=3).value = 999999  # Invalid tour site.


def break_case_two(workbook):
    """Add at least six different errors to case 37-01."""
    cases = workbook["cases"]
    # Case 37-01 is on worksheet row 3.
    cases.cell(row=3, column=5).value = 6  # Wrong scenario.

    # Make the second case's HQ invalid.
    locations = workbook["locations"]
    for row in range(2, locations.max_row + 1):
        if locations.cell(row, 1).value == "37-01" and locations.cell(row, 2).value == 0:
            locations.cell(row, 3).value = "J"
            break

    # Corrupt two separate road properties in this case.
    roads = workbook["roads"]
    for row in range(2, roads.max_row + 1):
        if roads.cell(row, 1).value == "37-01":
            roads.cell(row, 3).value = 999999  # Road endpoint outside the map.
            roads.cell(row, 5).value = 999  # Minutes outside 1..60.
            break

    # Add an out-of-range wave reference and an invalid crate.
    waves = workbook["waves"]
    for row in range(2, waves.max_row + 1):
        if waves.cell(row, 1).value == "37-01":
            waves.cell(row, 3).value = 999999
            break
    crates = workbook["crates"]
    for row in range(2, crates.max_row + 1):
        if crates.cell(row, 1).value == "37-01":
            crates.cell(row, 4).value = 0  # Weight must be 1..20.
            break

    # Break the planted safety assignment so its rules fail.
    planted = workbook["safety_planted"]
    for row in range(2, planted.max_row + 1):
        if planted.cell(row, 1).value == "37-01":
            planted.cell(row, 3).value = 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Path to the valid cases.xlsx")
    parser.add_argument(
        "--output-dir",
        default=str(Path(__file__).resolve().parent),
        help="Folder for the broken workbook copies",
    )
    args = parser.parse_args()

    source = Path(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if not source.exists():
        raise SystemExit(f"Input workbook not found: {source}")

    for filename, break_workbook in (
        ("broken_case_1.xlsx", break_case_one),
        ("broken_case_2.xlsx", break_case_two),
    ):
        workbook = load_workbook(source)
        break_workbook(workbook)
        output_path = output_dir / filename
        workbook.save(output_path)
        workbook.close()
        print(f"Created {output_path}")


if __name__ == "__main__":
    main()
