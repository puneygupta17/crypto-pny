# crypto&CRYPTO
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

## Use
Run from the project folder (the database is data/addrintel.db).

    addrintel import all        # or: manual, ofac_sdn, mew_darklist, scamsniffer
    addrintel lookup 0x...
    addrintel list --category sanctioned [--csv out.csv]   # --csv replaces the file
    addrintel runs
    addrintel web                # then open http://127.0.0.1:8000
    addrintel detect --limit 10  # needs ADDRINTEL_RPC_URL; the node sees the addresses

On the website you can search and filter addresses, add them (one, many or a CSV file),
withdraw claims you added there, run the imports, check for contracts and download CSV. It listens on this computer only.

Your own verified claims can also go in data/manual.csv (columns: address, category, confidence,
source_ref, note). Categories: sanctioned, scam, mixer, exchange, contract.
A sample is in tests/fixtures/manual_sample.csv.

## Public website (Render)
The public site is read-only. Changes are made on your Mac; nothing there is uploaded.

1. Push the repository to GitHub.
2. In Render: New, then Blueprint, then choose the repository (it reads render.yaml).
3. Enter ADDRINTEL_CONTACT when asked: an email or https link for disputes.

To refresh the data, choose Manual Deploy in Render. Each deploy builds a new
database, so the public site's first-seen dates and withdrawn history start again.
The free service sleeps after 15 idle minutes; the next visit takes about a minute.

## Sources
- ofac_sdn: US government list, high confidence, not exhaustive.
- mew_darklist: MIT licence, last changed 2020, low confidence.
- scamsniffer: GPL-3.0 (redistributing the data has obligations), address list last
  updated 2024, low confidence.

## Certificates
If downloads fail with CERTIFICATE_VERIFY_FAILED, this Python cannot find the root
certificates. Run "/Applications/Python 3.14/Install Certificates.command" in a
terminal where SSL_CERT_FILE is unset.
