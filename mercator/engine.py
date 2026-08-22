"""The tick loop: 11 stages per tick as specified in the plan."""
from __future__ import annotations
import numpy as np
from mercator.ids import Country, Good, Service, N_COUNTRIES, N_GOODS
from mercator.config import GOOD_SPECS, COUNTRY_SPECS, WorldConfig
from mercator.goods import real_cost_per_country


def run_tick(world) -> dict:
    """Execute one tick of the simulation. Returns tick summary."""
    tick = world.tick
    config = world.config
    rng = world.rng.stream(f"tick.{tick}")
    summary = {"tick": tick, "events": []}

    # ── Stage 1: Nature ──
    world.production.apply_decay()
    for firm in world.firms.all_alive():
        has_maint = world.services.get(Service.MAINTENANCE).utilization(firm.country) > 0.3
        firm.tick_depreciation(has_maint, config)

    # Update aggregate capital
    world.production.capital[:] = 0
    for firm in world.firms.all_alive():
        if not firm.is_service:
            world.production.capital[firm.country] += firm.capital

    # ── Stage 2: Demography ──
    food_security = np.zeros(N_COUNTRIES, dtype=np.float64)
    for c in Country:
        spec = COUNTRY_SPECS[c]
        pop_c = world.population.country_population(c)
        grain = world.production.inventories[c, Good.GRAIN]
        needed = spec.subsistence_grain * pop_c
        food_security[c] = min(1.0, grain / max(needed, 1.0))
    world.population.tick_demography(tick, rng, food_security)

    # ── Stage 3: Information ──
    tech = world.production.tech_multipliers()
    depl = world.production.depletion_penalty()
    real_costs = real_cost_per_country(tech, depl)

    # Update salability from barter tape
    ms = world.barter.money_share()
    for g in range(N_GOODS):
        if ms[g] > 0:
            world.salability.update_from_tape(g, ms[g], 0.5)

    # ── Stage 4: Planning — assign workers based on sector priority ──
    for c in Country:
        c_firms = world.firms.firms_in(c)
        if not c_firms:
            continue
        n = world.population.count
        workers = []
        for i in range(n):
            if (world.population.alive[i] and
                world.population.country[i] == c and
                world.population.age[i] >= 15 and
                world.population.age[i] < 65 and
                world.population.hours_available[i] > 0):
                workers.append(i)

        if not workers:
            continue

        # Compute sector weights based on scarcity
        inv = world.production.inventories[c]
        pop_c = max(1, len(workers))
        spec = COUNTRY_SPECS[Country(c)]

        sector_weight = {}
        for firm in c_firms:
            s = firm.sector
            if s not in sector_weight:
                if s < N_GOODS:
                    # Goods firms: weight by inverse of per-capita inventory
                    pc = inv[s] / pop_c
                    # Grain gets high priority when low
                    if s == Good.GRAIN:
                        need = spec.subsistence_grain * pop_c * 4
                        sector_weight[s] = max(0.5, need / max(inv[s], 1))
                    elif GOOD_SPECS[Good(s)].needs_deposit:
                        # Extractive: only if deposits remain
                        has_ore = world.production.ore_deposits[c] > 10
                        has_fuel = world.production.fuel_reserves[c] > 10
                        if s == Good.ORE and has_ore:
                            sector_weight[s] = max(0.3, 20.0 / max(pc, 0.1))
                        elif s == Good.FUEL and has_fuel:
                            sector_weight[s] = max(0.3, 20.0 / max(pc, 0.1))
                        else:
                            sector_weight[s] = 0.05
                    else:
                        sector_weight[s] = max(0.2, 10.0 / max(pc, 0.1))
                else:
                    sector_weight[s] = 0.3

        # Assign workers proportionally to sector weights
        total_weight = sum(sector_weight.get(f.sector, 0.1) for f in c_firms)
        if total_weight <= 0:
            total_weight = 1.0

        # Calculate target workers per firm, capped by capacity
        targets = []
        for firm in c_firms:
            w = sector_weight.get(firm.sector, 0.1)
            target = int(len(workers) * w / total_weight)
            cap = int(firm.capacity * 0.5) + 1
            targets.append(min(max(0 if w < 0.06 else 1, target), cap))

        total_slots = sum(targets)

        # Distribute workers up to available slots
        wi = 0
        for firm, target in zip(c_firms, targets):
            for _ in range(target):
                if wi >= len(workers):
                    break
                w_id = workers[wi]
                firm.workers.append(w_id)
                firm.worker_hours += world.population.hours_available[w_id]
                world.population.employer_id[w_id] = firm.firm_id
                wi += 1

    # ── Stage 5: Production ──
    world.production.tick_production(world.firms, world.population, rng, tick)

    # Record production GDP
    for c in Country:
        output_value = 0.0
        for g in Good:
            output_value += world.production.output[c, g] * real_costs[c, g]
        world.accounts.add_production(c, output_value)

    # ── Stage 6: Micro-rounds — barter trading ──
    for micro in range(config.micro_rounds):
        _run_micro_round(world, tick, micro, real_costs, rng)

    # ── Stage 6b: Capital investment ──
    # Firms absorb Parts from country inventory to replenish capital
    for firm in world.firms.all_alive():
        if firm.is_service:
            continue
        c = firm.country
        parts_available = world.production.inventories[c, Good.PARTS]
        # Invest to maintain target capital (initial level)
        target = firm.capacity * 0.2
        shortfall = max(0, target - firm.capital)
        invest = min(shortfall, parts_available * 0.3)
        if invest > 0:
            firm.capital += invest
            world.production.inventories[c, Good.PARTS] -= invest
            world.accounts.add_investment(c, invest * real_costs[c, Good.PARTS])

    # ── Stage 7: Settlement ──
    world.settlement.reset_tick()
    world.credit.end_tick(tick)

    # ── Stage 8: Consumption ──
    for c in Country:
        spec = COUNTRY_SPECS[c]
        pop_c = world.population.country_population(c)
        grain_needed = spec.subsistence_grain * pop_c
        grain_avail = world.production.inventories[c, Good.GRAIN]
        consumed = min(grain_needed, grain_avail)
        world.production.inventories[c, Good.GRAIN] -= consumed
        world.accounts.add_consumption(c, consumed * real_costs[c, Good.GRAIN])

    # ── Stage 8b: Wage distribution ──
    # Pay workers a share of output value in grain equivalent
    n = world.population.count
    for c in Country:
        c_firms = world.firms.firms_in(c)
        total_output_val = 0.0
        for g in Good:
            total_output_val += world.production.output[c, g] * real_costs[c, g]
        if total_output_val <= 0:
            continue

        wage_share = 0.4
        wage_pool = total_output_val * wage_share
        total_hours = sum(f.worker_hours for f in c_firms)
        if total_hours <= 0:
            continue

        wage_per_hour = wage_pool / total_hours
        for firm in c_firms:
            for w_id in firm.workers:
                if w_id < n and world.population.alive[w_id]:
                    hrs = world.population.hours_available[w_id]
                    pay = hrs * wage_per_hour
                    world.population.wealth_goods[w_id, Good.GRAIN] += pay * 0.5
                    world.population.wealth_goods[w_id, firm.sector if firm.sector < N_GOODS else 0] += pay * 0.5

        world.accounts.add_wages(c, total_hours * wage_per_hour)

    # ── Stage 9: Accounting ──
    world.accounts.compute_gdp()

    # ── Stage 10: Statistics + Logging ──
    _record_stats(world, tick, real_costs, food_security)

    # Money emergence check
    ms = world.barter.money_share()
    event = world.money_emergence.update(tick, ms)
    if event:
        summary["events"].append(event)
        world.tape.log_event(tick, "MONEY_EMERGED",
                              payload={"good": world.money_emergence.money_good})

    # End-of-tick maintenance
    world.barter.end_tick(tick)
    for book in world.goods_books.values():
        book.end_tick(tick)
    world.fx.end_tick(tick)
    world.services.end_tick()

    # Clear firm workers for next tick
    for firm in world.firms.all_alive():
        firm.workers.clear()
        firm.worker_hours = 0.0
    # Reset employer ids
    n = world.population.count
    world.population.employer_id[:n] = -1

    world.production.reset_tick()
    world.accounts.reset_tick()
    world.tick += 1
    return summary


def _run_micro_round(world, tick: int, micro: int, real_costs: np.ndarray, rng):
    """One micro-round: bilateral barter between countries + internal redistribution."""
    inv = world.production.inventories

    # Domestic redistribution: move goods between sectors within a country
    for c in range(N_COUNTRIES):
        pop = max(1, world.population.country_population(c))
        # Compute per-capita surplus/deficit relative to need
        needs = np.zeros(N_GOODS)
        needs[Good.GRAIN] = COUNTRY_SPECS[Country(c)].subsistence_grain * pop
        needs[Good.FUEL] = 20.0  # base fuel need for production
        needs[Good.ORE] = 10.0
        needs[Good.METAL] = 5.0
        needs[Good.PARTS] = 2.0

        surplus = inv[c] - needs
        # No internal rebalancing needed — production already shares inputs

    # Cross-border bilateral barter
    for c1 in range(N_COUNTRIES):
        for c2 in range(c1 + 1, N_COUNTRIES):
            _bilateral_barter(world, c1, c2, real_costs, tick, micro)


def _bilateral_barter(world, c1: int, c2: int, real_costs: np.ndarray,
                       tick: int, micro: int):
    """Direct bilateral goods-for-goods trade between two countries.

    Finds goods where c1 has relative abundance and c2 has relative
    abundance in a different good, then swaps at real-cost terms of trade.
    """
    inv = world.production.inventories
    pop1 = max(1, world.population.country_population(c1))
    pop2 = max(1, world.population.country_population(c2))

    pc1 = inv[c1] / pop1
    pc2 = inv[c2] / pop2

    # Compute comparative advantage score for each good
    scores = np.zeros(N_GOODS)
    for g in range(N_GOODS):
        if pc1[g] + pc2[g] < 0.01:
            scores[g] = 0.0
        else:
            scores[g] = (pc1[g] - pc2[g]) / (pc1[g] + pc2[g])

    # Rank goods by score: c1 exports high-score goods, imports low-score
    order = np.argsort(scores)
    exports = [int(g) for g in reversed(order) if scores[g] > 0.03]
    imports = [int(g) for g in order if scores[g] < -0.03]

    if not exports or not imports:
        return

    for g_exp in exports:
        for g_imp in imports:
            if inv[c1, g_exp] < 1.0 or inv[c2, g_imp] < 1.0:
                continue

            rc1_ratio = real_costs[c1, g_imp] / max(real_costs[c1, g_exp], 0.01)
            rc2_ratio = real_costs[c2, g_exp] / max(real_costs[c2, g_imp], 0.01)
            terms = (rc1_ratio * rc2_ratio) ** 0.5

            export_qty = inv[c1, g_exp] * 0.06
            import_qty = export_qty * terms
            import_qty = min(import_qty, inv[c2, g_imp] * 0.06)
            export_qty = import_qty / max(terms, 0.01)

            if export_qty < 0.01 or import_qty < 0.01:
                continue

            actual_export = min(export_qty, inv[c1, g_exp])
            actual_import = min(import_qty, inv[c2, g_imp])

            inv[c1, g_exp] -= actual_export
            inv[c2, g_exp] += actual_export
            inv[c2, g_imp] -= actual_import
            inv[c1, g_imp] += actual_import

            world.barter.trade_leg_counts[g_exp] += 1
            world.barter.trade_leg_counts[g_imp] += 1
            world.barter.total_trade_legs += 2

            tv = actual_export * real_costs[c1, g_exp]
            world.accounts.add_export(c1, tv)
            world.accounts.add_import(c2, tv)
            tv2 = actual_import * real_costs[c2, g_imp]
            world.accounts.add_export(c2, tv2)
            world.accounts.add_import(c1, tv2)


def _record_stats(world, tick: int, real_costs: np.ndarray, food_security: np.ndarray):
    """Record all per-tick statistics into the tape."""
    # GDP
    gdp = world.accounts.gdp_production.copy()
    world.tape.gdp.append(gdp)

    # Per capita
    pop = np.zeros(N_COUNTRIES)
    for c in Country:
        pop[c] = max(1, world.population.country_population(c))
    world.tape.population.append(pop)
    world.tape.gdp_per_capita.append(gdp / pop)

    # Wages
    world.tape.wages.append(world.accounts.wages_total.copy())

    # Capital
    world.tape.capital_stock.append(world.production.capital.copy())

    # Current account
    world.tape.current_account.append(world.accounts.current_account.copy())

    # Good prices (from real costs as proxy until market prices exist)
    prices = np.zeros(N_GOODS)
    for g in range(N_GOODS):
        p_sum = 0.0
        p_count = 0
        for c in range(N_COUNTRIES):
            book = world.goods_books[(c, g)]
            if book.last is not None:
                p_sum += book.last
                p_count += 1
        prices[g] = p_sum / p_count if p_count > 0 else real_costs[0, g]
    world.tape.good_prices.append(prices)

    # Money share
    world.tape.money_share.append(world.barter.money_share())

    # Barter cost
    barter_cost = 0.0
    if world.barter.total_trade_legs > 0:
        total_visits = sum(1 for _ in world.barter.pair_books.values())
        barter_cost = max(0, total_visits - world.barter.total_trade_legs) * 0.1
    world.tape.barter_cost.append(barter_cost)

    # FX rates
    world.tape.fx_rates.append(world.fx.rate_vector())

    # Gini, unemployment
    for c in Country:
        world.stats.compute_gini(world.population, c)
        world.stats.compute_unemployment(world.population, c)
        world.stats.compute_depletion(
            c, world.production.ore_deposits[c], world.production.ore_initial[c],
            world.production.fuel_reserves[c], world.production.fuel_initial[c]
        )
    world.tape.gini.append(world.stats.gini_wealth.copy())
    world.tape.unemployment.append(world.stats.unemployment.copy())
    world.tape.food_security.append(food_security.copy())
    world.tape.output.append(np.sum(world.production.output, axis=0))

    # Per-tick trade volume
    if not hasattr(world, '_prev_trade_total'):
        world._prev_trade_total = 0
    current_total = world.barter.total_trade_legs
    world.tape.trade_per_tick.append(float(current_total - world._prev_trade_total))
    world._prev_trade_total = current_total

    # Money supply and CPI
    money_sup = np.zeros(N_COUNTRIES)
    for c in Country:
        money_sup[c] = world.banking.total_receipts(c)
    world.tape.money_supply.append(money_sup)
    world.stats.update_cpi(prices)
    world.tape.cpi.append(world.stats.cpi.copy())
