"""Trade tape, ring buffers and event logging.

Pre-allocated numpy ring buffers for time series; no per-frame allocation
after warm-up.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
import numpy as np
from mercator.ids import N_COUNTRIES, N_GOODS


class RingBuffer:
    """Fixed-capacity ring buffer backed by a numpy array."""

    def __init__(self, capacity: int, dtype=np.float64):
        self._buf = np.zeros(capacity, dtype=dtype)
        self._cap = capacity
        self._pos = 0
        self._count = 0

    def append(self, value):
        self._buf[self._pos % self._cap] = value
        self._pos += 1
        self._count = min(self._count + 1, self._cap)

    def get_all(self) -> np.ndarray:
        if self._count < self._cap:
            return self._buf[:self._count].copy()
        start = self._pos % self._cap
        return np.concatenate([self._buf[start:], self._buf[:start]])

    @property
    def last(self):
        if self._count == 0:
            return None
        return self._buf[(self._pos - 1) % self._cap]

    def __len__(self):
        return self._count


class RingBuffer2D:
    """Fixed-capacity ring buffer for multi-dimensional entries."""

    def __init__(self, capacity: int, width: int, dtype=np.float64):
        self._buf = np.zeros((capacity, width), dtype=dtype)
        self._cap = capacity
        self._width = width
        self._pos = 0
        self._count = 0

    def append(self, row: np.ndarray):
        self._buf[self._pos % self._cap] = row
        self._pos += 1
        self._count = min(self._count + 1, self._cap)

    def get_all(self) -> np.ndarray:
        if self._count < self._cap:
            return self._buf[:self._count].copy()
        start = self._pos % self._cap
        return np.concatenate([self._buf[start:], self._buf[:start]])

    @property
    def last(self) -> np.ndarray | None:
        if self._count == 0:
            return None
        return self._buf[(self._pos - 1) % self._cap].copy()

    def __len__(self):
        return self._count


@dataclass
class Event:
    tick: int
    kind: str
    country: int
    payload: dict = field(default_factory=dict)

    def __str__(self):
        extra = ", ".join(f"{k}={v}" for k, v in self.payload.items())
        return f"[t={self.tick}] {self.kind} (c={self.country}) {extra}"


class Tape:
    """Central recording system for the simulation."""

    def __init__(self, capacity: int = 2600):
        self.capacity = capacity
        # Per-country scalar series
        self.gdp = RingBuffer2D(capacity, N_COUNTRIES)
        self.gdp_per_capita = RingBuffer2D(capacity, N_COUNTRIES)
        self.population = RingBuffer2D(capacity, N_COUNTRIES)
        self.unemployment = RingBuffer2D(capacity, N_COUNTRIES)
        self.cpi = RingBuffer2D(capacity, N_COUNTRIES)
        self.money_supply = RingBuffer2D(capacity, N_COUNTRIES)
        self.gini = RingBuffer2D(capacity, N_COUNTRIES)
        self.capital_stock = RingBuffer2D(capacity, N_COUNTRIES)
        self.current_account = RingBuffer2D(capacity, N_COUNTRIES)
        self.wages = RingBuffer2D(capacity, N_COUNTRIES)
        self.food_security = RingBuffer2D(capacity, N_COUNTRIES)
        self.trade_per_tick = RingBuffer(capacity)
        self.output = RingBuffer2D(capacity, N_GOODS)

        # Per-good series (global average price)
        self.good_prices = RingBuffer2D(capacity, N_GOODS)
        # Money emergence: trade-leg share per good
        self.money_share = RingBuffer2D(capacity, N_GOODS)
        # Barter search cost (global)
        self.barter_cost = RingBuffer(capacity)
        # Netting efficiency
        self.netting_eff = RingBuffer(capacity)
        # FX rates: 10 pairs
        self.fx_rates = RingBuffer2D(capacity, 10)

        # Events log
        self.events: list[Event] = []

    def log_event(self, tick: int, kind: str, country: int = -1, **payload):
        self.events.append(Event(tick, kind, country, payload))

    def recent_events(self, n: int = 20) -> list[Event]:
        return self.events[-n:]
