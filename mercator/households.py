"""Households: consumption, savings, labour supply.

Stone-Geary utility with a Grain subsistence floor, nested CES
over remaining goods. MRS diverges as basket approaches subsistence.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Good, N_GOODS


def stone_geary_utility(basket: np.ndarray, subsistence: float,
                        elasticity: float) -> float:
    """Stone-Geary + CES utility.

    U = (grain - subsistence)^a * CES(other goods)^(1-a)
    where CES = (sum x_i^rho)^(1/rho), rho = (sigma-1)/sigma
    """
    grain = basket[Good.GRAIN]
    surplus_grain = max(1e-10, grain - subsistence)
    rho = (elasticity - 1.0) / elasticity if elasticity != 1.0 else 0.0

    if abs(rho) < 1e-6:
        # Cobb-Douglas limit
        log_ces = 0.0
        count = 0
        for g in range(N_GOODS):
            val = basket[g] if g != Good.GRAIN else surplus_grain
            if val > 1e-10:
                log_ces += np.log(val)
                count += 1
        return np.exp(log_ces / max(count, 1))

    ces_sum = 0.0
    for g in range(N_GOODS):
        val = basket[g] if g != Good.GRAIN else surplus_grain
        if val > 1e-10:
            ces_sum += val ** rho
    if ces_sum <= 0:
        return 0.0
    return ces_sum ** (1.0 / rho)


def marginal_utility(basket: np.ndarray, good: int, subsistence: float,
                     elasticity: float, eps: float = 1e-6) -> float:
    """Numerical marginal utility dU/dx_i."""
    b0 = basket.copy()
    b1 = basket.copy()
    b1[good] += eps
    u0 = stone_geary_utility(b0, subsistence, elasticity)
    u1 = stone_geary_utility(b1, subsistence, elasticity)
    return (u1 - u0) / eps


def mrs(basket: np.ndarray, good_i: int, good_j: int,
        subsistence: float, elasticity: float) -> float:
    """Marginal rate of substitution: how much of j willing to give up for one i.

    MRS_ij = MU_i / MU_j
    """
    mu_i = marginal_utility(basket, good_i, subsistence, elasticity)
    mu_j = marginal_utility(basket, good_j, subsistence, elasticity)
    if mu_j < 1e-15:
        return 1e12
    return mu_i / mu_j


class Household:
    """A household pools individuals and makes consumption/savings decisions."""

    def __init__(self, hh_id: int, country: int, member_ids: list[int],
                 subsistence: float, elasticity: float, time_pref: float):
        self.hh_id = hh_id
        self.country = country
        self.member_ids = list(member_ids)
        self.subsistence = subsistence
        self.elasticity = elasticity
        self.time_pref = time_pref
        self.savings_rate = 1.0 - time_pref
        self.goods = np.zeros(N_GOODS, dtype=np.float64)
        self.currency = np.zeros(5, dtype=np.float64)

    def desired_basket(self, budget_goods: np.ndarray) -> np.ndarray:
        """Given total goods available, decide consumption vs savings."""
        n_members = max(len(self.member_ids), 1)
        consume = budget_goods * (1.0 - self.savings_rate)
        # Ensure subsistence grain first
        min_grain = self.subsistence * n_members
        consume[Good.GRAIN] = max(consume[Good.GRAIN], min(min_grain, budget_goods[Good.GRAIN]))
        return consume

    def labour_supply(self, pop_hours: np.ndarray) -> float:
        """Total labour hours this household supplies."""
        return float(np.sum(pop_hours[self.member_ids]))

    def reservation_ratios(self, basket: np.ndarray) -> dict[tuple[int, int], float]:
        """For each pair (i, j), the ratio of j willing to give for 1 unit of i."""
        ratios = {}
        for i in range(N_GOODS):
            for j in range(N_GOODS):
                if i == j:
                    continue
                ratios[(i, j)] = mrs(basket, i, j, self.subsistence, self.elasticity)
        return ratios
