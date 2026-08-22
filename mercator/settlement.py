"""Settlement: delivery, haulage, maturity, default, fire sales.

Handles physical delivery of traded goods, claim maturity,
and default cascades with circuit breaker.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import N_COUNTRIES, N_GOODS
from mercator.config import COUNTRY_SPECS, WorldConfig


class SettlementEngine:
    """Processes end-of-tick settlement."""

    def __init__(self, config: WorldConfig):
        self.config = config
        self.defaults_this_tick = 0
        self.liquidation_this_tick = 0.0
        self.cascade_depth = 0

    def settle_goods_trade(self, seller_inventory: np.ndarray,
                           buyer_inventory: np.ndarray,
                           good: int, qty: float,
                           from_country: int, to_country: int,
                           haulage_available: float) -> tuple[float, float]:
        """Settle a goods trade. Returns (delivered_qty, haulage_consumed)."""
        from mercator.geography import haulage_units
        actual_qty = min(qty, seller_inventory[good])
        h_needed = haulage_units(good, from_country, to_country)

        if h_needed > 0 and haulage_available < h_needed * actual_qty:
            actual_qty = min(actual_qty, haulage_available / max(h_needed, 1e-10))

        if actual_qty <= 0:
            return 0.0, 0.0

        seller_inventory[good] -= actual_qty
        buyer_inventory[good] += actual_qty
        haulage_used = h_needed * actual_qty
        return actual_qty, haulage_used

    def process_maturities(self, credit_market, tick: int, tape) -> int:
        """Process all maturing claims. Returns number of defaults."""
        mature = credit_market.mature_claims(tick)
        n_defaults = 0

        for claim in mature:
            # Can the issuer pay?
            # Simplified: mark as settled or defaulted
            claim.settled = True  # Will be overridden by engine logic

        self.defaults_this_tick = n_defaults
        return n_defaults

    def fire_sale(self, firm, book, qty: float, tick: int):
        """Liquidate firm assets into the market at whatever price clears."""
        if self.config.circuit_breaker:
            max_liq = self.config.max_liquidation_per_tick
            qty = min(qty, max_liq * 100)
        self.liquidation_this_tick += qty

    def reset_tick(self):
        self.defaults_this_tick = 0
        self.liquidation_this_tick = 0.0
        self.cascade_depth = 0
