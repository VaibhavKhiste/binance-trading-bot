# Binance Futures Testnet Trading Bot

A clean, structured Python CLI application for placing orders on the **Binance USDT-M Futures Testnet**.

---

## Features

| Feature | Details |
|---|---|
| Order types | MARKET, LIMIT, STOP_MARKET (bonus) |
| Sides | BUY and SELL |
| CLI | `argparse` with subcommands: `place`, `info`, `open-orders` |
| Logging | Rotating file (`logs/trading_bot.log`) + coloured console |
| Error handling | API errors, network failures, input validation — all surfaced cleanly |
| Structure | Separate `client` / `orders` / `validators` / `logging_config` layers |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package marker
│   ├── client.py            # Binance REST client (signing, retries, error parsing)
│   ├── orders.py            # Order placement logic + OrderResult wrapper
│   ├── validators.py        # Input validation (symbol, side, type, qty, price)
│   └── logging_config.py   # Rotating file + coloured console logger
├── cli.py                   # CLI entry point (argparse subcommands)
├── logs/
│   └── trading_bot.log      # Sample log file (included)
├── .env.example             # Environment variable template
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Get Testnet Credentials

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in with your GitHub account
3. Go to **API Key** → generate a new key pair
4. Copy your **API Key** and **Secret Key**

### 2. Clone & Install

```bash
git clone https://github.com/VaibhavKhiste/binance-trading-bot.git
cd binance-trading-bot

# Create virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Environment

```bash
cp .env.example .env
```

Edit `.env`:

```env
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
BINANCE_BASE_URL=https://testnet.binancefuture.com
LOG_LEVEL=INFO
```

---

## How to Run

### Place a MARKET order

```bash
# BUY 0.01 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --qty 0.01

# SELL 0.01 BTC at market price
python cli.py place --symbol BTCUSDT --side SELL --type MARKET --qty 0.01
```

### Place a LIMIT order

```bash
# BUY 0.01 BTC at $95,000 limit
python cli.py place --symbol BTCUSDT --side BUY --type LIMIT --qty 0.01 --price 95000

# SELL 0.01 ETH at $3,200 limit, IOC time-in-force
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --qty 0.1 --price 3200 --tif IOC
```

### Place a STOP_MARKET order (bonus order type)

```bash
# Trigger a market SELL if price drops to $88,000
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --qty 0.01 --stop-price 88000
```

### View account balances

```bash
python cli.py info
```

### List open orders

```bash
python cli.py open-orders
python cli.py open-orders --symbol BTCUSDT
```

### Get help

```bash
python cli.py --help
python cli.py place --help
```

---

## Sample Output

### MARKET order
```
  Placing MARKET BUY order for 0.01 BTCUSDT...

  ======================================================
    ORDER RESPONSE
  ======================================================
    Order ID      : 3865921
    Client OID    : x-bot-12345
    Symbol        : BTCUSDT
    Side          : BUY
    Type          : MARKET
    Status        : FILLED
    Orig Qty      : 0.01
    Executed Qty  : 0.01
    Avg Price     : 96412.50
    Limit Price   : N/A
    Time-in-Force : GTC
  ======================================================

  SUCCESS — Order ID 3865921 is FILLED
```

### LIMIT order
```
  Placing LIMIT SELL order for 0.01 BTCUSDT...

  ======================================================
    ORDER RESPONSE
  ======================================================
    Order ID      : 3865989
    Symbol        : BTCUSDT
    Side          : SELL
    Type          : LIMIT
    Status        : NEW
    Orig Qty      : 0.01
    Executed Qty  : 0
    Avg Price     : N/A
    Limit Price   : 100000
    Time-in-Force : GTC
  ======================================================

  SUCCESS — Order ID 3865989 is NEW
```

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing `--price` for LIMIT | Validation error before any API call |
| Invalid symbol characters | Validation error |
| API error (e.g. insufficient margin) | Prints error code + message, exits with code 3 |
| Network timeout | Retried 3× then exits with code 4 |
| Missing API credentials | Immediate error with setup instructions |

---

## Logging

All activity is written to `logs/trading_bot.log` (rotating, max 5 MB × 3 backups).

Set `LOG_LEVEL=DEBUG` in `.env` to see full request/response bodies.

---

## Assumptions

- Testnet only — do **not** use on mainnet without changing `BINANCE_BASE_URL`
- Quantities must be ≥ 0.001; the bot does not auto-fetch symbol precision rules
- `STOP_MARKET` closes positions; ensure you have an open position before testing
- Python 3.8+ required

---

## Dependencies

| Package | Purpose |
|---|---|
| `requests` | HTTP client for REST API calls |
| `urllib3` | Retry logic |
| `python-dotenv` | Load credentials from `.env` |

---

## Author

**Vaibhav Khiste** — [github.com/VaibhavKhiste](https://github.com/VaibhavKhiste)
