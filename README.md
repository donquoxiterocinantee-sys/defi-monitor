# DeFi Monitor

A real-time DeFi position monitor that tracks your lending, borrowing, staking, and liquidity positions across multiple DeFi protocols and chains. Monitors health factors, liquidation risks, and yield opportunities.

## Features

- **Multi-Protocol Support** - Aave, Compound, Uniswap, Curve, Lido, MakerDAO, and more
- **Health Factor Alerts** - Real-time liquidation risk monitoring
- **Yield Tracking** - APY monitoring across lending and LP positions
- **Gas Optimization** - Gas price monitoring with optimal transaction timing
- **Portfolio Dashboard** - Unified view of all DeFi positions
- **Historical Analytics** - Track position performance over time
- **Notification System** - Discord, Telegram, and email alerts

## Installation

```bash
pip install -r requirements.txt
```

## Configuration

```json
{
  "wallet_address": "0xYourAddress",
  "rpc_urls": {
    "ethereum": "https://eth-mainnet.g.alchemy.com/v2/YOUR_KEY",
    "polygon": "https://polygon-mainnet.g.alchemy.com/v2/YOUR_KEY"
  },
  "alerts": {
    "health_factor_threshold": 1.5,
    "discord_webhook": "https://discord.com/api/webhooks/..."
  }
}
```

## Usage

```bash
# Show all positions
python defi_monitor.py --show

# Monitor specific protocol
python defi_monitor.py --protocol aave

# Check liquidation risks
python defi_monitor.py --health-check

# Find best yields
python defi_monitor.py --yields --min-apy 5.0

# Start continuous monitoring
python defi_monitor.py --watch --interval 60
```

## Example Output

```
══════════════════════════════════════════════════════
  DeFi Position Monitor
  Wallet: 0x1234...abcd
  Updated: 2024-01-15 14:30 UTC
══════════════════════════════════════════════════════
  Protocol    Position     Asset    Amount     Value
  ────────────────────────────────────────────────────
  Aave V3     Supply       ETH      10.0       $25,000
  Aave V3     Borrow       USDC     8,000      $8,000
  Aave V3     Health Factor: 2.15  ✅ Safe
  Uniswap V3  LP           ETH/USDC Position   $12,500
  Lido        Staked       ETH      5.0        $12,500
  ────────────────────────────────────────────────────
  Net Value: $42,000
  Total Borrowed: $8,000
  Net APY: 4.2%
══════════════════════════════════════════════════════
```

## License

MIT License
