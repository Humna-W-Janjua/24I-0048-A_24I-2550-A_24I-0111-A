# 24I-0048-A_24I-2550-A_24I-0111-A
# LIFELINE Group 37 — Phase 1

Synthetic dataset generator and validator for the LIFELINE Phase 1 project.

## Group members
|---|---|---|
| Humna Wasim | 24I-0048 | A |
| Aima Naveed | 24I-2550 | A |
| Raheen Adeeb | 24I-0111 | A |

## Requirements

- Python 3
- `openpyxl`

Install the dependency from the project root:

```powershell
python -m pip install -r requirements.txt
```

## Generate the workbook

From the project root, run:

```powershell
python generator\generate_dataset.py --seed 37 --output output\cases.xlsx
```

This generates `output/cases.xlsx`, a workbook with 20 sheets and exactly 50 cases: 20 Small, 20 Medium, 6 Large, and 4 trap cases. The generator uses seed 37 to make the output reproducible.

## Validate the workbook

Run the validator:

```powershell
python validator\validate_dataset.py output\cases.xlsx
```

Run the valid-workbook and broken-copy tests:

```powershell
python validator\tests\test_validator.py --input output\cases.xlsx
```

Or run both checks together and save the combined report to `validation_report.txt` and `reports\validation_report.txt`:

```powershell
python validator\run_validation.py --input output\cases.xlsx
```

The test script creates two intentionally corrupted workbooks in `validator\tests\`. It checks that the valid workbook passes and that both broken copies are rejected with at least five reported issues each.

## Project files

- `generator/generate_dataset.py` — deterministic workbook generator.
- `generator/README.md` — generator instructions and exact command.
- `output/cases.xlsx` — generated dataset.
- `validator/validate_dataset.py` — workbook validator.
- `validator/tests/` — broken-copy creator, test runner, and broken test workbooks.
- `validation_report.txt` — combined validation and broken-copy test report.
- `approach.md` — story-to-data approach, planted objects, trap cases, and design decisions.
- `reports/proposal.pdf` — two-page algorithm proposal and work-division table.
- `members.txt` — group member details.
- `repository.txt` — repository URL.

## Validation status

The current generated workbook passed the project validator, and both deliberately corrupted workbooks were rejected by the broken-copy tests. Review the assignment requirements and the proposal’s provisional work-division table with all group members before submitting.

