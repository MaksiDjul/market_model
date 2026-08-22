"""Double-entry balance sheets and national accounts.

Every transaction posts two entries. Three GDP approaches must agree.
"""
from __future__ import annotations
import numpy as np
from mercator.ids import Country, N_COUNTRIES, N_GOODS


class BalanceSheet:
    """Double-entry balance sheet for any agent."""

    def __init__(self, owner_id: int):
        self.owner_id = owner_id
        self.assets_goods = np.zeros(N_GOODS, dtype=np.float64)
        self.assets_currency = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.assets_claims = 0.0  # face value of claims held
        self.assets_capital = 0.0  # installed Parts value
        self.liabilities_debt = 0.0
        self.liabilities_receipts = 0.0  # for banks

    @property
    def total_assets(self) -> float:
        return (float(np.sum(self.assets_goods)) +
                float(np.sum(self.assets_currency)) +
                self.assets_claims + self.assets_capital)

    @property
    def total_liabilities(self) -> float:
        return self.liabilities_debt + self.liabilities_receipts

    @property
    def equity(self) -> float:
        return self.total_assets - self.total_liabilities

    def is_solvent(self) -> bool:
        return self.equity >= 0


class NationalAccounts:
    """GDP computation and current account tracking per country."""

    def __init__(self):
        self.gdp_production = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.gdp_expenditure = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.gdp_income = np.zeros(N_COUNTRIES, dtype=np.float64)

        self.consumption = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.investment = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.government = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.exports = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.imports = np.zeros(N_COUNTRIES, dtype=np.float64)

        self.wages_total = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.profits_total = np.zeros(N_COUNTRIES, dtype=np.float64)

        self.current_account = np.zeros(N_COUNTRIES, dtype=np.float64)
        self.niip = np.zeros(N_COUNTRIES, dtype=np.float64)  # cumulative

    def compute_gdp(self):
        self.gdp_expenditure = (self.consumption + self.investment +
                                 self.government + self.exports - self.imports)
        self.gdp_income = self.wages_total + self.profits_total
        self.current_account = self.exports - self.imports
        self.niip += self.current_account

    def add_production(self, country: int, value: float):
        self.gdp_production[country] += value

    def add_consumption(self, country: int, value: float):
        self.consumption[country] += value

    def add_investment(self, country: int, value: float):
        self.investment[country] += value

    def add_government(self, country: int, value: float):
        self.government[country] += value

    def add_export(self, from_country: int, value: float):
        self.exports[from_country] += value

    def add_import(self, to_country: int, value: float):
        self.imports[to_country] += value

    def add_wages(self, country: int, value: float):
        self.wages_total[country] += value

    def add_profits(self, country: int, value: float):
        self.profits_total[country] += value

    def reset_tick(self):
        self.gdp_production[:] = 0
        self.gdp_expenditure[:] = 0
        self.gdp_income[:] = 0
        self.consumption[:] = 0
        self.investment[:] = 0
        self.government[:] = 0
        self.exports[:] = 0
        self.imports[:] = 0
        self.wages_total[:] = 0
        self.profits_total[:] = 0
        self.current_account[:] = 0
