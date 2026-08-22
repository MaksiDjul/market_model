"""Deterministic PCG64 RNG with named streams.

Every random draw in the simulation comes from this module.
Reimplements PCG64 in explicit 64-bit Python arithmetic so the
C++ port can match bit-for-bit.
"""
from __future__ import annotations

MASK64 = (1 << 64) - 1
MASK32 = (1 << 32) - 1
PCG_MULT = 6364136223846793005
PCG_INC_BASE = 1442695040888963407
import math

def _splitmix64(x: int) -> int:
    x = (x + 0x9E3779B97F4A7C15) & MASK64
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & MASK64
    return x ^ (x >> 31)

def _fnv1a(name: str) -> int:
    h = 0xCBF29CE484222325
    for b in name.encode("utf-8"):
        h ^= b
        h = (h * 0x100000001B3) & MASK64
    return h

class Rng:
    __slots__ = ("_state", "_inc")

    def __init__(self, seed: int, seq: int = 0):
        self._inc = ((seq << 1) | 1) & MASK64
        self._state = 0
        self._advance()
        self._state = (self._state + seed) & MASK64
        self._advance()

    def _advance(self) -> int:
        old = self._state
        self._state = (old * PCG_MULT + self._inc) & MASK64
        xorshifted = (((old >> 18) ^ old) >> 27) & MASK32
        rot = (old >> 59) & 31
        return ((xorshifted >> rot) | (xorshifted << (32 - rot))) & MASK32

    def next_u32(self) -> int:
        return self._advance()

    def next_u64(self) -> int:
        hi = self._advance()
        lo = self._advance()
        return (hi << 32) | lo

    def uniform(self) -> float:
        return (self.next_u64() >> 11) * (1.0 / (1 << 53))

    def uniform_range(self, lo: float, hi: float) -> float:
        return lo + (hi - lo) * self.uniform()

    def randint(self, lo: int, hi: int) -> int:
        span = hi - lo + 1
        return lo + (self.next_u64() % span)

    def normal(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        u1 = self.uniform()
        u2 = self.uniform()
        while u1 == 0.0:
            u1 = self.uniform()
        z = math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)
        return mu + sigma * z

    def exponential(self, lam: float = 1.0) -> float:
        u = self.uniform()
        while u == 0.0:
            u = self.uniform()
        return -math.log(u) / lam

    def poisson(self, lam: float) -> int:
        if lam < 30:
            L = math.exp(-lam)
            k = 0
            p = 1.0
            while True:
                k += 1
                p *= self.uniform()
                if p <= L:
                    return k - 1
        else:
            return max(0, int(self.normal(lam, math.sqrt(lam)) + 0.5))

    def choice_weighted(self, weights: list[float]) -> int:
        total = sum(weights)
        r = self.uniform() * total
        cumul = 0.0
        for i, w in enumerate(weights):
            cumul += w
            if r <= cumul:
                return i
        return len(weights) - 1

    def shuffle(self, arr: list) -> None:
        for i in range(len(arr) - 1, 0, -1):
            j = self.next_u64() % (i + 1)
            arr[i], arr[j] = arr[j], arr[i]

    def beta(self, a: float, b: float) -> float:
        x = self._gamma_variate(a)
        y = self._gamma_variate(b)
        return x / (x + y) if (x + y) > 0 else 0.5

    def _gamma_variate(self, shape: float) -> float:
        if shape < 1.0:
            return self._gamma_variate(shape + 1.0) * (self.uniform() ** (1.0 / shape))
        d = shape - 1.0 / 3.0
        c = 1.0 / math.sqrt(9.0 * d)
        while True:
            x = self.normal()
            v = (1.0 + c * x) ** 3
            if v <= 0:
                continue
            u = self.uniform()
            if u < 1.0 - 0.0331 * x * x * x * x:
                return d * v
            if math.log(u) < 0.5 * x * x + d * (1.0 - v + math.log(v)):
                return d * v

    def lognormal(self, mu: float = 0.0, sigma: float = 1.0) -> float:
        return math.exp(self.normal(mu, sigma))

    def stream(self, name: str) -> "Rng":
        h = _fnv1a(name)
        seed = _splitmix64(self._state ^ h)
        seq = _splitmix64(seed)
        return Rng(seed & MASK64, seq & MASK64)

    def get_state(self) -> tuple[int, int]:
        return (self._state, self._inc)

    @classmethod
    def from_state(cls, state: int, inc: int) -> "Rng":
        r = object.__new__(cls)
        r._state = state
        r._inc = inc
        return r
