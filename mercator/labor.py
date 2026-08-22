"""Labour market: wage discovery through order books.

Households supply labour hours; firms demand them.
The wage is the clearing price — no wage constant exists.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Country, N_COUNTRIES
from mercator.book import OrderBook, Order


class LabourMarket:
    """One labour book per country."""

    def __init__(self):
        self.books: dict[int, OrderBook] = {}
        for c in Country:
            self.books[c] = OrderBook(book_id=1000 + c)
        self._next_order_id = 0
        self.wages = np.full(N_COUNTRIES, np.nan)
        self.employment = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.unemployment_rate = np.zeros(N_COUNTRIES, dtype=np.float64)

    def _oid(self) -> int:
        self._next_order_id += 1
        return self._next_order_id

    def post_supply(self, country: int, worker_id: int, hours: float,
                    reservation_wage: float, tick: int, micro: int = 0):
        """Worker offers hours at a minimum wage (in real-cost units)."""
        if hours <= 0:
            return
        order = Order(
            order_id=self._oid(), is_bid=False,
            price=reservation_wage, qty=hours,
            owner_id=worker_id, tick=tick, micro=micro
        )
        self.books[country].submit_limit(order)

    def post_demand(self, country: int, firm_id: int, hours: float,
                    max_wage: float, tick: int, micro: int = 0):
        """Firm bids for hours at a maximum wage."""
        if hours <= 0:
            return
        order = Order(
            order_id=self._oid(), is_bid=True,
            price=max_wage, qty=hours,
            owner_id=firm_id, tick=tick, micro=micro
        )
        self.books[country].submit_limit(order)

    def clear(self, tick: int):
        """End-of-tick: record wages and stats."""
        for c in Country:
            book = self.books[c]
            vw = book.vwap()
            self.wages[c] = vw if vw is not None else self.wages[c]
            book.end_tick(tick)

    def reset_books(self):
        for c in Country:
            self.books[c].clear_all()
