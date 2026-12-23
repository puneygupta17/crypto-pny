# Project handoff: cryptocurrency address collection and categorisation

Summary of the planning sessions of 22 Dec 2026. Read this before helping.

## How to work with me
- I want to learn how a whole system is developed. Act as an experienced guide.
- At each step explain what we are doing, why, and what else we could have done.
- Let me try the code first, then review it. If I ask you to speed up, you may write it and walk me through it.
- I have built a few projects. I use macOS, Python and VS Code, 5 to 10 hours a week.

## Goal
A research tool that answers: **what is this address, and why do we think so?**
Ethereum first, designed so other EVM chains can be added.
Out of scope: identifying private people, private keys or funds, real-time monitoring.

## Requirements (drafted)
Must: import from sources; validate with EIP-55 checksum; one record per chain + address;
every label has category, source, date and confidence; conflicting labels are all kept;
withdrawn labels stay as history; lookup shows risk first; unknown does not mean safe.
Should: list and CSV export; import run report; detect contracts (handle EIP-7702).
Later: transaction links, web dashboard, more chains.
Quality: re-running an import creates no duplicates; one failing source does not stop others;
lookup under 1 s at 1 million addresses; secrets never in Git; check each source's terms; free tools.

## Design
- One Python program in layers: cli -> services (ingest, lookup) -> domain, sources, storage.
- domain/ has no file, network or database access. All SQL goes in storage/repository.py.
- SQLite. Plain SQL, no ORM. Command line first. Schema: addrintel/storage/schema.sql
- A label is a claim by a source, not a property of an address.
- Addresses stored lowercase. PRAGMA foreign_keys = ON on every connection.
- Import: record run -> download and save snapshot with SHA-256 -> parse -> validate ->
  stop if no valid claims or over 20% fewer than last time (manual override) ->
  apply add/refresh/withdraw in one transaction -> mark run succeeded or failed.
- Map OFAC currency tags to chains explicitly; reject unmapped tags.
- Parameterised queries, defusedxml for XML, escape CSV formula characters, timeouts on requests.
- Commands: addrintel import <source|all>, lookup <address>, list --category X --csv f, runs

## Sources (verify contents and terms before writing each adapter)
- OFAC Sanctions List Service, XML, high confidence, not exhaustive.
- MyEtherWallet ethereum-lists (community, may be stale). Not yet checked directly.
- Scam Sniffer open database: confirm it has addresses and check the licence.
- Etherscan name tags need a paid plan: not in version 1.
- Manual CSV, verified by hand: proposed for exchange labels (not yet confirmed by me).

## Build order
1. Setup, Git, first test   2. Address validator   3. Schema and repository
4. Ingest with manual CSV adapter   5. OFAC and community adapters
6. Lookup, list, export   7. Contract detection

## Where we are
- Steps 1-7 are written and tested. Claude (and three subagents for 5-7) wrote steps 2-7 at my request; the "let me try first" rule still applies unless I say otherwise.
- Local website (addrintel/web, Flask, `addrintel web`): lookup, add one or many addresses, withdraw website claims, run imports, CSV download. Not committed. Local only for now; wider use to be scoped later (23 Dec 2026).
- Venv is ~/.venvs/addrintel. All three downloads worked on 23 Dec 2026; OFAC needed SSL_CERT_FILE set to certifi's bundle (e.g. from /opt/anaconda3/bin/python -m certifi).
- Not yet done: detect has never run against a real node.
- Do not commit or push; I do that. Steps 4-7 are not committed yet.
- Pending: push to the GitHub repo I created (URL and visibility not yet given).

## Open questions
- Which source provides exchange labels?
- Personal use only, or will others access it? Any target date?
- Exercise for me: why does an import stop if a source suddenly returns far fewer addresses?

## Full documents (may need my claude.ai login)
- Requirements: https://claude.ai/artifact/1NGAgfCjyDvsfKmjGaKBGK
- Design: https://claude.ai/artifact/6iuquUDAqy6kjEDJmyDFBG
