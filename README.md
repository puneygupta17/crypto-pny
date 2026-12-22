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

Expected: 2 passed, 4 xfailed (the validator is not written yet).

## First commit
    git init
    git status                   # read this before adding
    git add .
    git commit -m "Set up project skeleton"

## Next
Write check_address in addrintel/domain/address.py,
then delete the xfail marker in tests/test_address.py.
