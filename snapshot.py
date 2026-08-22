"""Render a dashboard snapshot to PNG for verification."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from mercator.world import World
from mercator.config import WorldConfig
from mercator.engine import run_tick
from mercator.ids import Country, Good
from run import build_dashboard, update_dashboard

config = WorldConfig(seed=42, n_ticks=400)
world = World(config)

for t in range(400):
    run_tick(world)
    if t % 100 == 0:
        pops = [world.population.country_population(c) for c in Country]
        gdp = world.tape.gdp.last
        print(f"Tick {t:>4} (Y{t//52+1}): pop={sum(pops)} GDP={sum(gdp):.0f} "
              f"trades={world.barter.total_trade_legs}")

plt.style.use("dark_background")
fig = plt.figure(figsize=(19, 11), facecolor="#121212")
year = 400 // 52 + 1
fig.suptitle(
    f"MERCATOR — Year {year} (tick 400) | pop {world.population.total_alive():,} "
    f"| trades {world.barter.total_trade_legs:,}",
    fontsize=11, color="white", fontweight="bold"
)
axes = build_dashboard(fig)
update_dashboard(axes, world, 400)
fig.savefig("dashboard_snapshot.png", dpi=150, facecolor="#121212")
print("Saved dashboard_snapshot.png")
