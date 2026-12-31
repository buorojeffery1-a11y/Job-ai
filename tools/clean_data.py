"""Clean a CSV file: trim spaces, drop empty and duplicate rows.

Usage: python clean_data.py input.csv output.csv
The input file is never changed.
"""
import csv
import sys


def clean(rows):
    seen, out = set(), []
    stats = {"empty": 0, "duplicate": 0}
    for row in rows:
        row = [" ".join(cell.split()) for cell in row]
        if not any(row):
            stats["empty"] += 1
        elif tuple(row) in seen:
            stats["duplicate"] += 1
        else:
            seen.add(tuple(row))
            out.append(row)
    return out, stats


def main(source, target):
    if source == target:
        sys.exit("Use a different output name so the original is kept.")
    with open(source, newline="", encoding="utf-8-sig") as f:
        out, stats = clean(csv.reader(f))
    with open(target, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(out)
    print(f"Kept {len(out)} rows (including header). Removed "
          f"{stats['empty']} empty and {stats['duplicate']} duplicate rows.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
