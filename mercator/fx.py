"""FX: order books per currency pair, triangular arbitrage.

Ten books for 5 currencies. Rates emerge from trade flows.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import N_COUNTRIES
from mercator.book import OrderBook, Order


def fx_pair_index(a: int, b: int) -> int:
    """Map ordered pair (a, b) where a < b to a linear index 0..9."""
    assert a < b
    return a * (2 * N_COUNTRIES - a - 1) // 2 + (b - a - 1)


def all_fx_pairs() -> list[tuple[int, int]]:
    pairs = []
    for a in range(N_COUNTRIES):
        for b in range(a + 1, N_COUNTRIES):
            pairs.append((a, b))
    return pairs


class FXMarket:
    """Order books for every currency pair."""

    def __init__(self):
        self.pairs = all_fx_pairs()
        self.books: dict[tuple[int, int], OrderBook] = {}
        self._next_oid = 60000

        for i, (a, b) in enumerate(self.pairs):
            self.books[(a, b)] = OrderBook(book_id=6000 + i)

        self.rates = np.ones((N_COUNTRIES, N_COUNTRIES), dtype=np.float64)

    def _oid(self) -> int:
        self._next_oid += 1
        return self._next_oid

    def get_book(self, cur_a: int, cur_b: int) -> tuple[OrderBook, bool]:
        """Get the book for a pair. Returns (book, is_inverted).

        Convention: book (a, b) quotes price of b in units of a.
        If asking for (b, a), use the inverted view.
        """
        if cur_a < cur_b:
            return self.books[(cur_a, cur_b)], False
        return self.books[(cur_b, cur_a)], True

    def submit_order(self, buyer_currency: int, seller_currency: int,
                     agent_id: int, qty: float, limit_rate: float,
                     tick: int, micro: int = 0) -> list:
        """Agent wants to buy `qty` of buyer_currency, paying in seller_currency.

        limit_rate: max units of seller_currency per unit of buyer_currency.
        """
        a, b = min(buyer_currency, seller_currency), max(buyer_currency, seller_currency)
        book = self.books[(a, b)]

        if buyer_currency < seller_currency:
            # Buying currency a, selling b -> bid on book (a, b)
            order = Order(
                order_id=self._oid(), is_bid=True,
                price=limit_rate, qty=qty,
                owner_id=agent_id, tick=tick, micro=micro
            )
        else:
            # Buying currency b, selling a -> ask on book (a, b)
            order = Order(
                order_id=self._oid(), is_bid=False,
                price=1.0 / max(limit_rate, 1e-10), qty=qty,
                owner_id=agent_id, tick=tick, micro=micro
            )
        return book.submit_limit(order)

    def update_rates(self):
        """Read last prices into the rate matrix."""
        for (a, b), book in self.books.items():
            if book.last is not None:
                self.rates[a, b] = book.last
                self.rates[b, a] = 1.0 / book.last

    def get_rate(self, from_cur: int, to_cur: int) -> float:
        if from_cur == to_cur:
            return 1.0
        return self.rates[from_cur, to_cur]

    def triangular_residual(self) -> float:
        """Measure triangular consistency across all triples. 0 = perfect."""
        residuals = []
        for a in range(N_COUNTRIES):
            for b in range(a + 1, N_COUNTRIES):
                for c in range(b + 1, N_COUNTRIES):
                    r_ab = self.rates[a, b]
                    r_bc = self.rates[b, c]
                    r_ac = self.rates[a, c]
                    if r_ab > 0 and r_bc > 0 and r_ac > 0:
                        implied = r_ab * r_bc
                        residuals.append(abs(implied - r_ac) / r_ac)
        return np.mean(residuals) if residuals else 0.0

    def rate_vector(self) -> np.ndarray:
        """Flat vector of all 10 pair rates for the tape."""
        out = np.ones(10)
        for i, (a, b) in enumerate(self.pairs):
            out[i] = self.rates[a, b]
        return out

    def end_tick(self, tick: int):
        self.update_rates()
        for book in self.books.values():
            book.end_tick(tick)
