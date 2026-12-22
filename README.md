# addrintel
Research tool: what is this address, and why do we think so?

## Setup (macOS, run in Terminal)
The virtual environment lives on the Mac, not the pendrive.

    cd /Volumes/PUNEY_1/cryptocurrency-address-collection-and-categorisation
    python3 --version            # needs 3.10 or newer
    python3 -m venv ~/.venvs/addrintel
    source ~/.venvs/addrintel/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]"
    pytest

Expected: all tests pass.

## Next
Schema tests and the repository layer (addrintel/storage/repository.py).
