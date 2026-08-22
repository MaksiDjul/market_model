"""Statistics: CPI, Gini, velocity, terms of trade, HHI, etc.

Every dashboard panel gets its data from this module.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Country, Good, N_COUNTRIES, N_GOODS


def gini_coefficient(values: np.ndarray) -> float:
    """Compute Gini coefficient from an array of values."""
    if len(values) < 2:
        return 0.0
    sorted_vals = np.sort(values)
    n = len(sorted_vals)
    total = np.sum(sorted_vals)
    if total <= 0:
        return 0.0
    cumsum = np.cumsum(sorted_vals)
    return (2.0 * np.sum((np.arange(1, n + 1) * sorted_vals)) / (n * total) -
            (n + 1.0) / n)


def lorenz_curve(values: np.ndarray, n_points: int = 20) -> tuple[np.ndarray, np.ndarray]:
    """Compute Lorenz curve points."""
    sorted_vals = np.sort(values)
    n = len(sorted_vals)
    if n == 0:
        return np.array([0.0, 1.0]), np.array([0.0, 1.0])
    cumsum = np.cumsum(sorted_vals)
    total = cumsum[-1]
    if total <= 0:
        return np.linspace(0, 1, n_points), np.linspace(0, 1, n_points)
    indices = np.linspace(0, n - 1, n_points).astype(int)
    x = indices / (n - 1)
    y = cumsum[indices] / total
    return x, y


def hhi(shares: np.ndarray) -> float:
    """Herfindahl-Hirschman Index of concentration."""
    total = np.sum(shares)
    if total <= 0:
        return 0.0
    normalized = shares / total
    return float(np.sum(normalized ** 2))


def money_velocity(gdp: float, money_supply: float) -> float:
    """V = GDP / M."""
    if money_supply <= 0:
        return 0.0
    return gdp / money_supply


class StatsCollector:
    """Collects per-tick statistics for the tape."""

    def __init__(self):
        self.cpi = np.ones(N_COUNTRIES, dtype=np.float64)
        self.inflation = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.gini_wealth = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.unemployment = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.capacity_util = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.terms_of_trade = np.ones(N_COUNTRIES, dtype=np.float64)
        self.velocity = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.depletion_frac = np.zeros((N_COUNTRIES, 2), dtype=np.float64)  # ore, fuel

        # Price baskets for CPI (relative to base period)
        self._base_prices = np.ones(N_GOODS, dtype=np.float64)
        self._base_set = False

    def update_cpi(self, current_prices: np.ndarray):
        """Update CPI from current good prices."""
        if not self._base_set and np.any(current_prices > 0):
            self._base_prices = current_prices.copy()
            self._base_prices[self._base_prices <= 0] = 1.0
            self._base_set = True

        if self._base_set:
            valid = current_prices > 0
            if np.any(valid):
                old_cpi = self.cpi.copy()
                # Simple average price index
                ratio = np.mean(current_prices[valid] / self._base_prices[valid])
                self.cpi[:] = ratio
                self.inflation = (self.cpi - old_cpi) / np.maximum(old_cpi, 1e-10)

    def compute_gini(self, population, country: int):
        """Compute wealth Gini for a country."""
        mask = population.country_mask(country)
        if np.sum(mask) < 2:
            self.gini_wealth[country] = 0.0
            return
        wealth = np.sum(population.wealth_goods[:population.count][mask], axis=1)
        wealth += np.sum(population.wealth_currency[:population.count][mask], axis=1)
        self.gini_wealth[country] = gini_coefficient(wealth)

    def compute_unemployment(self, population, country: int):
        n = population.count
        working_age = ((population.age[:n] >= 15) & (population.age[:n] < 65) &
                       population.alive[:n] & (population.country[:n] == country))
        employed = working_age & (population.employer_id[:n] >= 0)
        total_wa = int(np.sum(working_age))
        total_emp = int(np.sum(employed))
        if total_wa > 0:
            self.unemployment[country] = 1.0 - total_emp / total_wa
        else:
            self.unemployment[country] = 0.0

    def compute_depletion(self, country: int, ore_remaining: float,
                          ore_initial: float, fuel_remaining: float,
                          fuel_initial: float):
        if ore_initial > 0:
            self.depletion_frac[country, 0] = 1.0 - ore_remaining / ore_initial
        if fuel_initial > 0:
            self.depletion_frac[country, 1] = 1.0 - fuel_remaining / fuel_initial
