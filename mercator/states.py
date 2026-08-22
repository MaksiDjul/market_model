"""States: taxation, spending, tariffs, sovereign debt.

Each state taxes, spends on public goods (Training, Haulage),
sets tariffs, and issues sovereign claims. Petrarch owns fuel directly.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Country, Good, Service, N_GOODS, N_COUNTRIES
from mercator.config import COUNTRY_SPECS


class State:
    """One national government."""

    def __init__(self, country: int):
        self.country = country
        spec = COUNTRY_SPECS[Country(country)]
        self.tax_rate = spec.tax_rate
        self.tariff_rate = spec.tariff_rate
        self.training_share = spec.public_training_share
        self.haulage_share = spec.public_haulage_share
        self.owns_fuel = spec.state_owns_fuel

        self.treasury_goods = np.zeros(N_GOODS, dtype=np.float64)
        self.treasury_currency = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.revenue_last = 0.0
        self.spending_last = 0.0
        self.debt_outstanding = 0.0
        self.foreign_assets = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.credit_class = 0

    def collect_tax(self, gdp_estimate: float) -> float:
        revenue = gdp_estimate * self.tax_rate
        self.revenue_last = revenue
        return revenue

    def collect_tariff(self, import_value: float) -> float:
        tariff = import_value * self.tariff_rate
        self.revenue_last += tariff
        return tariff

    def budget_allocation(self) -> dict[str, float]:
        budget = self.revenue_last
        return {
            "training": budget * self.training_share,
            "haulage": budget * self.haulage_share,
            "other": budget * (1.0 - self.training_share - self.haulage_share),
        }

    @property
    def fiscal_balance(self) -> float:
        return self.revenue_last - self.spending_last

    @property
    def debt_to_gdp(self) -> float:
        if self.revenue_last <= 0:
            return 0.0
        gdp_est = self.revenue_last / max(self.tax_rate, 0.01)
        return self.debt_outstanding / max(gdp_est, 1.0)


class StateManager:
    """All five states."""

    def __init__(self):
        self.states: dict[int, State] = {}
        for c in Country:
            self.states[c] = State(c)

    def get(self, country: int) -> State:
        return self.states[country]
