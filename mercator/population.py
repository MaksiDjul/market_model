"""Population: structure-of-arrays for individuals + demography.

All individual data is stored in flat numpy arrays for performance.
A free-list allows reuse of slots from dead individuals.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Country, N_COUNTRIES, N_GOODS
from mercator.config import COUNTRY_SPECS, WorldConfig
from mercator.rng import Rng


class Population:
    """SoA storage for all individuals in the simulation."""

    def __init__(self, config: WorldConfig, rng: Rng):
        cap = config.max_population
        self.capacity = cap
        self.count = 0

        self.country = np.full(cap, -1, dtype=np.int32)
        self.age = np.zeros(cap, dtype=np.float32)
        self.sex = np.zeros(cap, dtype=np.int8)  # 0=F, 1=M
        self.skill = np.zeros(cap, dtype=np.float32)
        self.health = np.ones(cap, dtype=np.float32)
        self.hours_available = np.zeros(cap, dtype=np.float32)
        self.employer_id = np.full(cap, -1, dtype=np.int32)
        self.household_id = np.full(cap, -1, dtype=np.int32)
        self.time_preference = np.zeros(cap, dtype=np.float32)
        self.risk_tolerance = np.zeros(cap, dtype=np.float32)
        self.wealth_goods = np.zeros((cap, N_GOODS), dtype=np.float64)
        self.wealth_currency = np.zeros((cap, N_COUNTRIES), dtype=np.float64)
        self.alive = np.zeros(cap, dtype=np.bool_)
        self.cumulative_nutrition = np.zeros(cap, dtype=np.float32)

        self._free_list: list[int] = []

        self._initialize(config, rng)

    def _initialize(self, config: WorldConfig, rng: Rng):
        pop_rng = rng.stream("population.init")
        idx = 0
        for c in Country:
            spec = COUNTRY_SPECS[c]
            for _ in range(spec.population):
                if idx >= self.capacity:
                    break
                self.alive[idx] = True
                self.country[idx] = c
                self.sex[idx] = 1 if pop_rng.uniform() < 0.5 else 0
                self.age[idx] = pop_rng.uniform_range(0, 65)
                self.skill[idx] = max(0.01, min(1.0,
                    pop_rng.lognormal(spec.skill_mu, spec.skill_sigma)))
                self.health[idx] = min(1.0, pop_rng.uniform_range(0.6, 1.0))
                self.time_preference[idx] = pop_rng.beta(
                    spec.time_preference_alpha, spec.time_preference_beta)
                self.risk_tolerance[idx] = pop_rng.uniform_range(0.2, 0.8)
                self.hours_available[idx] = 40.0 if self.age[idx] >= 15 else 0.0
                self.cumulative_nutrition[idx] = 10.0
                # Initial endowments
                self.wealth_goods[idx, 0] = spec.initial_grain
                idx += 1
            self.count = idx

    def add_person(self, country: int, age: float, sex: int, skill: float,
                   health: float, tp: float, rt: float) -> int:
        if self._free_list:
            idx = self._free_list.pop()
        elif self.count < self.capacity:
            idx = self.count
            self.count += 1
        else:
            return -1

        self.alive[idx] = True
        self.country[idx] = country
        self.age[idx] = age
        self.sex[idx] = sex
        self.skill[idx] = skill
        self.health[idx] = health
        self.time_preference[idx] = tp
        self.risk_tolerance[idx] = rt
        self.hours_available[idx] = 0.0
        self.employer_id[idx] = -1
        self.household_id[idx] = -1
        self.wealth_goods[idx] = 0.0
        self.wealth_currency[idx] = 0.0
        self.cumulative_nutrition[idx] = 10.0
        return idx

    def kill_person(self, idx: int):
        self.alive[idx] = False
        self.employer_id[idx] = -1
        self.household_id[idx] = -1
        self._free_list.append(idx)

    def country_mask(self, c: int) -> np.ndarray:
        return (self.country[:self.count] == c) & self.alive[:self.count]

    def country_population(self, c: int) -> int:
        return int(np.sum(self.country_mask(c)))

    def total_alive(self) -> int:
        return int(np.sum(self.alive[:self.count]))

    def working_age_mask(self) -> np.ndarray:
        return (self.age[:self.count] >= 15) & (self.age[:self.count] < 65) & self.alive[:self.count]

    def tick_demography(self, tick: int, rng: Rng, food_security: np.ndarray):
        """Age, births, deaths for one tick.

        food_security: (N_COUNTRIES,) fraction of subsistence met [0,1]
        """
        n = self.count
        alive = self.alive[:n]

        # Aging: 1 tick = 1 week
        self.age[:n][alive] += 1.0 / 52.0

        # Nutrition update
        for c in Country:
            mask = self.country_mask(c)
            fs = food_security[c]
            self.cumulative_nutrition[:n][mask] += fs - 0.5

        demog_rng = rng.stream(f"demog.{tick}")

        # Deaths
        death_rng = demog_rng.stream("death")
        for i in range(n):
            if not alive[i]:
                continue
            spec = COUNTRY_SPECS[Country(self.country[i])]
            age = self.age[i]
            # Gompertz-Makeham
            base = spec.death_rate_base
            age_factor = 0.0001 * np.exp(0.05 * max(0, age - 40))
            nutrition_factor = max(0, 1.0 - self.cumulative_nutrition[i] / 5.0)
            hazard = base + age_factor + 0.002 * nutrition_factor
            if death_rng.uniform() < hazard:
                self.kill_person(i)

        # Births
        birth_rng = demog_rng.stream("birth")
        new_births: list[tuple] = []
        for i in range(n):
            if not self.alive[i]:
                continue
            if self.sex[i] != 0:  # only females give birth
                continue
            if self.age[i] < 16 or self.age[i] > 45:
                continue
            c = self.country[i]
            spec = COUNTRY_SPECS[Country(c)]
            fs = food_security[c]
            hazard = spec.birth_rate_base * fs * self.health[i]
            if birth_rng.uniform() < hazard:
                baby_sex = 1 if birth_rng.uniform() < 0.5 else 0
                baby_skill = max(0.01, min(1.0,
                    self.skill[i] * birth_rng.uniform_range(0.7, 1.3)))
                new_births.append((c, 0.0, baby_sex, baby_skill * 0.3, 1.0,
                    birth_rng.beta(spec.time_preference_alpha, spec.time_preference_beta),
                    birth_rng.uniform_range(0.2, 0.8)))

        for args in new_births:
            self.add_person(*args)

        # Refresh n after births
        n = self.count

        # Skill decay for idle workers
        working = self.working_age_mask()
        unemployed = working & (self.employer_id[:n] == -1)
        self.skill[:n][unemployed] *= 0.999

        # Update hours
        wa = self.working_age_mask()
        self.hours_available[:n] = 0.0
        self.hours_available[:n][wa] = 40.0 * self.health[:n][wa]
