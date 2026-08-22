"""Distance matrix and haulage requirements.

Marisol is geographically central (lowest average distance).
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Country, Good, N_COUNTRIES, N_GOODS
from mercator.config import GOOD_SPECS

# Symmetric distance matrix — Marisol has lowest row mean
DISTANCE = np.array([
    #  FER   VER   PET   KAI   MAR
    [0.0,  4.0,  6.0,  7.0,  3.0],   # Ferrum
    [4.0,  0.0,  5.0,  8.0,  3.5],   # Verdania
    [6.0,  5.0,  0.0,  5.0,  3.0],   # Petrarch
    [7.0,  8.0,  5.0,  0.0,  4.0],   # Kaigo
    [3.0,  3.5,  3.0,  4.0,  0.0],   # Marisol
], dtype=np.float64)


def haulage_units(good: int, from_c: int, to_c: int) -> float:
    if from_c == to_c:
        return 0.0
    spec = GOOD_SPECS[Good(good)]
    return spec.bulk * DISTANCE[from_c, to_c]
