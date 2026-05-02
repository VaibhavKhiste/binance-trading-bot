"""
orders.py
Order placement logic — decoupled from CLI and HTTP client.
Each function returns a structured OrderResult dict.
"""
import logging
from decimal import Decimal
from typing import Any, Dict, Optional

from bot.client import BinanceClient, BinanceAPIError, BinanceNetworkError

logger = logging.getLogger(__name__)


class OrderResult:
    """Lightweight wrapper around a Binance order response."""

    def __init__(self, raw: Dict[str, Any]):
        self.raw          = raw
        self.order_id     = raw.get("orderId")
        self.symbol       = raw.get("symbol")
        self.status       = raw.get("status")
        self.side         = raw.get("side")
        self.order_type   = raw.get("type")
        self.orig_qty     = raw.get("origQty")
        self.executed_qty = raw.get("executedQty")
        self.avg_price    = raw.get("avgPrice")
        self.price        = raw.get("price")
        self.time_in_force= raw.get("timeInForce")
        self.client_id    = raw.get("clientOrderId")

    def summary(self) -> str:
        lines = [
            "",
            "=" * 54,
            "  ORDER RESPONSE",
            "=" * 54,
            f"  Order ID      : {self.order_id}",
            f"  Client OID    : {self.client_id}",
            f"  Symbol        : {self.symbol}",
            f"  Side          : {self.side}",
            f"  Type          : {self.order_type}",
            f"  Status        : {self.status}",
            f"  Orig Qty      : {self.orig_qty}",
            f"  Executed Qty  : {self.executed_qty}",
            f"  Avg Price     : {self.avg_price or 'N/A'}",
            f"  Limit Price   : {self.price or 'N/A'}",
            f"  Time-in-Force : {self.time_in_force or 'N/A'}",
            "=" * 54,
        ]
        return "\n".join(lines)


def _log_request_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
) -> None:
    lines = [
        "",
        "-" * 54,
        "  ORDER REQUEST SUMMARY",
        "-" * 54,
        f"  Symbol     : {symbol}",
        f"  Side       : {side}",
        f"  Type       : {order_type}",
        f"  Quantity   : {quantity}",
    ]
    if price:
        lines.append(f"  Price      : {price}")
    if stop_price:
        lines.append(f"  Stop Price : {stop_price}")
    lines.append("-" * 54)
    logger.info("\n".join(lines))


def place_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
) -> OrderResult:
    """Place a MARKET order."""
    _log_request_summary(symbol, side, "MARKET", quantity)
    try:
        raw = client.place_order(
            symbol=symbol,
            side=side,
            type="MARKET",
            quantity=str(quantity),
            newOrderRespType="RESULT",
        )
        result = OrderResult(raw)
        logger.info("Market order placed successfully. orderId=%s status=%s",
                    result.order_id, result.status)
        return result
    except BinanceAPIError as exc:
        logger.error("Market order FAILED [API %s]: %s", exc.code, exc.message)
        raise
    except BinanceNetworkError as exc:
        logger.error("Market order FAILED [Network]: %s", exc)
        raise


def place_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    price: Decimal,
    time_in_force: str = "GTC",
) -> OrderResult:
    """Place a LIMIT order."""
    _log_request_summary(symbol, side, "LIMIT", quantity, price=price)
    try:
        raw = client.place_order(
            symbol=symbol,
            side=side,
            type="LIMIT",
            quantity=str(quantity),
            price=str(price),
            timeInForce=time_in_force,
            newOrderRespType="RESULT",
        )
        result = OrderResult(raw)
        logger.info("Limit order placed successfully. orderId=%s status=%s price=%s",
                    result.order_id, result.status, price)
        return result
    except BinanceAPIError as exc:
        logger.error("Limit order FAILED [API %s]: %s", exc.code, exc.message)
        raise
    except BinanceNetworkError as exc:
        logger.error("Limit order FAILED [Network]: %s", exc)
        raise


def place_stop_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    stop_price: Decimal,
) -> OrderResult:
    """Place a STOP_MARKET order (bonus order type)."""
    _log_request_summary(symbol, side, "STOP_MARKET", quantity, stop_price=stop_price)
    try:
        raw = client.place_order(
            symbol=symbol,
            side=side,
            type="STOP_MARKET",
            quantity=str(quantity),
            stopPrice=str(stop_price),
            newOrderRespType="RESULT",
        )
        result = OrderResult(raw)
        logger.info(
            "Stop-Market order placed. orderId=%s status=%s stopPrice=%s",
            result.order_id, result.status, stop_price,
        )
        return result
    except BinanceAPIError as exc:
        logger.error("Stop-Market order FAILED [API %s]: %s", exc.code, exc.message)
        raise
    except BinanceNetworkError as exc:
        logger.error("Stop-Market order FAILED [Network]: %s", exc)
        raise


def place_order_dispatch(
    client: BinanceClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
    time_in_force: str = "GTC",
) -> OrderResult:
    """
    Central dispatcher — routes to the correct placement function
    based on order_type. CLI layer calls this exclusively.
    """
    ot = order_type.upper()
    if ot == "MARKET":
        return place_market_order(client, symbol, side, quantity)
    elif ot == "LIMIT":
        return place_limit_order(client, symbol, side, quantity, price, time_in_force)
    elif ot in {"STOP_MARKET", "STOP"}:
        return place_stop_market_order(client, symbol, side, quantity, stop_price)
    else:
        raise ValueError(f"Unsupported order type: {order_type}")
