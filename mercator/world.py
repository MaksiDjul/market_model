"""World: the top-level container that owns everything."""
from __future__ import annotations
import hashlib
import numpy as np

from mercator.config import WorldConfig, COUNTRY_SPECS
from mercator.ids import Country, Good, Service, N_COUNTRIES, N_GOODS
from mercator.rng import Rng
from mercator.population import Population
from mercator.firms import FirmManager
from mercator.services import ServiceManager
from mercator.labor import LabourMarket
from mercator.barter import BarterSystem
from mercator.money import SalabilityTracker, MoneyEmergence, CurrencySystem
from mercator.credit import CreditMarket
from mercator.netting import ObligationGraph
from mercator.banks import BankingSystem
from mercator.fx import FXMarket
from mercator.states import StateManager
from mercator.settlement import SettlementEngine
from mercator.accounts import NationalAccounts
from mercator.stats import StatsCollector
from mercator.production import ProductionSystem
from mercator.matching import MatchingEngine
from mercator.tape import Tape
from mercator.book import OrderBook
from mercator.households import Household


class World:
    """The simulation universe. Owns all state."""

    def __init__(self, config: WorldConfig | None = None):
        self.config = config or WorldConfig()
        self.rng = Rng(self.config.seed)
        self.tick = 0

        # Core systems
        self.population = Population(self.config, self.rng)
        self.firms = FirmManager(self.config, self.rng)
        self.services = ServiceManager()
        self.labour = LabourMarket()
        self.production = ProductionSystem(self.config)

        # Market infrastructure
        self.matching = MatchingEngine()
        self.barter = BarterSystem()
        self.money_emergence = MoneyEmergence(self.config)
        self.salability = SalabilityTracker(self.config.max_population, self.config)
        self.currency = CurrencySystem()
        self.credit = CreditMarket()
        self.banking = BankingSystem()
        self.fx = FXMarket()

        # Institutional
        self.states = StateManager()
        self.settlement = SettlementEngine(self.config)
        self.accounts = NationalAccounts()
        self.stats = StatsCollector()

        # Recording
        self.tape = Tape(self.config.n_ticks)

        # Goods books (per country, per good) for monetary-phase trading
        self.goods_books: dict[tuple[int, int], OrderBook] = {}
        for c in range(N_COUNTRIES):
            for g in range(N_GOODS):
                bid = 4000 + c * N_GOODS + g
                self.goods_books[(c, g)] = OrderBook(book_id=bid)

        # Households
        self.households: list[Household] = []
        self._init_households()

        # Netting graph (rebuilt each tick)
        self.netting = ObligationGraph()

        # Resource tracking
        self.ore_deposits = self.production.ore_deposits
        self.fuel_reserves = self.production.fuel_reserves

    def _init_households(self):
        """Form initial households from the population."""
        hh_rng = self.rng.stream("households.init")
        hh_id = 0
        for c in Country:
            spec = COUNTRY_SPECS[c]
            pop_mask = self.population.country_mask(c)
            indices = np.where(pop_mask)[0]
            # Group into households of 2-5
            hh_rng.shuffle(list(indices))
            idx_list = list(indices)
            i = 0
            while i < len(idx_list):
                size = min(hh_rng.randint(2, 5), len(idx_list) - i)
                if size < 1:
                    break
                members = idx_list[i:i + size]
                tp = float(np.mean(self.population.time_preference[members]))
                hh = Household(hh_id, c, members, spec.subsistence_grain,
                               spec.ces_elasticity, tp)
                # Give household initial grain
                hh.goods[Good.GRAIN] = spec.initial_grain * len(members)
                for m in members:
                    self.population.household_id[m] = hh_id
                self.households.append(hh)
                hh_id += 1
                i += size

    def snapshot_hash(self) -> str:
        """Hashable digest of the entire world state for parity testing."""
        h = hashlib.sha256()
        h.update(self.tick.to_bytes(4, "little"))
        h.update(self.population.alive[:self.population.count].tobytes())
        h.update(self.population.age[:self.population.count].tobytes())
        h.update(self.production.inventories.tobytes())
        h.update(self.production.ore_deposits.tobytes())
        h.update(self.production.fuel_reserves.tobytes())
        h.update(self.production.capital.tobytes())
        return h.hexdigest()
