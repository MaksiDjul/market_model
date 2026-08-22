"""Production: input consumption, output creation, capacity, yields."""
from __future__ import annotations
import numpy as np
from mercator.ids import Country, Good, N_COUNTRIES, N_GOODS
from mercator.config import GOOD_SPECS, COUNTRY_SPECS, WorldConfig


class ProductionSystem:
    """Manages physical production across all countries."""

    def __init__(self, config: WorldConfig):
        self.config = config
        self.ore_deposits = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.fuel_reserves = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.ore_initial = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.fuel_initial = np.zeros(N_COUNTRIES, dtype=np.float64)

        for c in Country:
            spec = COUNTRY_SPECS[c]
            self.ore_deposits[c] = spec.ore_deposit
            self.fuel_reserves[c] = spec.fuel_reserve
            self.ore_initial[c] = spec.ore_deposit
            self.fuel_initial[c] = spec.fuel_reserve

        self.output = np.zeros((N_COUNTRIES, N_GOODS), dtype=np.float64)
        self.inventories = np.zeros((N_COUNTRIES, N_GOODS), dtype=np.float64)
        self.capital = np.zeros(N_COUNTRIES, dtype=np.float64)

        for c in Country:
            spec = COUNTRY_SPECS[c]
            self.inventories[c, Good.GRAIN] = spec.initial_grain * spec.population * 2
            self.inventories[c, Good.FUEL] = min(spec.fuel_reserve * 0.05, 500.0)
            self.inventories[c, Good.ORE] = min(spec.ore_deposit * 0.02, 200.0)
            self.inventories[c, Good.METAL] = spec.initial_capital * 0.5
            self.inventories[c, Good.PARTS] = spec.initial_capital * 0.2

    def depletion_penalty(self) -> np.ndarray:
        penalty = np.zeros((N_COUNTRIES, N_GOODS), dtype=np.float64)
        for c in Country:
            if self.ore_initial[c] > 0:
                frac_left = self.ore_deposits[c] / self.ore_initial[c]
                penalty[c, Good.ORE] = 2.0 * (1.0 - frac_left) ** 2
            if self.fuel_initial[c] > 0:
                frac_left = self.fuel_reserves[c] / self.fuel_initial[c]
                penalty[c, Good.FUEL] = 1.5 * (1.0 - frac_left) ** 2
        return penalty

    def tech_multipliers(self) -> np.ndarray:
        tech = np.ones((N_COUNTRIES, N_GOODS), dtype=np.float64)
        for c in Country:
            spec = COUNTRY_SPECS[c]
            tech[c, Good.GRAIN] = 1.0 / max(spec.land_fertility, 0.1)
        return tech

    def apply_decay(self):
        for g in Good:
            rate = GOOD_SPECS[g].decay_rate
            if rate > 0:
                self.inventories[:, g] *= (1.0 - rate)

    def tick_production(self, firms, population, rng, tick: int):
        """Run production in dependency order: extractive first, then downstream."""
        self.output[:] = 0
        prod_rng = rng.stream(f"production.{tick}")

        # Phase 1: Extractive (Fuel, Ore) — these add to inventory from deposits
        # Phase 2: Primary processing (Metal, Grain) — consume Ore/Fuel
        # Phase 3: Manufacturing (Parts) — consume Metal
        phases = [
            [Good.FUEL, Good.ORE],
            [Good.GRAIN, Good.METAL],
            [Good.PARTS],
        ]

        for phase_goods in phases:
            # Collect firms per country per good in this phase
            for c in range(N_COUNTRIES):
                for g in phase_goods:
                    phase_firms = [f for f in firms.all_alive()
                                   if f.country == c and f.sector == g and not f.is_service]
                    if not phase_firms:
                        continue
                    self._produce_sector(phase_firms, c, g, population, prod_rng)

        # Update aggregate capital
        self.capital[:] = 0
        for firm in firms.all_alive():
            if not firm.is_service:
                self.capital[firm.country] += firm.capital

    def _produce_sector(self, firms: list, country: int, good: int,
                        population, rng):
        """Produce for all firms in one sector, sharing inputs fairly."""
        spec = GOOD_SPECS[Good(good)]
        n_firms = len(firms)

        # Calculate each firm's potential output (ignoring shared-input competition)
        potentials = []
        for firm in firms:
            labour = firm.worker_hours
            if labour <= 0:
                potentials.append(0.0)
                continue

            skill = 0.5
            if firm.workers:
                n = population.count
                valid = [w for w in firm.workers if w < n and population.alive[w]]
                if valid:
                    skill = float(np.mean(population.skill[valid]))

            if spec.needs_skill > 0 and skill < spec.needs_skill * 0.5:
                potentials.append(0.0)
                continue

            pot = labour / max(spec.labour_hours, 0.1)
            pot = min(pot, firm.capacity)
            if spec.parts_wear > 0:
                pot = min(pot, firm.capital / spec.parts_wear)
            if good == Good.ORE:
                pot = min(pot, self.ore_deposits[country])
            elif good == Good.FUEL:
                pot = min(pot, self.fuel_reserves[country])
            potentials.append(max(0.0, pot))

        total_potential = sum(potentials)
        if total_potential <= 0:
            for firm in firms:
                firm.output_last = 0
            return

        # Now constrain by shared inputs: each firm gets a fair share
        for ig, coeff in spec.input_coeffs.items():
            if coeff > 0:
                available = self.inventories[country, ig]
                max_total = available / coeff
                if total_potential > max_total:
                    scale = max_total / total_potential
                    potentials = [p * scale for p in potentials]
                    total_potential = sum(potentials)

        # Execute production
        for firm, qty in zip(firms, potentials):
            if qty <= 0:
                firm.output_last = 0
                continue

            shock = rng.uniform_range(0.92, 1.08)
            qty = max(0.0, qty * shock)

            # Consume inputs
            for ig, coeff in spec.input_coeffs.items():
                consumed = qty * coeff
                self.inventories[country, ig] -= consumed
                self.inventories[country, ig] = max(0.0, self.inventories[country, ig])

            if spec.parts_wear > 0:
                firm.capital -= qty * spec.parts_wear
                firm.capital = max(0.0, firm.capital)

            if good == Good.ORE:
                self.ore_deposits[country] = max(0.0, self.ore_deposits[country] - qty)
            elif good == Good.FUEL:
                self.fuel_reserves[country] = max(0.0, self.fuel_reserves[country] - qty)

            self.inventories[country, good] += qty
            self.output[country, good] += qty
            firm.output_last = qty

    def reset_tick(self):
        self.output[:] = 0
