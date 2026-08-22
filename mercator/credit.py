"""Credit: claims, issuance, secondary market, creditor swaps.

A Claim is a promise to deliver face units at maturity_tick.
The interest rate is emergent: yield = (face/price)^(1/(T-t)) - 1.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
from mercator.ids import ClaimId, N_COUNTRIES
from mercator.book import OrderBook, Order


@dataclass
class Claim:
    claim_id: int
    issuer: int           # firm or state id
    holder: int           # current holder agent id
    face: float           # promised delivery at maturity
    denomination: int     # currency index (-1 = commodity)
    maturity_tick: int
    collateral_value: float = 0.0
    origination_tick: int = 0
    credit_class: int = 0
    defaulted: bool = False
    settled: bool = False

    def implied_yield(self, current_price: float, current_tick: int) -> float:
        dt = max(1, self.maturity_tick - current_tick)
        if current_price <= 0:
            return float("inf")
        return (self.face / current_price) ** (1.0 / dt) - 1.0

    def is_mature(self, tick: int) -> bool:
        return tick >= self.maturity_tick and not self.settled


MATURITY_BUCKETS = [1, 4, 16, 64]


class CreditMarket:
    """Manages claim issuance, secondary trading, and yield tracking."""

    def __init__(self):
        self.claims: dict[int, Claim] = {}
        self.next_claim_id = 0
        # Secondary market books: keyed by (credit_class, maturity_bucket, denomination)
        self.books: dict[tuple[int, int, int], OrderBook] = {}
        self._next_oid = 50000
        # Yield curve data: per country
        self.yields = {}  # (country, bucket) -> last yield
        # Exposure tracking
        self.exposure: dict[int, dict[int, float]] = {}  # holder -> {issuer: amount}

    def _oid(self) -> int:
        self._next_oid += 1
        return self._next_oid

    def _get_book(self, credit_class: int, maturity: int, denom: int) -> OrderBook:
        bucket = min(MATURITY_BUCKETS, key=lambda b: abs(b - maturity))
        key = (credit_class, bucket, denom)
        if key not in self.books:
            bid = 5000 + credit_class * 1000 + bucket * 100 + denom
            self.books[key] = OrderBook(book_id=bid)
        return self.books[key]

    def issue_claim(self, issuer: int, face: float, maturity_tick: int,
                    current_tick: int, denomination: int = -1,
                    collateral: float = 0.0, credit_class: int = 0) -> Claim:
        cid = self.next_claim_id
        self.next_claim_id += 1
        claim = Claim(
            claim_id=cid, issuer=issuer, holder=issuer,
            face=face, denomination=denomination,
            maturity_tick=maturity_tick, collateral_value=collateral,
            origination_tick=current_tick, credit_class=credit_class
        )
        self.claims[cid] = claim
        return claim

    def sell_claim(self, claim: Claim, ask_price: float, tick: int, micro: int = 0) -> list:
        """Issuer or holder sells a claim on the secondary market."""
        dt = max(1, claim.maturity_tick - tick)
        book = self._get_book(claim.credit_class, dt, claim.denomination)
        order = Order(
            order_id=self._oid(), is_bid=False,
            price=ask_price, qty=claim.face,
            owner_id=claim.holder, tick=tick, micro=micro
        )
        trades = book.submit_limit(order)
        for t in trades:
            old_holder = claim.holder
            claim.holder = t.bid_owner
            self._update_exposure(old_holder, claim.issuer, -t.qty)
            self._update_exposure(t.bid_owner, claim.issuer, t.qty)
        return trades

    def bid_for_claim(self, buyer_id: int, credit_class: int, maturity: int,
                      denomination: int, bid_price: float, qty: float,
                      tick: int, micro: int = 0) -> list:
        book = self._get_book(credit_class, maturity, denomination)
        order = Order(
            order_id=self._oid(), is_bid=True,
            price=bid_price, qty=qty,
            owner_id=buyer_id, tick=tick, micro=micro
        )
        return book.submit_limit(order)

    def _update_exposure(self, holder: int, issuer: int, delta: float):
        if holder not in self.exposure:
            self.exposure[holder] = {}
        exp = self.exposure[holder]
        exp[issuer] = exp.get(issuer, 0.0) + delta
        if exp[issuer] <= 0:
            del exp[issuer]

    def get_exposure(self, holder: int, issuer: int) -> float:
        return self.exposure.get(holder, {}).get(issuer, 0.0)

    def mature_claims(self, tick: int) -> list[Claim]:
        """Find all claims maturing this tick."""
        return [c for c in self.claims.values()
                if c.is_mature(tick) and not c.defaulted]

    def default_claim(self, claim: Claim, recovery_rate: float) -> float:
        """Default on a claim. Returns recovery amount."""
        claim.defaulted = True
        recovery = claim.face * recovery_rate
        return recovery

    def yield_curve(self, credit_class: int, denomination: int,
                    current_tick: int) -> dict[int, float]:
        """Extract yield by maturity bucket."""
        curve = {}
        for bucket in MATURITY_BUCKETS:
            key = (credit_class, bucket, denomination)
            book = self.books.get(key)
            if book and book.last is not None:
                price = book.last
                yld = (1.0 / max(price / 100.0, 0.01)) ** (1.0 / bucket) - 1.0
                curve[bucket] = yld
        return curve

    def end_tick(self, tick: int):
        for book in self.books.values():
            book.end_tick(tick)
