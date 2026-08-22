"""Firms: production planning, pricing, investment, entry/exit.

Firms learn adaptive markups from fill rates. Investment compares
expected marginal return to the market discount rate. Bankrupt firms
liquidate into the market.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Good, Service, N_GOODS
from mercator.config import GOOD_SPECS, WorldConfig


class Firm:
    """A single production firm."""

    def __init__(self, firm_id: int, country: int, sector: int,
                 initial_capital: float, config: WorldConfig):
        self.firm_id = firm_id
        self.country = country
        self.sector = sector  # Good or Service index
        self.is_service = sector >= N_GOODS
        self.alive = True

        self.capital = initial_capital  # installed Parts
        self.inventory = np.zeros(N_GOODS, dtype=np.float64)
        self.cash_goods = np.zeros(N_GOODS, dtype=np.float64)
        self.cash_currency = np.zeros(5, dtype=np.float64)
        self.workers: list[int] = []
        self.worker_hours = 0.0

        # Learned behaviour
        self.markup = 0.1
        self.fill_rate_ewma = 0.5
        self.output_last = 0.0
        self.revenue_last = 0.0
        self.cost_last = 0.0

        # Debt
        self.debt_outstanding = 0.0
        self.credit_class = 0  # 0=unrated, higher=worse

        self._config = config

    @property
    def capacity(self) -> float:
        if self.is_service:
            return max(1.0, self.capital * 10.0)
        return max(1.0, self.capital * 8.0)

    def plan_output(self, real_cost: float, demand_estimate: float) -> float:
        target = min(demand_estimate * 1.1, self.capacity)
        return max(0.0, target)

    def reservation_ask(self, real_cost: float) -> float:
        """The ratio at which the firm is willing to sell: real cost * (1 + markup)."""
        return real_cost * (1.0 + self.markup)

    def update_markup(self, fill_rate: float):
        alpha = self._config.markup_adapt_rate
        self.fill_rate_ewma = (1 - alpha) * self.fill_rate_ewma + alpha * fill_rate
        if self.fill_rate_ewma > 0.7:
            self.markup = min(2.0, self.markup * 1.02)
        elif self.fill_rate_ewma < 0.3:
            self.markup = max(0.01, self.markup * 0.97)

    def produce(self, inputs_available: np.ndarray, labour_hours: float,
                skill_avg: float) -> float:
        """Consume inputs and produce output. Returns quantity produced."""
        if self.is_service:
            return self._produce_service(labour_hours, skill_avg)
        return self._produce_good(inputs_available, labour_hours, skill_avg)

    def _produce_good(self, inputs: np.ndarray, labour: float, skill: float) -> float:
        spec = GOOD_SPECS[Good(self.sector)]
        if spec.needs_skill > 0 and skill < spec.needs_skill * 0.5:
            return 0.0

        max_from_labour = labour / max(spec.labour_hours, 0.1)
        max_from_capital = self.capacity
        max_output = min(max_from_labour, max_from_capital)

        for input_good, coeff in spec.input_coeffs.items():
            if coeff > 0:
                available = inputs[input_good]
                max_from_input = available / coeff
                max_output = min(max_output, max_from_input)

        if spec.parts_wear > 0:
            max_from_parts = self.capital / spec.parts_wear
            max_output = min(max_output, max_from_parts)

        qty = max(0.0, max_output)

        # Consume inputs
        for input_good, coeff in spec.input_coeffs.items():
            inputs[input_good] -= qty * coeff
        if spec.parts_wear > 0:
            self.capital -= qty * spec.parts_wear
            self.capital = max(0.0, self.capital)

        self.inventory[self.sector] += qty
        self.output_last = qty
        return qty

    def _produce_service(self, labour: float, skill: float) -> float:
        from mercator.config import SERVICE_SPECS, Service as SvcEnum
        svc_idx = self.sector - N_GOODS
        spec = SERVICE_SPECS[SvcEnum(svc_idx)]
        if skill < spec.needs_skill * 0.5:
            return 0.0
        max_from_labour = labour / max(spec.labour_hours, 0.1)
        qty = min(max_from_labour, self.capacity)
        self.output_last = max(0.0, qty)
        return self.output_last

    def tick_depreciation(self, has_maintenance: bool, config: WorldConfig):
        rate = config.base_capital_decay
        if not has_maintenance:
            rate *= config.maintenance_decay_mult
        self.capital *= (1.0 - rate)
        self.capital = max(0.0, self.capital)

    def is_bankrupt(self) -> bool:
        if not self.alive:
            return True
        total_assets = (np.sum(self.inventory) + np.sum(self.cash_goods) +
                        np.sum(self.cash_currency) + self.capital)
        return total_assets < self.debt_outstanding * 0.1 and self.debt_outstanding > 0


class FirmManager:
    """Manages all firms across countries and sectors."""

    def __init__(self, config: WorldConfig, rng):
        from mercator.ids import Country, N_COUNTRIES
        from mercator.config import COUNTRY_SPECS
        self.firms: list[Firm] = []
        self.next_id = 0

        firm_rng = rng.stream("firms.init")
        for c in Country:
            spec = COUNTRY_SPECS[c]
            n_firms = spec.initial_firms_per_sector
            capital_per_firm = spec.initial_capital / (n_firms * (N_GOODS + 5))

            # Goods sectors
            for g in Good:
                gspec = GOOD_SPECS[g]
                if gspec.needs_deposit and self._has_deposit(c, g):
                    for _ in range(n_firms):
                        f = Firm(self.next_id, c, g,
                                 capital_per_firm * firm_rng.uniform_range(0.5, 1.5),
                                 config)
                        f.markup = firm_rng.uniform_range(0.05, 0.2)
                        self.firms.append(f)
                        self.next_id += 1
                elif not gspec.needs_deposit:
                    for _ in range(n_firms):
                        f = Firm(self.next_id, c, g,
                                 capital_per_firm * firm_rng.uniform_range(0.5, 1.5),
                                 config)
                        f.markup = firm_rng.uniform_range(0.05, 0.2)
                        self.firms.append(f)
                        self.next_id += 1

            # Service sectors
            for s_idx in range(5):
                for _ in range(max(1, n_firms - 1)):
                    f = Firm(self.next_id, c, N_GOODS + s_idx,
                             capital_per_firm * firm_rng.uniform_range(0.3, 1.0),
                             config)
                    f.markup = firm_rng.uniform_range(0.05, 0.3)
                    self.firms.append(f)
                    self.next_id += 1

    def _has_deposit(self, country: int, good: int) -> bool:
        from mercator.config import COUNTRY_SPECS
        from mercator.ids import Country
        spec = COUNTRY_SPECS[Country(country)]
        if good == Good.ORE:
            return spec.ore_deposit > 100
        if good == Good.FUEL:
            return spec.fuel_reserve > 100
        return True

    def firms_in(self, country: int, sector: int | None = None) -> list[Firm]:
        if sector is not None:
            return [f for f in self.firms if f.country == country
                    and f.sector == sector and f.alive]
        return [f for f in self.firms if f.country == country and f.alive]

    def all_alive(self) -> list[Firm]:
        return [f for f in self.firms if f.alive]

    def add_firm(self, country: int, sector: int, capital: float,
                 config: WorldConfig) -> Firm:
        f = Firm(self.next_id, country, sector, capital, config)
        self.firms.append(f)
        self.next_id += 1
        return f
