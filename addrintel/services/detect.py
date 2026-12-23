"""Look up the account type of every address not checked yet."""

from collections import Counter
from dataclasses import dataclass, field

from addrintel.domain.account import classify_code
from addrintel.sources.rpc import RpcError
from addrintel.storage import repository as repo

CHAIN_ID = 1  # Ethereum
MAX_FAILURES_IN_A_ROW = 5  # then the endpoint is probably down or rate limiting


@dataclass
class DetectReport:
    counts: Counter = field(default_factory=Counter)  # account type -> number
    failures: list = field(default_factory=list)  # (address, reason)
    not_tried: int = 0  # left over because we gave up early


def detect(db, rpc, limit: int | None = None) -> DetectReport:
    """Classify unchecked addresses, saving each result as soon as it arrives.

    Raise RpcError, having written nothing, if the endpoint cannot be reached or
    is not Ethereum mainnet. Failed addresses stay 'unchecked' for next time.
    """
    addresses = repo.unchecked_addresses(db, CHAIN_ID)[:limit]
    report = DetectReport()
    if not addresses:
        return report

    found = rpc.chain_id()
    if found != CHAIN_ID:
        raise RpcError(f"the RPC endpoint is on chain {found}, not Ethereum ({CHAIN_ID})")

    in_a_row = 0
    for done, address in enumerate(addresses, start=1):
        try:
            account_type = classify_code(rpc.get_code(address))
        except (RpcError, ValueError) as error:
            report.failures.append((address, str(error)))
            in_a_row += 1
            if in_a_row == MAX_FAILURES_IN_A_ROW:
                report.not_tried = len(addresses) - done
                break
            continue
        in_a_row = 0
        with db:  # one commit per address: an interruption keeps earlier results
            repo.set_account_type(db, CHAIN_ID, address, account_type)
        report.counts[account_type] += 1
    return report
