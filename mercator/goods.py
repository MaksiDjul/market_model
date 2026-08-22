"""Recipe graph and the Leontief/Sraffa real-cost fixed point.

Solves x = Ax + l by Jacobi iteration to get real cost in labour-hour
units per country. The circular dependency (Parts needed to mine Ore,
Ore needed to make Parts) makes this a genuine fixed point, not a DAG walk.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Good, N_GOODS
from mercator.config import GOOD_SPECS


def build_input_matrix() -> np.ndarray:
    """Build the N_GOODS x N_GOODS input coefficient matrix A.
    A[i, j] = units of good j required per unit of good i.
    """
    A = np.zeros((N_GOODS, N_GOODS), dtype=np.float64)
    for g in Good:
        spec = GOOD_SPECS[g]
        for input_good, coeff in spec.input_coeffs.items():
            A[g, input_good] = coeff
        if spec.parts_wear > 0:
            A[g, Good.PARTS] += spec.parts_wear
    return A


def build_labour_vector() -> np.ndarray:
    """Direct labour-hours per unit of each good."""
    l = np.zeros(N_GOODS, dtype=np.float64)
    for g in Good:
        l[g] = GOOD_SPECS[g].labour_hours
    return l


def real_cost_vector(
    tech_multipliers: np.ndarray | None = None,
    depletion_penalties: np.ndarray | None = None,
    max_iter: int = 50,
    tol: float = 1e-10,
) -> np.ndarray:
    """Compute real cost in labour-hour units via Jacobi iteration.

    x = Ax + l, where A is the input coefficient matrix and l is the
    direct labour vector (possibly modified by technology and depletion).

    Returns x: real cost per unit of each good.
    Raises ValueError if spectral radius >= 1 (economy cannot reproduce).
    """
    A = build_input_matrix()
    l = build_labour_vector()

    if tech_multipliers is not None:
        l = l * tech_multipliers

    if depletion_penalties is not None:
        l = l + depletion_penalties

    x = l.copy()
    for iteration in range(max_iter):
        x_new = A @ x + l
        if np.max(np.abs(x_new - x)) < tol:
            return x_new
        x = x_new

    eigvals = np.abs(np.linalg.eigvals(A))
    if np.max(eigvals) >= 1.0:
        raise ValueError(
            f"Economy cannot reproduce: spectral radius = {np.max(eigvals):.4f}"
        )
    return x


def real_cost_per_country(
    country_tech: np.ndarray,
    country_depletion: np.ndarray,
) -> np.ndarray:
    """Compute real cost for each country.

    country_tech: (N_COUNTRIES, N_GOODS) tech multipliers
    country_depletion: (N_COUNTRIES, N_GOODS) depletion penalties
    Returns: (N_COUNTRIES, N_GOODS) real costs
    """
    from mercator.ids import N_COUNTRIES
    result = np.zeros((N_COUNTRIES, N_GOODS), dtype=np.float64)
    for c in range(N_COUNTRIES):
        result[c] = real_cost_vector(country_tech[c], country_depletion[c])
    return result
