#!/usr/bin/env python3
"""
cli.py
Command-line interface for the Binance Futures Testnet Trading Bot.

Usage examples:
  python cli.py place --symbol BTCUSDT --side BUY  --type MARKET --qty 0.01
  python cli.py place --symbol BTCUSDT --side SELL --type LIMIT  --qty 0.01 --price 95000
  python cli.py place --symbol BTCUSDT --side BUY  --type STOP_MARKET --qty 0.01 --stop-price 88000
  python cli.py info
  python cli.py open-orders --symbol BTCUSDT
"""

import argparse
import os
import sys
from decimal import Decimal

from dotenv import load_dotenv

from bot.client import BinanceClient, BinanceAPIError, BinanceNetworkError
from bot.logging_config import setup_logging
from bot.orders import place_order_dispatch
from bot.validators import (
    ValidationError,
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
    validate_stop_price,
)

# ── Bootstrap ────────────────────────────────────────────────────────────────
load_dotenv()
logger = setup_logging(os.getenv("LOG_LEVEL", "INFO"))

import logging
log = logging.getLogger("cli")


def _get_client() -> BinanceClient:
    api_key    = os.getenv("BINANCE_API_KEY",    "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()
    base_url   = os.getenv("BINANCE_BASE_URL", "https://testnet.binancefuture.com")

    if not api_key or not api_secret:
        log.error(
            "BINANCE_API_KEY and BINANCE_API_SECRET must be set "
            "(in .env file or environment variables)."
        )
        sys.exit(1)

    return BinanceClient(api_key, api_secret, base_url)


# ── Sub-command handlers ─────────────────────────────────────────────────────

def cmd_place(args: argparse.Namespace) -> None:
    """Validate inputs, place order, print result."""
    try:
        symbol     = validate_symbol(args.symbol)
        side       = validate_side(args.side)
        order_type = validate_order_type(args.type)
        quantity   = validate_quantity(args.qty)
        price      = validate_price(args.price, order_type)
        stop_price = validate_stop_price(args.stop_price, order_type)
        tif        = (args.tif or "GTC").upper()
    except ValidationError as exc:
        log.error("Validation failed: %s", exc)
        print(f"\n  ERROR: {exc}\n")
        sys.exit(2)

    client = _get_client()

    print(f"\n  Placing {order_type} {side} order for {quantity} {symbol}...")

    try:
        result = place_order_dispatch(
            client=client,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
            time_in_force=tif,
        )
        print(result.summary())
        print(f"\n  SUCCESS — Order ID {result.order_id} is {result.status}\n")

    except BinanceAPIError as exc:
        print(f"\n  FAILED — Binance API Error [{exc.code}]: {exc.message}\n")
        sys.exit(3)
    except BinanceNetworkError as exc:
        print(f"\n  FAILED — Network Error: {exc}\n")
        sys.exit(4)


def cmd_info(args: argparse.Namespace) -> None:
    """Print account balance summary."""
    client = _get_client()
    try:
        account = client.get_account()
        assets = [a for a in account.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
        print("\n  ACCOUNT BALANCES")
        print("  " + "-" * 42)
        for a in assets:
            print(f"  {a['asset']:10s}  wallet={a['walletBalance']:>16s}  "
                  f"unrealised PnL={a.get('unrealizedProfit','N/A')}")
        if not assets:
            print("  No assets with non-zero balance found.")
        print()
    except (BinanceAPIError, BinanceNetworkError) as exc:
        print(f"\n  FAILED: {exc}\n")
        sys.exit(3)


def cmd_open_orders(args: argparse.Namespace) -> None:
    """List open orders, optionally filtered by symbol."""
    client = _get_client()
    symbol = args.symbol.upper() if args.symbol else None
    try:
        orders = client.get_open_orders(symbol)
        if not orders:
            print(f"\n  No open orders{' for ' + symbol if symbol else ''}.\n")
            return
        print(f"\n  OPEN ORDERS ({len(orders)} found)")
        print("  " + "-" * 70)
        for o in orders:
            print(
                f"  [{o['orderId']}] {o['symbol']} {o['side']} {o['type']} "
                f"qty={o['origQty']} price={o.get('price','N/A')} status={o['status']}"
            )
        print()
    except (BinanceAPIError, BinanceNetworkError) as exc:
        print(f"\n  FAILED: {exc}\n")
        sys.exit(3)


# ── Argument parser ──────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # ── place ───────────────────────────────────────────────────────
    place = sub.add_parser("place", help="Place a futures order")
    place.add_argument("--symbol", required=True,
                       help="Trading pair, e.g. BTCUSDT")
    place.add_argument("--side",   required=True,
                       choices=["BUY", "SELL"],
                       type=str.upper,
                       help="Order side: BUY or SELL")
    place.add_argument("--type",   required=True,
                       dest="type",
                       choices=["MARKET", "LIMIT", "STOP_MARKET", "STOP"],
                       type=str.upper,
                       help="Order type")
    place.add_argument("--qty",    required=True,
                       help="Order quantity (e.g. 0.01)")
    place.add_argument("--price",  default=None,
                       help="Limit price (required for LIMIT orders)")
    place.add_argument("--stop-price", dest="stop_price", default=None,
                       help="Stop trigger price (required for STOP/STOP_MARKET orders)")
    place.add_argument("--tif",    default="GTC",
                       choices=["GTC", "IOC", "FOK"],
                       type=str.upper,
                       help="Time-in-Force for LIMIT orders (default: GTC)")
    place.set_defaults(func=cmd_place)

    # ── info ────────────────────────────────────────────────────────
    info = sub.add_parser("info", help="Show account balance")
    info.set_defaults(func=cmd_info)

    # ── open-orders ─────────────────────────────────────────────────
    oo = sub.add_parser("open-orders", help="List open orders")
    oo.add_argument("--symbol", default=None,
                    help="Filter by symbol (optional)")
    oo.set_defaults(func=cmd_open_orders)

    return parser


def main() -> None:
    parser = build_parser()
    args   = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
