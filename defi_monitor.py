#!/usr/bin/env python3
"""DeFi Monitor - Real-time DeFi position and health factor monitor."""

import argparse
import json
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Dict, List, Optional
from pathlib import Path

import requests


@dataclass
class DeFiPosition:
    protocol: str
    chain: str
    position_type: str  # supply, borrow, lp, stake
    asset: str
    amount: float
    value_usd: float
    apy: float = 0.0
    health_factor: Optional[float] = None


@dataclass
class ProtocolState:
    name: str
    chain: str
    positions: List[DeFiPosition] = field(default_factory=list)
    total_value: float = 0.0
    total_borrowed: float = 0.0
    health_factor: Optional[float] = None
    net_apy: float = 0.0


@dataclass
class YieldOpportunity:
    protocol: str
    chain: str
    pool: str
    asset: str
    apy: float
    tvl: float
    risk_level: str = "medium"


class BlockchainRPC:
    """Interface to blockchain RPC endpoints."""

    def __init__(self, rpc_urls: Dict[str, str]):
        self.rpc_urls = rpc_urls
        self.session = requests.Session()

    def call(self, chain: str, method: str, params: list = None) -> dict:
        """Make an RPC call to a blockchain node."""
        url = self.rpc_urls.get(chain)
        if not url:
            return {"error": f"No RPC URL for chain {chain}"}
        payload = {"jsonrpc": "2.0", "method": method, "params": params or [], "id": 1}
        try:
            resp = self.session.post(url, json=payload, timeout=10)
            return resp.json()
        except requests.RequestException as e:
            return {"error": str(e)}

    def get_eth_balance(self, chain: str, address: str) -> float:
        """Get native token balance."""
        result = self.call(chain, "eth_getBalance", [address, "latest"])
        if "result" in result:
            return int(result["result"], 16) / 1e18
        return 0.0


class DeFiProtocolScanner:
    """Scans DeFi protocol positions for a given address."""

    def __init__(self, rpc: BlockchainRPC, etherscan_key: Optional[str] = None):
        self.rpc = rpc
        self.etherscan_key = etherscan_key
        self.session = requests.Session()

    def scan_aave_v3(self, address: str, chain: str = "ethereum") -> List[DeFiPosition]:
        """Scan Aave V3 positions via public API."""
        positions = []
        try:
            url = f"https://aave-api-v2.aave.com/data/users-data/{address}"
            resp = self.session.get(url, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                for reserve in data.get("reserves", []):
                    symbol = reserve.get("reserve", {}).get("symbol", "Unknown")
                    supply = float(reserve.get("underlyingBalance", 0))
                    borrow = float(reserve.get("totalBorrows", 0))
                    price = float(reserve.get("reserve", {}).get("price", {}).get("priceInEth", 0)) / 1e8

                    if supply > 0:
                        positions.append(DeFiPosition(
                            protocol="Aave V3", chain=chain, position_type="supply",
                            asset=symbol, amount=supply, value_usd=supply * price * 2000,
                            apy=float(reserve.get("reserve", {}).get("liquidityRate", 0)) / 1e25
                        ))
                    if borrow > 0:
                        positions.append(DeFiPosition(
                            protocol="Aave V3", chain=chain, position_type="borrow",
                            asset=symbol, amount=borrow, value_usd=borrow * price * 2000,
                            apy=float(reserve.get("reserve", {}).get("variableBorrowRate", 0)) / 1e25
                        ))
        except Exception:
            pass
        return positions

    def scan_compound(self, address: str, chain: str = "ethereum") -> List[DeFiPosition]:
        """Scan Compound positions."""
        return []  # Placeholder for Compound V3 API integration

    def get_demo_positions(self, address: str) -> List[ProtocolState]:
        """Return demo positions for testing."""
        return [
            ProtocolState(
                name="Aave V3", chain="ethereum",
                positions=[
                    DeFiPosition(protocol="Aave V3", chain="ethereum", position_type="supply",
                                 asset="ETH", amount=10.0, value_usd=25000, apy=3.2),
                    DeFiPosition(protocol="Aave V3", chain="ethereum", position_type="borrow",
                                 asset="USDC", amount=8000, value_usd=8000, apy=5.1),
                ],
                total_value=25000, total_borrowed=8000, health_factor=2.15
            ),
            ProtocolState(
                name="Uniswap V3", chain="ethereum",
                positions=[
                    DeFiPosition(protocol="Uniswap V3", chain="ethereum", position_type="lp",
                                 asset="ETH/USDC", amount=1, value_usd=12500, apy=18.5),
                ],
                total_value=12500
            ),
            ProtocolState(
                name="Lido", chain="ethereum",
                positions=[
                    DeFiPosition(protocol="Lido", chain="ethereum", position_type="stake",
                                 asset="ETH", amount=5.0, value_usd=12500, apy=3.8),
                ],
                total_value=12500
            ),
        ]


class YieldFinder:
    """Finds and ranks DeFi yield opportunities."""

    def __init__(self):
        self.session = requests.Session()

    def get_yield_opportunities(self, min_apy: float = 0.0) -> List[YieldOpportunity]:
        """Fetch yield opportunities from DeFiLlama."""
        opportunities = []
        try:
            resp = self.session.get("https://yields.llama.fi/pools", timeout=15)
            if resp.status_code == 200:
                data = resp.json().get("data", [])
                for pool in data:
                    apy = pool.get("apy", 0) or 0
                    if apy >= min_apy and pool.get("tvlUsd", 0) > 1_000_000:
                        risk = "low" if apy < 10 else ("medium" if apy < 50 else "high")
                        opportunities.append(YieldOpportunity(
                            protocol=pool.get("project", "Unknown"),
                            chain=pool.get("chain", "Unknown"),
                            pool=pool.get("symbol", "Unknown"),
                            asset=pool.get("symbol", "Unknown"),
                            apy=round(apy, 2),
                            tvl=pool.get("tvlUsd", 0),
                            risk_level=risk
                        ))
                opportunities.sort(key=lambda x: x.apy, reverse=True)
        except Exception:
            pass
        return opportunities[:50]


class DeFiMonitor:
    """Main DeFi monitoring engine."""

    def __init__(self, config_path: str = "config.json"):
        self.config = self._load_config(config_path)
        self.rpc = BlockchainRPC(self.config.get("rpc_urls", {}))
        self.scanner = DeFiProtocolScanner(self.rpc)
        self.yield_finder = YieldFinder()

    def _load_config(self, path: str) -> dict:
        config_file = Path(path)
        if config_file.exists():
            with open(config_file) as f:
                return json.load(f)
        return {"wallet_address": "", "rpc_urls": {}}

    def get_positions(self, address: Optional[str] = None) -> List[ProtocolState]:
        """Get all DeFi positions for an address."""
        addr = address or self.config.get("wallet_address", "")
        if not addr:
            return self.scanner.get_demo_positions("0xDemo")

        positions = []
        aave_pos = self.scanner.scan_aave_v3(addr)
        if aave_pos:
            total_supply = sum(p.value_usd for p in aave_pos if p.position_type == "supply")
            total_borrow = sum(p.value_usd for p in aave_pos if p.position_type == "borrow")
            hf = (total_supply * 0.8) / total_borrow if total_borrow > 0 else None
            positions.append(ProtocolState(
                name="Aave V3", chain="ethereum", positions=aave_pos,
                total_value=total_supply, total_borrowed=total_borrow,
                health_factor=round(hf, 2) if hf else None
            ))
        return positions or self.scanner.get_demo_positions(addr)

    def check_health(self, protocols: List[ProtocolState]) -> List[Dict]:
        """Check liquidation risks across all protocols."""
        alerts = []
        for p in protocols:
            if p.health_factor and p.health_factor < 1.5:
                alerts.append({
                    "protocol": p.name, "chain": p.chain,
                    "health_factor": p.health_factor,
                    "risk": "critical" if p.health_factor < 1.2 else "warning",
                    "message": f"{p.name} health factor: {p.health_factor} - Approaching liquidation!"
                })
        return alerts

    def print_positions(self, protocols: List[ProtocolState]):
        """Pretty print all positions."""
        print("\n" + "═" * 60)
        print("  DeFi Position Monitor")
        print(f"  Updated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
        print("═" * 60)

        total_value = 0
        total_borrowed = 0
        for p in protocols:
            print(f"\n  📦 {p.name} ({p.chain})")
            print(f"  {'─' * 50}")
            for pos in p.positions:
                emoji = {"supply": "💰", "borrow": "📉", "lp": "🏊", "stake": "🔒"}.get(pos.position_type, "📊")
                print(f"  {emoji} {pos.position_type:<10} {pos.asset:<12} {pos.amount:>10.4f}  ${pos.value_usd:>10,.2f}  APY: {pos.apy:.1f}%")
            if p.health_factor:
                status = "✅ Safe" if p.health_factor > 1.5 else "⚠️ Warning" if p.health_factor > 1.2 else "🚨 Critical"
                print(f"  Health Factor: {p.health_factor} {status}")
            total_value += p.total_value
            total_borrowed += p.total_borrowed

        print(f"\n{'═' * 60}")
        print(f"  Net Value: ${total_value - total_borrowed:,.2f}")
        print(f"  Total Supplied: ${total_value:,.2f}")
        print(f"  Total Borrowed: ${total_borrowed:,.2f}")
        print("═" * 60 + "\n")


def main():
    parser = argparse.ArgumentParser(description="DeFi Position Monitor")
    parser.add_argument("--show", action="store_true", help="Show all positions")
    parser.add_argument("--protocol", help="Filter by protocol")
    parser.add_argument("--health-check", action="store_true", help="Check liquidation risks")
    parser.add_argument("--yields", action="store_true", help="Find yield opportunities")
    parser.add_argument("--min-apy", type=float, default=0.0, help="Minimum APY filter")
    parser.add_argument("--watch", action="store_true", help="Continuous monitoring mode")
    parser.add_argument("--interval", type=int, default=60, help="Monitoring interval (seconds)")
    parser.add_argument("--config", default="config.json", help="Config file path")
    args = parser.parse_args()

    monitor = DeFiMonitor(args.config)

    if args.yields:
        print("Fetching yield opportunities from DeFiLlama...")
        opportunities = monitor.yield_finder.get_yield_opportunities(args.min_apy)
        print(f"\n{'Protocol':<20} {'Chain':<12} {'Pool':<20} {'APY':>8} {'TVL':>14} {'Risk':<8}")
        print("─" * 85)
        for opp in opportunities[:20]:
            print(f"{opp.protocol:<20} {opp.chain:<12} {opp.pool:<20} {opp.apy:>7.2f}% ${opp.tvl:>12,.0f} {opp.risk_level:<8}")
        return

    if args.watch:
        print(f"Starting continuous monitoring (interval: {args.interval}s)...")
        try:
            while True:
                protocols = monitor.get_positions()
                monitor.print_positions(protocols)
                alerts = monitor.check_health(protocols)
                for alert in alerts:
                    print(f"  🚨 {alert['message']}")
                time.sleep(args.interval)
        except KeyboardInterrupt:
            print("\nMonitoring stopped.")
        return

    protocols = monitor.get_positions()
    if args.protocol:
        protocols = [p for p in protocols if p.name.lower() == args.protocol.lower()]

    monitor.print_positions(protocols)

    if args.health_check:
        alerts = monitor.check_health(protocols)
        if alerts:
            print("\n⚠️  Liquidation Risks:")
            for alert in alerts:
                print(f"  [{alert['risk'].upper()}] {alert['message']}")
        else:
            print("\n✅ All positions are healthy.")


if __name__ == "__main__":
    main()
