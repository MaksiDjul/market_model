"""MERCATOR — run the simulation with live matplotlib dashboard."""
from __future__ import annotations
import sys
import time
import numpy as np
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

from mercator.world import World
from mercator.config import WorldConfig, COUNTRY_SPECS
from mercator.engine import run_tick
from mercator.ids import Country, Good, N_COUNTRIES, N_GOODS


COUNTRY_NAMES = [COUNTRY_SPECS[c].name for c in Country]
COUNTRY_COLORS = [COUNTRY_SPECS[c].color for c in Country]
GOOD_NAMES = [g.name.capitalize() for g in Good]
GOOD_COLORS = ["#E6AB02", "#A65628", "#666666", "#377EB8", "#984EA3"]


def build_dashboard(fig: plt.Figure):
    gs = GridSpec(4, 4, figure=fig, hspace=0.4, wspace=0.3,
                  left=0.05, right=0.97, top=0.93, bottom=0.04)

    axes = {}
    # Row 1: Macro overview
    axes["gdp"] = fig.add_subplot(gs[0, 0])
    axes["gdp_pc"] = fig.add_subplot(gs[0, 1])
    axes["pop"] = fig.add_subplot(gs[0, 2])
    axes["food"] = fig.add_subplot(gs[0, 3])
    # Row 2: Production & resources
    axes["inv"] = fig.add_subplot(gs[1, 0])
    axes["capital"] = fig.add_subplot(gs[1, 1])
    axes["prices"] = fig.add_subplot(gs[1, 2])
    axes["depletion"] = fig.add_subplot(gs[1, 3])
    # Row 3: Trade & money
    axes["trade"] = fig.add_subplot(gs[2, 0])
    axes["ca"] = fig.add_subplot(gs[2, 1])
    axes["money"] = fig.add_subplot(gs[2, 2])
    axes["wages"] = fig.add_subplot(gs[2, 3])
    # Row 4: Social indicators
    axes["gini"] = fig.add_subplot(gs[3, 0])
    axes["unemp"] = fig.add_subplot(gs[3, 1])
    axes["output"] = fig.add_subplot(gs[3, 2])
    axes["events"] = fig.add_subplot(gs[3, 3])

    for ax in axes.values():
        ax.set_facecolor("#1C1C1E")
        ax.tick_params(colors="#AAAAAA", labelsize=6)
        for spine in ax.spines.values():
            spine.set_color("#333333")

    return axes


def _style(ax):
    ax.set_facecolor("#1C1C1E")
    ax.tick_params(colors="#AAAAAA", labelsize=6)
    for spine in ax.spines.values():
        spine.set_color("#333333")
    ax.title.set_color("white")


def update_dashboard(axes: dict, world: World, tick: int):
    tape = world.tape
    n = len(tape.gdp)
    if n < 2:
        return
    x = np.arange(n)

    # ── GDP ──
    ax = axes["gdp"]
    ax.clear()
    data = tape.gdp.get_all()
    for c in range(N_COUNTRIES):
        ax.plot(x, data[:, c], color=COUNTRY_COLORS[c], lw=1, label=COUNTRY_NAMES[c])
    ax.set_title("GDP (production)", fontsize=8, color="white")
    ax.legend(fontsize=5, loc="upper right", framealpha=0.3, ncol=2)
    _style(ax)

    # ── GDP per capita ──
    ax = axes["gdp_pc"]
    ax.clear()
    data = tape.gdp_per_capita.get_all()
    for c in range(N_COUNTRIES):
        ax.plot(x, data[:, c], color=COUNTRY_COLORS[c], lw=1)
    ax.set_title("GDP per capita", fontsize=8, color="white")
    _style(ax)

    # ── Population ──
    ax = axes["pop"]
    ax.clear()
    data = tape.population.get_all()
    for c in range(N_COUNTRIES):
        ax.plot(x, data[:, c], color=COUNTRY_COLORS[c], lw=1)
    ax.set_title("Population", fontsize=8, color="white")
    _style(ax)

    # ── Food Security ──
    ax = axes["food"]
    ax.clear()
    if len(tape.food_security) > 1:
        data = tape.food_security.get_all()
        for c in range(N_COUNTRIES):
            ax.plot(x[:len(data)], data[:, c], color=COUNTRY_COLORS[c], lw=1)
    ax.set_title("Food security", fontsize=8, color="white")
    ax.set_ylim(-0.05, 1.1)
    ax.axhline(y=1.0, color="#444444", lw=0.5, ls="--")
    _style(ax)

    # ── Inventories (stacked bars) ──
    ax = axes["inv"]
    ax.clear()
    inv = world.production.inventories
    bar_x = np.arange(N_COUNTRIES)
    bottom = np.zeros(N_COUNTRIES)
    for g in range(N_GOODS):
        vals = np.log1p(inv[:, g])
        ax.bar(bar_x, vals, bottom=bottom, color=GOOD_COLORS[g],
               label=GOOD_NAMES[g], width=0.7)
        bottom += vals
    ax.set_xticks(bar_x)
    ax.set_xticklabels([n[:3] for n in COUNTRY_NAMES], fontsize=6, color="#AAAAAA")
    ax.set_title("Inventories (log scale)", fontsize=8, color="white")
    ax.legend(fontsize=5, loc="upper right", framealpha=0.3)
    _style(ax)

    # ── Capital stock ──
    ax = axes["capital"]
    ax.clear()
    data = tape.capital_stock.get_all()
    for c in range(N_COUNTRIES):
        ax.plot(x, data[:, c], color=COUNTRY_COLORS[c], lw=1)
    ax.set_title("Capital stock", fontsize=8, color="white")
    _style(ax)

    # ── Good prices ──
    ax = axes["prices"]
    ax.clear()
    data = tape.good_prices.get_all()
    for g in range(N_GOODS):
        ax.plot(x, data[:, g], color=GOOD_COLORS[g], lw=1, label=GOOD_NAMES[g])
    ax.set_title("Prices (real cost)", fontsize=8, color="white")
    ax.legend(fontsize=5, loc="upper right", framealpha=0.3)
    _style(ax)

    # ── Resource depletion ──
    ax = axes["depletion"]
    ax.clear()
    ore_frac = world.production.ore_deposits / np.maximum(world.production.ore_initial, 1)
    fuel_frac = world.production.fuel_reserves / np.maximum(world.production.fuel_initial, 1)
    w_bar = 0.35
    for c in range(N_COUNTRIES):
        ax.bar(c - w_bar / 2, ore_frac[c], w_bar, color="#A65628", alpha=0.8,
               label="Ore" if c == 0 else "")
        ax.bar(c + w_bar / 2, fuel_frac[c], w_bar, color="#666666", alpha=0.8,
               label="Fuel" if c == 0 else "")
    ax.set_xticks(range(N_COUNTRIES))
    ax.set_xticklabels([n[:3] for n in COUNTRY_NAMES], fontsize=6, color="#AAAAAA")
    ax.set_title("Resources remaining", fontsize=8, color="white")
    ax.set_ylim(0, 1.05)
    ax.legend(fontsize=5, loc="upper right", framealpha=0.3)
    _style(ax)

    # ── Trade per tick ──
    ax = axes["trade"]
    ax.clear()
    if len(tape.trade_per_tick) > 1:
        tdata = tape.trade_per_tick.get_all()
        ax.fill_between(x[:len(tdata)], 0, tdata, color="#4FC3F7", alpha=0.4)
        ax.plot(x[:len(tdata)], tdata, color="#4FC3F7", lw=0.8)
    ax.set_title("Barter trades / tick", fontsize=8, color="white")
    _style(ax)

    # ── Current account ──
    ax = axes["ca"]
    ax.clear()
    data = tape.current_account.get_all()
    for c in range(N_COUNTRIES):
        ax.plot(x, data[:, c], color=COUNTRY_COLORS[c], lw=1)
    ax.axhline(y=0, color="#444444", lw=0.5)
    ax.set_title("Current account", fontsize=8, color="white")
    _style(ax)

    # ── Money emergence ──
    ax = axes["money"]
    ax.clear()
    data = tape.money_share.get_all()
    for g in range(N_GOODS):
        ax.plot(x, data[:, g], color=GOOD_COLORS[g], lw=1, label=GOOD_NAMES[g])
    ax.axhline(y=world.config.money_tip_threshold, color="#FF5252",
               ls="--", lw=0.5, alpha=0.5)
    ax.set_title("Money emergence", fontsize=8, color="white")
    ax.set_ylim(0, 0.8)
    ax.legend(fontsize=5, loc="upper right", framealpha=0.3)
    _style(ax)

    # ── Wages ──
    ax = axes["wages"]
    ax.clear()
    data = tape.wages.get_all()
    for c in range(N_COUNTRIES):
        ax.plot(x, data[:, c], color=COUNTRY_COLORS[c], lw=1)
    ax.set_title("Total wages", fontsize=8, color="white")
    _style(ax)

    # ── Gini ──
    ax = axes["gini"]
    ax.clear()
    data = tape.gini.get_all()
    for c in range(N_COUNTRIES):
        ax.plot(x, data[:, c], color=COUNTRY_COLORS[c], lw=1)
    ax.set_title("Wealth Gini", fontsize=8, color="white")
    ax.set_ylim(0, 1)
    _style(ax)

    # ── Unemployment ──
    ax = axes["unemp"]
    ax.clear()
    data = tape.unemployment.get_all()
    for c in range(N_COUNTRIES):
        ax.plot(x, data[:, c] * 100, color=COUNTRY_COLORS[c], lw=1)
    ax.set_title("Unemployment %", fontsize=8, color="white")
    _style(ax)

    # ── Output composition (stacked area over time) ──
    ax = axes["output"]
    ax.clear()
    if len(tape.output) > 1:
        odata = tape.output.get_all()
        ox = np.arange(len(odata))
        ax.stackplot(ox, *[odata[:, g] for g in range(N_GOODS)],
                      colors=GOOD_COLORS, labels=GOOD_NAMES, alpha=0.7)
    ax.set_title("Total output (all countries)", fontsize=8, color="white")
    ax.legend(fontsize=5, loc="upper right", framealpha=0.3)
    _style(ax)

    # ── Events log ──
    ax = axes["events"]
    ax.clear()
    ax.axis("off")
    events = tape.recent_events(12)
    ms = world.barter.money_share()
    mg_idx = int(np.argmax(ms))
    lines = [
        f"Tick {tick}  |  Week {tick % 52 + 1}, Year {tick // 52 + 1}",
        f"Total pop: {world.population.total_alive()}",
        f"Cum. trades: {world.barter.total_trade_legs}",
        f"Leading money: {GOOD_NAMES[mg_idx]} ({ms[mg_idx]:.1%})",
        "",
    ]
    for ev in events[-7:]:
        lines.append(str(ev)[:60])
    text = "\n".join(lines)
    ax.text(0.05, 0.95, text, transform=ax.transAxes, fontsize=6,
            color="#CCCCCC", verticalalignment="top", fontfamily="monospace")
    ax.set_title("Status", fontsize=8, color="white")
    ax.set_facecolor("#1C1C1E")


def main():
    n_ticks = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    render_every = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 42

    config = WorldConfig(seed=seed, n_ticks=n_ticks, render_every=render_every)
    world = World(config)

    plt.style.use("dark_background")
    fig = plt.figure(figsize=(19, 11), facecolor="#121212")
    fig.suptitle("MERCATOR", fontsize=14, color="white", fontweight="bold")
    axes = build_dashboard(fig)
    plt.ion()
    plt.show()

    t0 = time.time()
    for tick in range(n_ticks):
        summary = run_tick(world)

        if tick % render_every == 0 and tick > 0:
            update_dashboard(axes, world, tick)
            elapsed = time.time() - t0
            rate = (tick + 1) / elapsed
            year = tick // 52 + 1
            week = tick % 52 + 1
            fig.suptitle(
                f"MERCATOR — Year {year} Week {week} (tick {tick}/{n_ticks}) "
                f"| pop {world.population.total_alive():,} "
                f"| {rate:.1f} t/s",
                fontsize=11, color="white", fontweight="bold"
            )
            fig.canvas.draw_idle()
            fig.canvas.flush_events()

        if tick % 100 == 0:
            pops = [world.population.country_population(c) for c in Country]
            gdp = world.tape.gdp.last
            gdp_s = f"{sum(gdp):.0f}" if gdp is not None else "?"
            print(f"Tick {tick:>4} (Y{tick//52+1:>2}): pop={sum(pops):>5}  "
                  f"GDP={gdp_s:>8}  trades={world.barter.total_trade_legs}")

    elapsed = time.time() - t0
    print(f"\nDone: {n_ticks} ticks in {elapsed:.1f}s ({n_ticks/elapsed:.1f} t/s)")
    print(f"Final population: {world.population.total_alive()}")
    print(f"Total barter trades: {world.barter.total_trade_legs}")

    plt.ioff()
    update_dashboard(axes, world, n_ticks)
    fig.canvas.draw()
    print("Close the window to exit.")
    plt.show()


if __name__ == "__main__":
    main()
