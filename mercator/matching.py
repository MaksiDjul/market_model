"""Matching engine driver: dispatches to Python books or C++ via ctypes."""
from __future__ import annotations
from mercator.book import OrderBook, Order


class MatchingEngine:
    """Central dispatch for all order matching."""

    def __init__(self, use_native: bool = False):
        self.use_native = use_native
        self._next_order_id = 100000
        self.total_trades = 0
        self.total_orders = 0

    def next_oid(self) -> int:
        self._next_order_id += 1
        return self._next_order_id

    def submit(self, book: OrderBook, is_bid: bool, price: float, qty: float,
               owner_id: int, tick: int, micro: int = 0,
               is_market: bool = False) -> list:
        order = Order(
            order_id=self.next_oid(), is_bid=is_bid,
            price=price, qty=qty,
            owner_id=owner_id, tick=tick, micro=micro
        )
        self.total_orders += 1
        if is_market:
            trades = book.submit_market(order)
        else:
            trades = book.submit_limit(order)
        self.total_trades += len(trades)
        return trades
