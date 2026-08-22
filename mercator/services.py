"""Services: non-storable capacity that perishes at end of tick.

Sellers discount aggressively as micro-rounds run out.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Service, N_COUNTRIES


class ServiceMarket:
    """Tracks capacity and consumption for one service type."""

    def __init__(self, service: Service):
        self.service = service
        self.capacity = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.consumed = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.price_last = np.full(N_COUNTRIES, np.nan)

    def set_capacity(self, country: int, qty: float):
        self.capacity[country] = qty

    def consume(self, country: int, qty: float) -> float:
        available = self.capacity[country] - self.consumed[country]
        actual = min(qty, available)
        self.consumed[country] += actual
        return actual

    def remaining(self, country: int) -> float:
        return max(0.0, self.capacity[country] - self.consumed[country])

    def utilization(self, country: int) -> float:
        if self.capacity[country] <= 0:
            return 0.0
        return self.consumed[country] / self.capacity[country]

    def end_tick(self):
        """Unsold capacity perishes."""
        self.capacity[:] = 0.0
        self.consumed[:] = 0.0


class ServiceManager:
    """Manages all five service markets."""

    def __init__(self):
        self.markets: dict[Service, ServiceMarket] = {}
        for s in Service:
            self.markets[s] = ServiceMarket(s)

    def get(self, service: Service) -> ServiceMarket:
        return self.markets[service]

    def end_tick(self):
        for m in self.markets.values():
            m.end_tick()
