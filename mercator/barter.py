"""Barter: pair books for direct goods-for-goods exchange.

Phase 0 of the price system. Orders are ratio-quoted:
"offering X of good A, wanting at least Y of good B" means
ratio = Y/X (price of A in terms of B).
"""
from __future__ import annotations
import numpy as np
from itertools import combinations
from mercator.ids import Good, N_GOODS, N_COUNTRIES
from mercator.book import OrderBook, Order


def pair_key(a: int, b: int) -> tuple[int, int]:
    return (min(a, b), max(a, b))


class PairBook:
    """A ratio-quoted order book for exchanging good A for good B."""

    def __init__(self, good_a: int, good_b: int, venue: int):
        self.good_a = good_a
        self.good_b = good_b
        self.venue = venue
        self.book = OrderBook(book_id=2000 + good_a * 100 + good_b * 10 + venue)
        self.trade_legs: list[tuple[int, int]] = []  # (good_offered, good_received) per trade

    def submit_offer(self, owner_id: int, offer_good: int, offer_qty: float,
                     want_good: int, want_qty: float, tick: int, micro: int,
                     next_oid: callable) -> list:
        """Submit a barter order.

        If offering good_a wanting good_b: this is an ASK (selling A for B).
        Price = want_qty/offer_qty (how much B per unit of A).
        """
        ratio = want_qty / max(offer_qty, 1e-10)
        if offer_good == self.good_a:
            order = Order(
                order_id=next_oid(), is_bid=False,
                price=ratio, qty=offer_qty,
                owner_id=owner_id, tick=tick, micro=micro
            )
        else:
            order = Order(
                order_id=next_oid(), is_bid=True,
                price=1.0 / max(ratio, 1e-10), qty=offer_qty,
                owner_id=owner_id, tick=tick, micro=micro
            )
        trades = self.book.submit_limit(order)
        for t in trades:
            self.trade_legs.append((offer_good, want_good))
        return trades

    def end_tick(self, tick: int):
        self.book.end_tick(tick)
        self.trade_legs.clear()


class BarterSystem:
    """Manages all pair books across venues (countries)."""

    def __init__(self):
        self.pair_books: dict[tuple[int, int, int], PairBook] = {}
        self._next_oid = 3000

        for venue in range(N_COUNTRIES):
            for a, b in combinations(range(N_GOODS), 2):
                key = (a, b, venue)
                self.pair_books[key] = PairBook(a, b, venue)

        # Track which goods appear in trade legs (for money emergence)
        self.trade_leg_counts = np.zeros(N_GOODS, dtype=np.int64)
        self.total_trade_legs = 0

    def _oid(self) -> int:
        self._next_oid += 1
        return self._next_oid

    def submit_offer(self, venue: int, owner_id: int,
                     offer_good: int, offer_qty: float,
                     want_good: int, want_qty: float,
                     tick: int, micro: int) -> list:
        a, b = min(offer_good, want_good), max(offer_good, want_good)
        key = (a, b, venue)
        pb = self.pair_books.get(key)
        if pb is None:
            return []
        trades = pb.submit_offer(owner_id, offer_good, offer_qty,
                                  want_good, want_qty, tick, micro,
                                  self._oid)
        for _ in trades:
            self.trade_leg_counts[offer_good] += 1
            self.trade_leg_counts[want_good] += 1
            self.total_trade_legs += 2
        return trades

    def money_share(self) -> np.ndarray:
        """Fraction of trade legs involving each good."""
        if self.total_trade_legs == 0:
            return np.zeros(N_GOODS)
        return self.trade_leg_counts / self.total_trade_legs

    def end_tick(self, tick: int):
        for pb in self.pair_books.values():
            pb.end_tick(tick)

    def reset_counts(self):
        self.trade_leg_counts[:] = 0
        self.total_trade_legs = 0
