"""Continuous double-auction order book with price-time priority.

This is the ONLY mechanism that produces a price anywhere in the codebase.
"""
from __future__ import annotations
import heapq
from dataclasses import dataclass, field
from typing import Optional
from mercator.ids import OrderId, BookId


@dataclass
class Order:
    order_id: int
    is_bid: bool
    price: float
    qty: float
    owner_id: int
    tick: int
    micro: int = 0
    time_seq: int = 0
    remaining: float = 0.0
    cancelled: bool = False

    def __post_init__(self):
        if self.remaining == 0.0:
            self.remaining = self.qty


@dataclass
class Trade:
    tick: int
    micro: int
    book_id: int
    price: float
    qty: float
    bid_owner: int
    ask_owner: int
    bid_order_id: int
    ask_order_id: int
    aggressor: str  # "bid" or "ask"


class OrderBook:
    def __init__(self, book_id: int):
        self.book_id = book_id
        self._next_seq = 0
        self._bids: list[tuple] = []  # max-heap via negated price
        self._asks: list[tuple] = []  # min-heap
        self._orders: dict[int, Order] = {}
        self._trades: list[Trade] = []
        self._tick_trades: list[Trade] = []
        # OHLC tracking per tick
        self._current_tick = -1
        self._tick_open: Optional[float] = None
        self._tick_high: Optional[float] = None
        self._tick_low: Optional[float] = None
        self._tick_close: Optional[float] = None
        self._tick_volume = 0.0
        self._ohlc_history: list[tuple] = []  # (tick, O, H, L, C, V)
        self._last_price: Optional[float] = None
        self._total_volume = 0.0

    def _seq(self) -> int:
        s = self._next_seq
        self._next_seq += 1
        return s

    def submit_limit(self, order: Order) -> list[Trade]:
        order.time_seq = self._seq()
        self._orders[order.order_id] = order
        trades = self._match(order)
        if order.remaining > 0 and not order.cancelled:
            if order.is_bid:
                heapq.heappush(self._bids, (-order.price, order.time_seq, order.order_id))
            else:
                heapq.heappush(self._asks, (order.price, order.time_seq, order.order_id))
        return trades

    def submit_market(self, order: Order) -> list[Trade]:
        order.time_seq = self._seq()
        self._orders[order.order_id] = order
        trades = self._match(order)
        # market orders do not rest on the book
        if order.remaining > 0:
            order.cancelled = True
        return trades

    def cancel(self, order_id: int) -> bool:
        if order_id in self._orders:
            self._orders[order_id].cancelled = True
            return True
        return False

    def _match(self, incoming: Order) -> list[Trade]:
        trades = []
        if incoming.is_bid:
            heap = self._asks
            while incoming.remaining > 0 and heap:
                best_price, best_seq, best_id = heap[0]
                resting = self._orders.get(best_id)
                if resting is None or resting.cancelled or resting.remaining <= 0:
                    heapq.heappop(heap)
                    continue
                if incoming.price < best_price:
                    break
                fill_qty = min(incoming.remaining, resting.remaining)
                fill_price = resting.price  # price-time: resting order's price
                if incoming.owner_id == resting.owner_id:
                    # self-trade prevention
                    heapq.heappop(heap)
                    continue
                incoming.remaining -= fill_qty
                resting.remaining -= fill_qty
                t = Trade(
                    tick=incoming.tick, micro=incoming.micro,
                    book_id=self.book_id, price=fill_price, qty=fill_qty,
                    bid_owner=incoming.owner_id, ask_owner=resting.owner_id,
                    bid_order_id=incoming.order_id, ask_order_id=resting.order_id,
                    aggressor="bid",
                )
                trades.append(t)
                self._record_trade(t)
                if resting.remaining <= 0:
                    heapq.heappop(heap)
        else:
            heap = self._bids
            while incoming.remaining > 0 and heap:
                neg_price, best_seq, best_id = heap[0]
                resting = self._orders.get(best_id)
                if resting is None or resting.cancelled or resting.remaining <= 0:
                    heapq.heappop(heap)
                    continue
                if incoming.price > -neg_price:
                    break
                fill_qty = min(incoming.remaining, resting.remaining)
                fill_price = resting.price
                if incoming.owner_id == resting.owner_id:
                    heapq.heappop(heap)
                    continue
                incoming.remaining -= fill_qty
                resting.remaining -= fill_qty
                t = Trade(
                    tick=incoming.tick, micro=incoming.micro,
                    book_id=self.book_id, price=fill_price, qty=fill_qty,
                    bid_owner=resting.owner_id, ask_owner=incoming.owner_id,
                    bid_order_id=resting.order_id, ask_order_id=incoming.order_id,
                    aggressor="ask",
                )
                trades.append(t)
                self._record_trade(t)
                if resting.remaining <= 0:
                    heapq.heappop(heap)
        return trades

    def _record_trade(self, t: Trade):
        self._trades.append(t)
        self._tick_trades.append(t)
        self._last_price = t.price
        self._total_volume += t.qty
        if self._tick_open is None:
            self._tick_open = t.price
        self._tick_high = max(self._tick_high, t.price) if self._tick_high is not None else t.price
        self._tick_low = min(self._tick_low, t.price) if self._tick_low is not None else t.price
        self._tick_close = t.price
        self._tick_volume += t.qty

    def end_tick(self, tick: int):
        if self._tick_open is not None:
            self._ohlc_history.append((
                tick, self._tick_open, self._tick_high,
                self._tick_low, self._tick_close, self._tick_volume
            ))
        self._current_tick = tick
        self._tick_open = None
        self._tick_high = None
        self._tick_low = None
        self._tick_close = None
        self._tick_volume = 0.0
        self._tick_trades = []

    # --- Analytics ---

    @property
    def best_bid(self) -> Optional[float]:
        while self._bids:
            neg_p, seq, oid = self._bids[0]
            o = self._orders.get(oid)
            if o and not o.cancelled and o.remaining > 0:
                return -neg_p
            heapq.heappop(self._bids)
        return None

    @property
    def best_ask(self) -> Optional[float]:
        while self._asks:
            p, seq, oid = self._asks[0]
            o = self._orders.get(oid)
            if o and not o.cancelled and o.remaining > 0:
                return p
            heapq.heappop(self._asks)
        return None

    @property
    def spread(self) -> Optional[float]:
        bb, ba = self.best_bid, self.best_ask
        if bb is not None and ba is not None:
            return ba - bb
        return None

    @property
    def mid(self) -> Optional[float]:
        bb, ba = self.best_bid, self.best_ask
        if bb is not None and ba is not None:
            return (bb + ba) / 2.0
        return None

    @property
    def last(self) -> Optional[float]:
        return self._last_price

    def depth(self, n_levels: int = 5) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
        bids_out: list[tuple[float, float]] = []
        asks_out: list[tuple[float, float]] = []
        seen_bid: dict[float, float] = {}
        for neg_p, seq, oid in sorted(self._bids):
            o = self._orders.get(oid)
            if o and not o.cancelled and o.remaining > 0:
                p = -neg_p
                seen_bid[p] = seen_bid.get(p, 0) + o.remaining
        for p in sorted(seen_bid, reverse=True)[:n_levels]:
            bids_out.append((p, seen_bid[p]))

        seen_ask: dict[float, float] = {}
        for ap, seq, oid in sorted(self._asks):
            o = self._orders.get(oid)
            if o and not o.cancelled and o.remaining > 0:
                seen_ask[ap] = seen_ask.get(ap, 0) + o.remaining
        for p in sorted(seen_ask)[:n_levels]:
            asks_out.append((p, seen_ask[p]))
        return bids_out, asks_out

    def vwap(self, last_n: int = 50) -> Optional[float]:
        recent = self._trades[-last_n:] if self._trades else []
        if not recent:
            return None
        total_val = sum(t.price * t.qty for t in recent)
        total_qty = sum(t.qty for t in recent)
        return total_val / total_qty if total_qty > 0 else None

    def clear_all(self):
        self._bids.clear()
        self._asks.clear()
        self._orders.clear()
        self._next_seq = 0

    @property
    def ohlc_history(self) -> list[tuple]:
        return self._ohlc_history

    @property
    def trade_count(self) -> int:
        return len(self._trades)

    @property
    def total_volume(self) -> float:
        return self._total_volume
