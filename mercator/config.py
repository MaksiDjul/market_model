"""World configuration and country archetypes.

Every parameter is physical (tonnes, hours, hectares) or dimensionless
(rates, elasticities). No parameter has a price dimension.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from mercator.ids import Country, Good, Service, N_COUNTRIES, N_GOODS


@dataclass(frozen=True)
class GoodSpec:
    name: str
    decay_rate: float
    bulk: float
    divisible: bool
    input_coeffs: dict[Good, float] = field(default_factory=dict)
    labour_hours: float = 1.0
    needs_skill: float = 0.0
    needs_deposit: bool = False
    parts_wear: float = 0.0


GOOD_SPECS: dict[Good, GoodSpec] = {
    Good.GRAIN: GoodSpec(
        name="Grain", decay_rate=0.003, bulk=3.0, divisible=True,
        input_coeffs={},
        labour_hours=2.0, parts_wear=0.005,
    ),
    Good.ORE: GoodSpec(
        name="Ore", decay_rate=0.0, bulk=5.0, divisible=True,
        input_coeffs={Good.FUEL: 0.05},
        labour_hours=3.0, needs_deposit=True, parts_wear=0.01,
    ),
    Good.FUEL: GoodSpec(
        name="Fuel", decay_rate=0.005, bulk=2.0, divisible=True,
        input_coeffs={},
        labour_hours=2.5, needs_deposit=True, parts_wear=0.01,
    ),
    Good.METAL: GoodSpec(
        name="Metal", decay_rate=0.0, bulk=2.0, divisible=True,
        input_coeffs={Good.ORE: 0.6, Good.FUEL: 0.15},
        labour_hours=4.0, parts_wear=0.008, needs_skill=0.2,
    ),
    Good.PARTS: GoodSpec(
        name="Parts", decay_rate=0.0, bulk=1.0, divisible=False,
        input_coeffs={Good.METAL: 0.4, Good.FUEL: 0.1},
        labour_hours=6.0, parts_wear=0.005, needs_skill=0.4,
    ),
}


@dataclass(frozen=True)
class ServiceSpec:
    name: str
    labour_hours: float
    needs_skill: float
    parts_required: float
    fuel_required: float
    grain_required: float


SERVICE_SPECS: dict[Service, ServiceSpec] = {
    Service.HAULAGE: ServiceSpec(
        "Haulage", labour_hours=1.0, needs_skill=0.1,
        parts_required=0.1, fuel_required=0.3, grain_required=0.0),
    Service.REFINING: ServiceSpec(
        "Refining", labour_hours=2.0, needs_skill=0.2,
        parts_required=0.1, fuel_required=0.1, grain_required=0.0),
    Service.MAINTENANCE: ServiceSpec(
        "Maintenance", labour_hours=3.0, needs_skill=0.3,
        parts_required=0.15, fuel_required=0.0, grain_required=0.0),
    Service.FINANCE: ServiceSpec(
        "Finance", labour_hours=2.0, needs_skill=0.5,
        parts_required=0.0, fuel_required=0.0, grain_required=0.0),
    Service.TRAINING: ServiceSpec(
        "Training", labour_hours=4.0, needs_skill=0.6,
        parts_required=0.0, fuel_required=0.0, grain_required=0.5),
}


@dataclass(frozen=True)
class CountrySpec:
    name: str
    color: str
    population: int
    birth_rate_base: float
    death_rate_base: float
    ore_deposit: float
    fuel_reserve: float
    land_fertility: float
    land_area: float
    initial_capital: float
    initial_grain: float
    skill_mu: float
    skill_sigma: float
    contract_enforcement: float
    time_preference_alpha: float
    time_preference_beta: float
    subsistence_grain: float
    ces_elasticity: float
    tax_rate: float
    tariff_rate: float
    public_training_share: float
    public_haulage_share: float
    state_owns_fuel: bool
    initial_firms_per_sector: int
    firm_entry_threshold: float


COUNTRY_SPECS: dict[Country, CountrySpec] = {
    Country.FERRUM: CountrySpec(
        name="Ferrum", color="#C44E52",
        population=1100, birth_rate_base=0.0008, death_rate_base=0.0003,
        ore_deposit=250000.0, fuel_reserve=25000.0,
        land_fertility=0.6, land_area=200.0,
        initial_capital=4000.0, initial_grain=3.0,
        skill_mu=-0.3, skill_sigma=0.5,
        contract_enforcement=0.75,
        time_preference_alpha=3.0, time_preference_beta=4.0,
        subsistence_grain=0.5, ces_elasticity=0.8,
        tax_rate=0.12, tariff_rate=0.05,
        public_training_share=0.3, public_haulage_share=0.3,
        state_owns_fuel=False, initial_firms_per_sector=3,
        firm_entry_threshold=0.15,
    ),
    Country.VERDANIA: CountrySpec(
        name="Verdania", color="#55A868",
        population=1500, birth_rate_base=0.0012, death_rate_base=0.0003,
        ore_deposit=15000.0, fuel_reserve=10000.0,
        land_fertility=1.5, land_area=600.0,
        initial_capital=1500.0, initial_grain=5.0,
        skill_mu=-0.6, skill_sigma=0.6,
        contract_enforcement=0.40,
        time_preference_alpha=2.0, time_preference_beta=3.0,
        subsistence_grain=0.5, ces_elasticity=0.7,
        tax_rate=0.08, tariff_rate=0.10,
        public_training_share=0.2, public_haulage_share=0.2,
        state_owns_fuel=False, initial_firms_per_sector=2,
        firm_entry_threshold=0.20,
    ),
    Country.PETRARCH: CountrySpec(
        name="Petrarch", color="#8172B2",
        population=600, birth_rate_base=0.0006, death_rate_base=0.0003,
        ore_deposit=10000.0, fuel_reserve=400000.0,
        land_fertility=0.4, land_area=100.0,
        initial_capital=2500.0, initial_grain=2.0,
        skill_mu=-0.4, skill_sigma=0.4,
        contract_enforcement=0.60,
        time_preference_alpha=2.5, time_preference_beta=2.5,
        subsistence_grain=0.5, ces_elasticity=0.75,
        tax_rate=0.20, tariff_rate=0.08,
        public_training_share=0.15, public_haulage_share=0.25,
        state_owns_fuel=True, initial_firms_per_sector=2,
        firm_entry_threshold=0.15,
    ),
    Country.KAIGO: CountrySpec(
        name="Kaigo", color="#4C72B0",
        population=900, birth_rate_base=0.0005, death_rate_base=0.0002,
        ore_deposit=2500.0, fuel_reserve=1500.0,
        land_fertility=0.7, land_area=150.0,
        initial_capital=5000.0, initial_grain=2.5,
        skill_mu=0.2, skill_sigma=0.4,
        contract_enforcement=0.85,
        time_preference_alpha=5.0, time_preference_beta=3.0,
        subsistence_grain=0.5, ces_elasticity=0.85,
        tax_rate=0.10, tariff_rate=0.03,
        public_training_share=0.5, public_haulage_share=0.15,
        state_owns_fuel=False, initial_firms_per_sector=4,
        firm_entry_threshold=0.10,
    ),
    Country.MARISOL: CountrySpec(
        name="Marisol", color="#CCB974",
        population=900, birth_rate_base=0.0007, death_rate_base=0.0002,
        ore_deposit=8000.0, fuel_reserve=8000.0,
        land_fertility=0.9, land_area=200.0,
        initial_capital=3000.0, initial_grain=3.0,
        skill_mu=0.0, skill_sigma=0.5,
        contract_enforcement=0.80,
        time_preference_alpha=4.0, time_preference_beta=4.0,
        subsistence_grain=0.5, ces_elasticity=0.80,
        tax_rate=0.10, tariff_rate=0.02,
        public_training_share=0.25, public_haulage_share=0.40,
        state_owns_fuel=False, initial_firms_per_sector=3,
        firm_entry_threshold=0.12,
    ),
}


@dataclass
class WorldConfig:
    seed: int = 42
    n_ticks: int = 2600
    micro_rounds: int = 4
    money_mode: str = "emergent"
    circuit_breaker: bool = True
    max_liquidation_per_tick: float = 0.2
    log_every: int = 10
    render_every: int = 5
    debug_conservation: bool = False
    max_population: int = 25000
    maintenance_decay_mult: float = 2.0
    base_capital_decay: float = 0.001
    markup_adapt_rate: float = 0.05
    salability_ewma: float = 0.1
    attention_budget: int = 6
    money_tip_threshold: float = 0.5
    money_tip_sustain: int = 20
