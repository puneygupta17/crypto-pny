"""Write claims as CSV that is safe to open in a spreadsheet."""

import csv

COLUMNS = (
    "address", "category", "confidence", "source", "source_ref", "note",
    "first_seen", "last_seen", "account_type",
)
# A spreadsheet may run a cell that starts with one of these as a formula.
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r", "\n")


def write_csv(file, rows) -> int:
    """Write a header and the rows to an open text file. Return the row count."""
    # Quote every field, so text cannot start a new cell.
    writer = csv.writer(file, quoting=csv.QUOTE_ALL)
    writer.writerow(COLUMNS)
    count = 0
    for row in rows:
        writer.writerow(_no_formula(row[column]) for column in COLUMNS)
        count += 1
    return count


def _no_formula(value):
    """A leading apostrophe makes a spreadsheet treat the cell as plain text."""
    if isinstance(value, str) and value.startswith(FORMULA_STARTS):
        return "'" + value
    return value
