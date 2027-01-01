"""The public, read-only website, as a production server loads it."""

import os
from pathlib import Path

from app import create_app

data = Path(os.environ.get("ADDRINTEL_DATA", "data")).resolve()
app = create_app(data / "addrintel.db", public=True)
