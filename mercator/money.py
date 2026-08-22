"""Money emergence: salability tracking, indirect exchange, detection.

Money is not declared — it wins a liquidity race. This module tracks
the race and detects the tipping point.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Good, N_GOODS, N_COUNTRIES
from mercator.config import GOOD_SPECS, WorldConfig


class SalabilityTracker:
    """Per-agent salability estimates for each commodity."""

    def __init__(self, n_agents: int, config: WorldConfig):
        self.estimates = np.full((n_agents, N_GOODS), 0.2, dtype=np.float64)
        self.config = config

        # Structural priors from good properties
        for g in Good:
            spec = GOOD_SPECS[g]
            # Durability bonus
            durability = 1.0 - spec.decay_rate
            # Divisibility bonus
            div = 1.0 if spec.divisible else 0.5
            # Low bulk bonus (cheaper to carry)
            portability = 1.0 / (1.0 + spec.bulk)
            base = 0.1 * durability + 0.05 * div + 0.05 * portability
            self.estimates[:, g] = base

    def update(self, agent_id: int, good: int, fill_prob: float,
               spread: float, carry_cost: float):
        alpha = self.config.salability_ewma
        w1, w2, w3, w4 = 0.4, 0.25, 0.25, 0.10
        spec = GOOD_SPECS[Good(good)]
        divisibility = 1.0 if spec.divisible else 0.5
        new_val = (w1 * fill_prob +
                   w2 * (1.0 - min(1.0, spread)) +
                   w3 * (1.0 - carry_cost) +
                   w4 * divisibility)
        self.estimates[agent_id, good] = ((1 - alpha) * self.estimates[agent_id, good] +
                                           alpha * new_val)

    def update_from_tape(self, good: int, fill_prob: float, spread: float):
        """Batch update all agents from public tape data."""
        alpha = self.config.salability_ewma * 0.5  # weaker for public info
        w1, w2 = 0.5, 0.5
        public_signal = w1 * fill_prob + w2 * (1.0 - min(1.0, spread))
        self.estimates[:, good] = ((1 - alpha) * self.estimates[:, good] +
                                    alpha * public_signal)

    def should_accept_indirect(self, agent_id: int, offered_good: int,
                                desired_good: int, search_cost: float,
                                discount: float) -> bool:
        """Should agent accept offered_good for resale toward desired_good?"""
        s = self.estimates[agent_id, offered_good]
        expected_resale = s * discount
        return expected_resale > search_cost


class MoneyEmergence:
    """Detects when a commodity becomes money."""

    def __init__(self, config: WorldConfig):
        self.config = config
        self.money_good: int | None = None
        self.money_tick: int | None = None
        self.above_threshold = np.zeros(N_GOODS, dtype=np.int32)
        self.history: list[np.ndarray] = []
        self.per_country_money: np.ndarray = np.full(N_COUNTRIES, -1, dtype=np.int32)

    def update(self, tick: int, money_shares: np.ndarray) -> str | None:
        """Check if money has emerged. Returns event string or None."""
        self.history.append(money_shares.copy())

        if self.money_good is not None:
            return None

        for g in range(N_GOODS):
            if money_shares[g] >= self.config.money_tip_threshold:
                self.above_threshold[g] += 1
            else:
                self.above_threshold[g] = max(0, self.above_threshold[g] - 1)

            if self.above_threshold[g] >= self.config.money_tip_sustain:
                self.money_good = g
                self.money_tick = tick
                return f"MONEY_EMERGED: {GOOD_SPECS[Good(g)].name} at tick {tick}"
        return None

    @property
    def has_money(self) -> bool:
        return self.money_good is not None


class CurrencySystem:
    """Tracks currencies once they emerge from warehouse receipts."""

    def __init__(self):
        self.currencies_active = np.zeros(N_COUNTRIES, dtype=np.bool_)
        self.currency_names = [""] * N_COUNTRIES
        self.currency_birth_tick = np.full(N_COUNTRIES, -1, dtype=np.int32)
        self.supply = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.convertible = np.ones(N_COUNTRIES, dtype=np.bool_)

    def birth_currency(self, country: int, name: str, tick: int,
                       initial_supply: float):
        self.currencies_active[country] = True
        self.currency_names[country] = name
        self.currency_birth_tick[country] = tick
        self.supply[country] = initial_supply

    def n_active(self) -> int:
        return int(np.sum(self.currencies_active))

    def suspend_convertibility(self, country: int):
        self.convertible[country] = False
