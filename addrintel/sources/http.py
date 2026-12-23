"""Download a file with the standard library. Every request has a timeout."""

from urllib.request import Request, urlopen

# Deliberately generic: it must not identify the person running the tool.
USER_AGENT = "addrintel/0.1"
TIMEOUT_SECONDS = 60  # for connecting and for each read, not the whole download
MAX_BYTES = 200 * 1024 * 1024


def get(url: str) -> bytes:
    """Return the body. Raise on an HTTP error, a timeout or an oversized file."""
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"download is larger than {MAX_BYTES} bytes")
    return data
