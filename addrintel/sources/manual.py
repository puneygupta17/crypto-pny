"""Adapter for a CSV file of claims you verified by hand."""

import csv
import io
from pathlib import Path

COLUMNS = ("address", "category", "confidence", "source_ref", "note")


class ManualCsv:
    name = "manual"
    default_confidence = "medium"
    extension = "csv"

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.url = str(self.path)

    def fetch(self) -> bytes:
        return self.path.read_bytes()

    def parse(self, data: bytes):
        """Yield (line number, record). Raise ValueError if the file is unusable."""
        # utf-8-sig drops the invisible marker Excel puts at the start of a file.
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        header = [name.strip().lower() for name in reader.fieldnames or []]
        missing = [name for name in COLUMNS if name not in header]
        if missing:
            raise ValueError(f"missing columns: {', '.join(missing)}")
        reader.fieldnames = header

        for row in reader:
            extra = row.pop(None, None)  # cells beyond the last column
            record = {key: (value or "").strip() for key, value in row.items()}
            if extra:
                # Usually an unquoted comma, which shifts text into the wrong column.
                record["error"] = "too many columns"
            if extra or any(record.values()):
                yield reader.line_num, record
