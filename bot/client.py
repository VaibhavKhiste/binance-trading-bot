"""
client.py
Low-level Binance Futures Testnet REST client.
Handles: HMAC-SHA256 signing, timestamping, request retries, HTTP error parsing.
"""
import hashlib
import hmac
import logging
import time
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

BASE_URL        = "https://testnet.binancefuture.com"
RECV_WINDOW     = 5000          # ms tolerance for clock drift
MAX_RETRIES     = 3
BACKOFF_FACTOR  = 0.5
TIMEOUT_SECS    = 10


class BinanceAPIError(Exception):
    """Raised when Binance returns a non-2xx response or API error code."""
    def __init__(self, code: int, message: str):
        self.code    = code
        self.message = message
        super().__init__(f"Binance API Error [{code}]: {message}")


class BinanceNetworkError(Exception):
    """Raised on network / timeout failures."""


class BinanceClient:
    """
    Thin wrapper around the Binance Futures Testnet REST API.

    Responsibilities:
      - Attach API-Key header to every request
      - Sign requests that require a signature (SIGNED endpoints)
      - Parse and surface API errors
      - Retry on transient network failures
    """

    def __init__(self, api_key: str, api_secret: str, base_url: str = BASE_URL):
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")
        self._api_key    = api_key
        self._api_secret = api_secret.encode()
        self._base_url   = base_url.rstrip("/")
        self._session    = self._build_session()
        logger.info("BinanceClient initialised → %s", self._base_url)

    # ── Session construction ────────────────────────────────────────
    @staticmethod
    def _build_session() -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=MAX_RETRIES,
            backoff_factor=BACKOFF_FACTOR,
            status_forcelist={429, 500, 502, 503, 504},
            allowed_methods={"GET", "POST", "DELETE"},
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://",  adapter)
        return session

    # ── Signing ─────────────────────────────────────────────────────
    def _sign(self, params: Dict[str, Any]) -> str:
        query = urlencode(params)
        sig   = hmac.new(self._api_secret, query.encode(), hashlib.sha256).hexdigest()
        return sig

    def _signed_params(self, params: Dict[str, Any]) -> Dict[str, Any]:
        params = {k: v for k, v in params.items() if v is not None}
        params["timestamp"]  = int(time.time() * 1000)
        params["recvWindow"] = RECV_WINDOW
        params["signature"]  = self._sign(params)
        return params

    # ── Core request dispatcher ─────────────────────────────────────
    def _request(
        self,
        method:  str,
        path:    str,
        params:  Optional[Dict[str, Any]] = None,
        signed:  bool = False,
    ) -> Dict[str, Any]:
        url     = f"{self._base_url}{path}"
        headers = {"X-MBX-APIKEY": self._api_key}
        params  = params or {}

        if signed:
            params = self._signed_params(params)

        log_params = {k: v for k, v in params.items() if k != "signature"}
        logger.debug(">>> %s %s  params=%s", method.upper(), path, log_params)

        try:
            response = self._session.request(
                method.upper(),
                url,
                params=params if method.upper() == "GET" else None,
                data=params  if method.upper() != "GET" else None,
                headers=headers,
                timeout=TIMEOUT_SECS,
            )
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s %s", method, path)
            raise BinanceNetworkError(f"Request timed out ({TIMEOUT_SECS}s).") from exc
        except requests.exceptions.ConnectionError as exc:
            logger.error("Connection error: %s", exc)
            raise BinanceNetworkError(f"Network connection failed: {exc}") from exc
        except requests.exceptions.RequestException as exc:
            logger.error("Unexpected request error: %s", exc)
            raise BinanceNetworkError(f"Request failed: {exc}") from exc

        logger.debug("<<< HTTP %s  body=%s", response.status_code, response.text[:500])

        # ── Parse JSON ──────────────────────────────────────────────
        try:
            data = response.json()
        except ValueError:
            logger.error("Non-JSON response body: %s", response.text[:300])
            raise BinanceAPIError(-1, f"Non-JSON response (HTTP {response.status_code})")

        # ── Surface API-level errors ────────────────────────────────
        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            logger.error(
                "API error code=%s msg=%s", data.get("code"), data.get("msg")
            )
            raise BinanceAPIError(data["code"], data.get("msg", "Unknown API error"))

        if not response.ok:
            raise BinanceAPIError(
                response.status_code,
                f"HTTP {response.status_code}: {response.text[:200]}",
            )

        return data

    # ── Public helpers ──────────────────────────────────────────────
    def get_server_time(self) -> int:
        data = self._request("GET", "/fapi/v1/time")
        return data["serverTime"]

    def get_exchange_info(self) -> Dict[str, Any]:
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_account(self) -> Dict[str, Any]:
        return self._request("GET", "/fapi/v2/account", signed=True)

    def place_order(self, **kwargs) -> Dict[str, Any]:
        """
        Place a futures order.
        kwargs are passed directly as POST params (symbol, side, type, …).
        """
        params = {k.upper() if k != "stopPrice" else "stopPrice": v
                  for k, v in kwargs.items()}
        # Normalise key casing expected by Binance
        normalised = {}
        key_map = {
            "SYMBOL":           "symbol",
            "SIDE":             "side",
            "TYPE":             "type",
            "QUANTITY":         "quantity",
            "PRICE":            "price",
            "STOPPRICE":        "stopPrice",
            "TIMEINFORCE":      "timeInForce",
            "REDUCEONLY":       "reduceOnly",
            "NEWORDERRESPTYPE": "newOrderRespType",
        }
        for k, v in kwargs.items():
            mapped = key_map.get(k.upper(), k)
            normalised[mapped] = v

        logger.info(
            "Placing order: symbol=%s side=%s type=%s qty=%s price=%s",
            normalised.get("symbol"),
            normalised.get("side"),
            normalised.get("type"),
            normalised.get("quantity"),
            normalised.get("price", "N/A"),
        )
        return self._request("POST", "/fapi/v1/order", params=normalised, signed=True)

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        return self._request(
            "DELETE", "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def get_open_orders(self, symbol: Optional[str] = None) -> Any:
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", params=params, signed=True)
