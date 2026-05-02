"""
validators.py
Input validation for CLI arguments before any API call is made.
"""
import logging
from decimal import Decimal, InvalidOperation
from typing import Optional

logger = logging.getLogger(__name__)

VALID_SIDES       = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET", "STOP"}
MIN_QUANTITY      = Decimal("0.001")


class ValidationError(ValueError):
    """Raised when user-supplied input fails validation."""


def validate_symbol(symbol: str) -> str:
    s = symbol.strip().upper()
    if not s or not s.isalnum():
        raise ValidationError(
            f"Invalid symbol '{symbol}'. Must be alphanumeric, e.g. BTCUSDT."
        )
    logger.debug("Symbol validated: %s", s)
    return s


def validate_side(side: str) -> str:
    s = side.strip().upper()
    if s not in VALID_SIDES:
        raise ValidationError(
            f"Invalid side '{side}'. Must be one of: {', '.join(VALID_SIDES)}."
        )
    logger.debug("Side validated: %s", s)
    return s


def validate_order_type(order_type: str) -> str:
    t = order_type.strip().upper()
    if t not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(VALID_ORDER_TYPES)}."
        )
    logger.debug("Order type validated: %s", t)
    return t


def validate_quantity(qty: str) -> Decimal:
    try:
        q = Decimal(str(qty))
    except InvalidOperation:
        raise ValidationError(f"Invalid quantity '{qty}'. Must be a positive number.")
    if q <= 0:
        raise ValidationError(f"Quantity must be greater than zero, got {qty}.")
    if q < MIN_QUANTITY:
        raise ValidationError(
            f"Quantity {qty} is below minimum allowed ({MIN_QUANTITY})."
        )
    logger.debug("Quantity validated: %s", q)
    return q


def validate_price(price: Optional[str], order_type: str) -> Optional[Decimal]:
    """Price is required for LIMIT / STOP orders; must be None for MARKET."""
    ot = order_type.strip().upper()
    needs_price = ot in {"LIMIT", "STOP"}

    if needs_price:
        if price is None:
            raise ValidationError(
                f"--price is required for {ot} orders."
            )
        try:
            p = Decimal(str(price))
        except InvalidOperation:
            raise ValidationError(
                f"Invalid price '{price}'. Must be a positive number."
            )
        if p <= 0:
            raise ValidationError(f"Price must be greater than zero, got {price}.")
        logger.debug("Price validated: %s", p)
        return p

    # MARKET / STOP_MARKET — price must not be provided
    if price is not None:
        logger.warning(
            "Price value '%s' supplied for %s order will be ignored.", price, ot
        )
    return None


def validate_stop_price(stop_price: Optional[str], order_type: str) -> Optional[Decimal]:
    """stop_price required for STOP and STOP_MARKET orders."""
    ot = order_type.strip().upper()
    if ot in {"STOP", "STOP_MARKET"}:
        if stop_price is None:
            raise ValidationError(
                f"--stop-price is required for {ot} orders."
            )
        try:
            sp = Decimal(str(stop_price))
        except InvalidOperation:
            raise ValidationError(
                f"Invalid stop_price '{stop_price}'. Must be a positive number."
            )
        if sp <= 0:
            raise ValidationError(
                f"Stop price must be greater than zero, got {stop_price}."
            )
        logger.debug("Stop price validated: %s", sp)
        return sp
    return None
