"""Banks: warehouse receipts, fractional reserve, runs, currency birth.

Warehouses emerge from Finance firms. Reserve ratio is learned.
Suspension of convertibility births fiat currency.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Country, N_COUNTRIES
from mercator.config import WorldConfig


class Warehouse:
    """A warehouse that stores commodity money and issues receipts."""

    def __init__(self, wh_id: int, country: int, owner_firm_id: int):
        self.wh_id = wh_id
        self.country = country
        self.owner_firm_id = owner_firm_id
        self.alive = True
        self.metal_reserves = 0.0
        self.receipts_outstanding = 0.0
        self.target_reserve_ratio = 1.0  # starts fully backed
        self.learned_redemption_rate = 0.05
        self.profit_total = 0.0
        self.suspended = False
        self.suspension_tick = -1

    @property
    def reserve_ratio(self) -> float:
        if self.receipts_outstanding <= 0:
            return 1.0
        return self.metal_reserves / self.receipts_outstanding

    def deposit(self, metal_qty: float) -> float:
        """Accept metal deposit, issue receipts 1:1."""
        self.metal_reserves += metal_qty
        self.receipts_outstanding += metal_qty
        return metal_qty

    def redeem(self, receipt_qty: float) -> float:
        """Attempt to redeem receipts for metal."""
        if self.suspended:
            return 0.0
        actual = min(receipt_qty, self.metal_reserves)
        self.metal_reserves -= actual
        self.receipts_outstanding -= actual
        if actual < receipt_qty * 0.99 and not self.suspended:
            return actual  # partial redemption signals stress
        return actual

    def lend(self, amount: float) -> float:
        """Issue receipts backed by loan instead of deposit.

        Only if reserve ratio would stay above target.
        """
        new_outstanding = self.receipts_outstanding + amount
        new_ratio = self.metal_reserves / max(new_outstanding, 1e-10)
        if new_ratio < self.target_reserve_ratio:
            return 0.0
        self.receipts_outstanding += amount
        return amount

    def update_reserve_target(self, redemption_volatility: float):
        """Learn reserve ratio from observed redemption patterns."""
        safety_margin = 0.1
        new_target = min(1.0, self.learned_redemption_rate * 3.0 + safety_margin)
        self.target_reserve_ratio = max(0.05, new_target)

    def check_run(self, redemption_pressure: float, tick: int) -> bool:
        """Check if a bank run forces suspension."""
        if self.suspended:
            return False
        if redemption_pressure > self.metal_reserves:
            self.suspended = True
            self.suspension_tick = tick
            return True
        return False


class BankingSystem:
    """Manages all warehouses/banks across countries."""

    def __init__(self):
        self.warehouses: list[Warehouse] = []
        self.next_id = 0
        self.per_country: dict[int, list[Warehouse]] = {c: [] for c in range(N_COUNTRIES)}

    def create_warehouse(self, country: int, firm_id: int) -> Warehouse:
        wh = Warehouse(self.next_id, country, firm_id)
        self.warehouses.append(wh)
        self.per_country[country].append(wh)
        self.next_id += 1
        return wh

    def active_in(self, country: int) -> list[Warehouse]:
        return [w for w in self.per_country[country] if w.alive and not w.suspended]

    def total_receipts(self, country: int) -> float:
        return sum(w.receipts_outstanding for w in self.per_country[country] if w.alive)

    def total_reserves(self, country: int) -> float:
        return sum(w.metal_reserves for w in self.per_country[country] if w.alive)

    def aggregate_reserve_ratio(self, country: int) -> float:
        receipts = self.total_receipts(country)
        if receipts <= 0:
            return 1.0
        return self.total_reserves(country) / receipts

    def any_suspended(self, country: int) -> bool:
        return any(w.suspended for w in self.per_country[country] if w.alive)
