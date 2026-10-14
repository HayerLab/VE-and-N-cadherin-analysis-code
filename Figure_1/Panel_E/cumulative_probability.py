import argparse
import csv
from pathlib import Path


PANEL_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = str(PANEL_DIR / "Fig1E_CP.csv")
DEFAULT_OUTPUT = str(PANEL_DIR / "Fig1E_CP_cumulative_probability.csv")
INTENSITY_COLUMN = "Intensity"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Convert histogram count columns to ascending cumulative probabilities."
    )
    parser.add_argument(
        "-i",
        "--input",
        default=DEFAULT_INPUT,
        help=f"Input CSV file. Default: {DEFAULT_INPUT}",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=DEFAULT_OUTPUT,
        help=f"Output CSV file. Default: {DEFAULT_OUTPUT}",
    )
    return parser.parse_args()


def numeric_or_none(value):
    if value is None or value == "":
        return None
    return float(value)


def format_probability(value):
    return format(value, ".17g")


def convert_counts_to_cumulative_probability(input_path, output_path):
    with input_path.open("r", newline="", encoding="utf-8-sig") as input_file:
        reader = csv.DictReader(input_file)
        if not reader.fieldnames:
            raise ValueError("Input CSV has no header row.")
        if INTENSITY_COLUMN not in reader.fieldnames:
            raise ValueError(f"Input CSV must contain an '{INTENSITY_COLUMN}' column.")

        rows = list(reader)
        count_columns = [name for name in reader.fieldnames if name != INTENSITY_COLUMN]

    totals = {name: 0.0 for name in count_columns}
    for row in rows:
        for name in count_columns:
            value = numeric_or_none(row.get(name))
            if value is not None:
                totals[name] += value

    cumulative = {name: 0.0 for name in count_columns}
    output_rows = []

    for row in rows:
        output_row = {INTENSITY_COLUMN: row[INTENSITY_COLUMN]}

        for name in count_columns:
            value = numeric_or_none(row.get(name))
            if value is None or totals[name] == 0:
                output_row[name] = ""
                continue

            cumulative[name] += value
            output_row[name] = format_probability(cumulative[name] / totals[name])

        output_rows.append(output_row)

    with output_path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=[INTENSITY_COLUMN] + count_columns)
        writer.writeheader()
        writer.writerows(output_rows)


def main():
    args = parse_args()
    convert_counts_to_cumulative_probability(Path(args.input), Path(args.output))


if __name__ == "__main__":
    main()
