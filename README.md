# 24I-0048-A_24I-2550-A_24I-0111-A
Design and Analysis of Algorithm_ Semester project
# Generate cases.xlsx using group seed 37
python generator\generate_dataset.py --seed 37 --output output\cases.xlsx

# Run the validator and save its output
python validator\validate_dataset.py output\cases.xlsx | Tee-Object -FilePath reports\validation_report.txt

# Run tests on a valid workbook and the two deliberately broken copies
python validator\tests\test_validator.py --input output\cases.xlsx

# Optional: run the combined validator-and-tests script
python validator\run_validation.py --input output\cases.xlsx

