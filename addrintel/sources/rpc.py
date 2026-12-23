"""A minimal Ethereum JSON-RPC client.

The URL may hold an API key, so no error raised here contains it. Errors are
raised `from None` because urllib's own messages can quote the URL, and the
server's error text is dropped because it could echo the key.
"""

import http.client
import json
import urllib.error
import urllib.parse
import urllib.request

_MAX_BYTES = 1_000_000  # far more than any reply we ask for


class RpcError(Exception):
    """A call failed. The message is safe to print."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects, so the request never goes to a host the user did not name."""

    def redirect_request(self, *args, **kwargs):
        return None


class RpcClient:
    def __init__(self, url: str, timeout: float = 10.0):
        try:
            parts = urllib.parse.urlsplit(url)
            valid = parts.scheme in ("http", "https") and bool(parts.hostname)
        except ValueError:
            valid = False
        if not valid:
            raise RpcError("the RPC URL is not a valid http(s) URL")
        self._url = url
        self._timeout = timeout
        self._open = urllib.request.build_opener(_NoRedirect).open

    def chain_id(self) -> int:
        result = self._call("eth_chainId", [])
        try:
            return int(result, 16)
        except (TypeError, ValueError):
            raise RpcError("eth_chainId returned something that is not a number") from None

    def get_code(self, address: str) -> str:
        result = self._call("eth_getCode", [address, "latest"])
        if not isinstance(result, str):
            raise RpcError("eth_getCode did not return a string")
        return result

    def _call(self, method: str, params: list):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
        try:
            request = urllib.request.Request(
                self._url,
                data=body.encode(),
                headers={"Content-Type": "application/json", "User-Agent": "addrintel"},
            )
            with self._open(request, timeout=self._timeout) as response:
                reply = json.loads(response.read(_MAX_BYTES))
        except urllib.error.HTTPError as error:
            raise RpcError(f"{method} failed: HTTP status {error.code}") from None
        except (OSError, http.client.HTTPException, ValueError) as error:
            # Only the type name: the message may contain the URL.
            raise RpcError(f"{method} failed: {type(error).__name__}") from None

        if not isinstance(reply, dict):
            raise RpcError(f"{method} returned an unexpected reply")
        if reply.get("error") is not None:
            error = reply["error"]
            code = error.get("code") if isinstance(error, dict) else None
            code = code if isinstance(code, int) else "unknown"
            raise RpcError(f"{method} failed: JSON-RPC error {code}")
        if "result" not in reply:
            raise RpcError(f"{method} returned no result")
        return reply["result"]
