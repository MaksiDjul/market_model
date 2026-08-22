# MERCATOR — An Emergent Multi-Country Market Simulation

**Target directory:** `C:\Users\User\Desktop\Ordnung\Claude\markt`
**Language:** Python 3.11 (pure-Python reference) + optional C-ABI DLL built with MinGW g++ 15.2, loaded via `ctypes`
**Status:** design document / implementation plan
**Date:** 2026-08-21

---

## 0. What this is

A tick-based, agent-based simulation of five heterogeneous national economies that trade five physical
goods and five services with each other. Every price in the system — goods prices, wages, service rates,
interest rates, exchange rates, equity values — is **discovered by order books**, never assigned. The
simulation begins with **no money at all**: agents barter goods directly, a commodity money *emerges*
from liquidity feedback, paper claims on that commodity emerge from transaction-cost pressure, and five
distinct national currencies grow out of that. Debt is a first-class tradeable object, which makes the
interest rate an emergent price too.

A live matplotlib dashboard shows five country cards and a wall of charts tracking the economies as they
grow, specialise, trade, lend, default and cycle.

### The five hard requirements from the brief

| # | Requirement | How it is honoured |
|---|---|---|
| 1 | Order book determines price | Continuous double auction with price–time priority is the *only* mechanism that produces a price anywhere in the codebase. |
| 2 | No explicit first price | There is not a single numeric price literal in the source. Tick 0 has no prices. The first trade *creates* the first price. See §3. |
| 3 | Prices emerge from production methods + relative scarcity | Sellers' reservation values come from recursive real input requirements (labour-hours + depletion); buyers' from marginal utility under a budget constraint. Both are ratios of real quantities, not money. |
| 4 | Goods chain: ore → metal → parts | Full circular production system (§4) where capital goods feed back into extraction — a Sraffa-style closed loop, not a straight line. |
| 5 | Countries perform differently | Five archetypes differing in endowments, demography, skill, institutions, geography and time preference (§6). Divergence is an *outcome*, not a script. |

### Decisions locked in by the user

- **Price origin:** barter-first, money emerges endogenously — *plus* tradeable debt and creditor swaps.
- **Granularity:** individual humans, 5 000 at start, with population growth; firms, households and states on top.
- **Stack:** `matplotlib` + `numpy`, with C++ acceleration where it pays.
- **FX:** one order book per traded currency pair.

### Assumptions I am making (flag any you disagree with)

- **A1** — 5 000 humans is the *global* starting population, split unevenly across the five countries
  (Verdania largest, Petrarch smallest). Uneven population is itself a source of divergence.
- **A2** — One tick = one week. Default run = 2 600 ticks ≈ 50 years. Long enough for demography and
  capital accumulation to matter, short enough to run in minutes.
- **A3** — "Growing economies" means growth is *possible*, not guaranteed. A badly-run country can
  stagnate, hyperinflate or depopulate. That is the interesting part.
- **A4** — Determinism is mandatory. Same seed ⇒ same run, identical, whether or not the C++ DLL
  is loaded. This is the single most important engineering constraint (§11.4).
- **A5** — The C++ layer is strictly optional. The pure-Python path is the specification; if C++ disagrees
  with it, C++ is wrong.

---

## 1. Design principles

1. **No magic numbers with monetary units.** Grep the source for a currency literal and you should find
   zero. Parameters are allowed to be *physical* (a deposit holds N tonnes; a worker has 40 hours/week;
   smelting needs 3 ore + 1 fuel per metal) or *dimensionless* (decay rate, elasticity, discount factor).
   Anything with a price dimension is forbidden as an input.
2. **Every price is a market outcome.** Wage, rent, interest, FX, equity, insurance premium — all books.
3. **Beliefs are private and wrong.** Agents observe only the public tape plus their own history. No agent
   can read the true state of the world. Systematic mispricing is expected and desirable.
4. **Conservation laws hold.** Goods are conserved except at explicit production/consumption/decay events.
   Money is conserved except at explicit issuance/redemption/default events. Every tick runs an assertion
   sweep in debug mode; a leak is a hard failure, not a warning.
5. **Emergence must be measurable.** Every claimed emergent phenomenon (money, reserve currency, yield
   curve, business cycle, Dutch disease) gets a metric and a chart. If you can't plot it, you can't claim it.
6. **Graceful degradation.** No numpy → still runs (slow). No C++ → still runs (slower). No display →
   headless batch mode with logs.

---

## 2. Repository layout

```
markt/
├── plan.md                     ← this file
├── README.md                   quickstart, how to read the dashboard
├── requirements.txt            numpy, matplotlib   (nothing else mandatory)
├── build_native.ps1            MinGW build script (Windows / PowerShell)
├── build_native.sh             same, for the Bash tool
├── native/                     optional C-ABI acceleration layer
│   ├── api.h                   the entire C surface, one header, extern "C"
│   ├── book.cpp                matching engine
│   ├── agents.cpp              individual decision kernel (SoA)
│   ├── netting.cpp             multilateral debt-cycle cancellation
│   ├── demog.cpp               births / deaths / aging
│   ├── rng.cpp                 PCG64 — must match Python bit-for-bit
│   └── Makefile
├── mercator/
│   ├── __init__.py
│   ├── config.py               World/Country/Good parameter dataclasses + archetypes
│   ├── rng.py                  named deterministic streams
│   ├── ids.py                  typed integer ids, enums
│   ├── world.py                the World object; owns everything
│   ├── goods.py                recipe graph, real-cost fixed point
│   ├── services.py             the five services, perishable capacity
│   ├── geography.py            distance matrix, haulage requirement
│   ├── population.py           SoA individual arrays, demography
│   ├── households.py           consumption / savings / labour supply
│   ├── firms.py                production planning, pricing, investment, entry/exit
│   ├── states.py               tax, spend, tariffs, sovereign debt
│   ├── banks.py                issuance, reserves, redemption, runs
│   ├── book.py                 OrderBook (Python reference implementation)
│   ├── matching.py             engine driver + ctypes dispatch
│   ├── barter.py               pair books, salability, coincidence-of-wants
│   ├── money.py                money-emergence detection, receipts, currency birth
│   ├── fx.py                   pair books, triangular arbitrage agents
│   ├── credit.py               Claim objects, issuance, secondary market, swaps
│   ├── netting.py              obligation graph, cycle cancellation
│   ├── labor.py                labour-hour book, wage discovery
│   ├── production.py           input consumption → output, lags, capacity
│   ├── settlement.py           delivery, haulage, maturity, default, fire sales
│   ├── accounts.py             double-entry balance sheets, national accounts
│   ├── stats.py                CPI, Gini, velocity, terms of trade, HHI, …
│   ├── tape.py                 trade tape, ring buffers, run logging
│   ├── engine.py               the tick loop
│   ├── native.py               DLL loader, capability probe, Python fallback
│   └── ui/
│       ├── dashboard.py        figure assembly, animation loop
│       ├── cards.py            five country cards
│       ├── panels/             one module per chart type
│       ├── controls.py         pause / step / speed / country / good selectors
│       └── theme.py            palette, colour-per-country
├── tests/
├── scripts/
│   ├── run.py                  live dashboard
│   ├── batch.py                headless, N seeds, writes run logs
│   ├── bench.py                performance harness
│   └── replay.py               replay a saved run into the dashboard
└── out/                        run artefacts
```

---

## 3. The crux: how prices exist without ever being set

This is the part of the brief that is genuinely hard, so it gets the most space.

### 3.1 Why "no first price" is a real constraint

A double auction needs orders, and an order needs a limit price. If every agent starts with no price
information, what do they quote? Any answer of the form "start at 10 and let it adjust" violates the brief.
The resolution is that **the first markets are not priced in money at all** — they are priced in *other
goods*. An exchange ratio is not a price literal; it is a proposal about physical quantities, and every
agent can generate one from things it actually knows: how much labour it took to make the thing, and how
badly it wants the thing it is asking for.

### 3.2 Phase 0 — Barter (ticks 0 → t_money)

**Books.** For every unordered pair of storable goods `(i, j)` there is a `PairBook`. An order reads
"offering 40 units of Grain, wanting at least 3 units of Metal" — the implied ratio is 3/40 Metal per
Grain. Matching is on ratio priority then time priority, exactly like a price book, but the "price" is
dimensionless. With 5 storable goods there are 10 pair books per venue.

**Where a seller's reservation ratio comes from.** A firm knows its own recipe. It computes the *real
resource content* of one unit of output by resolving the recipe system down to primary factors:

```
realcost(good g) = Σ_inputs qty(i) · realcost(i)  +  labour_hours(g)
realcost(primary) = labour_hours + depletion_penalty(remaining_reserve)
```

The recursion bottoms out in labour-hours, so **labour-time is the implicit numéraire** and no money is
needed. Note the recipe graph is *circular* — parts are needed to mine ore, ore is needed to make parts —
so this is not a plain DAG walk. It is the Leontief/Sraffa fixed point `x = Ax + l`, solved once per tick
by Jacobi iteration on a 5×5 matrix. Cheap, and it is the mathematically correct answer.
The firm then asks for a ratio that recovers its real cost plus an *adaptive markup* it learns from fill
rates: high fill rate ⇒ raise markup, no fills ⇒ cut markup toward cost, and below cost it stops producing.

**Where a buyer's reservation ratio comes from.** A household maximises a nested CES / Stone–Geary utility
over the goods basket subject to what it physically holds. Its willingness to give up good `j` for good `i`
is exactly the marginal rate of substitution `MRS_ij = (∂U/∂i)/(∂U/∂j)` evaluated at its current basket.
That is a pure ratio derived from preferences and inventory — again, no money. Because Stone–Geary has a
subsistence floor on Grain, a starving household's MRS for Grain explodes, which is how famine prices
appear without anyone coding a famine price.

**The double-coincidence penalty.** In a real barter economy the cost is *search*: you must find someone
who has what you want *and* wants what you have. An order book quietly abolishes that problem, which
would kill the whole emergence story. So we model it explicitly:

- A pair book `(i, j)` only receives attention from an agent with probability proportional to that agent's
  belief that the book is liquid; agents have a limited number of *market visits* per tick (attention is
  scarce). Thin books therefore stay thin unless something breaks the tie.
- Every failed search costs time (labour-hours not spent producing), so barter has a real, measurable
  deadweight cost that shows up in output. **Chart it** — the drop in this cost when money appears is the
  single most satisfying plot in the whole simulation.

### 3.3 How money emerges (Menger, made mechanical)

Each agent maintains a private **salability estimate** `S_c` per commodity, updated from experience and
the public tape:

```
S_c = w1·fill_probability(c)              how often orders in c actually execute
    + w2·(1 − roundtrip_spread(c))        cost of buying then immediately reselling
    + w3·(1 − carry_cost(c))              decay + storage + haulage per unit value
    + w4·divisibility(c)                  can you make change?
```

The **acceptance rule** is what creates money. When agent A can trade for good `c` that it does not want
to consume or use as an input, it accepts anyway if

```
E[value of re-trading c into what I actually want] · S_c · δ  >  cost of continuing to search
```

That is *indirect exchange*. Once even a few agents do this, `c`'s books get thicker, `S_c` rises for
everyone watching the tape, more agents accept it, and the feedback loop tips. Money is not declared; it
wins a liquidity race.

**The race is deliberately not rigged.** Three goods are plausible winners and each has a different edge:

- **Metal** — durable, perfectly divisible, zero decay, but heavy (high haulage cost per unit value).
- **Grain** — universally demanded by every human every tick, but decays ~2 %/tick and is bulky.
- **Fuel** — needed as an input by every single production recipe, but decays and is costly to store.

Different seeds and different country conditions can produce different winners, and countries can even tip
to *different* monies before trade forces convergence. This is a headline feature of the dashboard, not a
bug. **Metric:** `money_share(c) = fraction of all trade legs in which c appears`. When one good crosses
0.5 and holds for 20 ticks, the log records `MONEY_EMERGED(country, good, tick)`.

### 3.4 Phase 1 — Paper claims (warehouse receipts)

Metal is money but metal is heavy: shipping it to settle a cross-border trade costs real haulage service.
A **warehouse agent** (a Finance-service firm) offers a deal: deposit metal, receive a transferable receipt
redeemable on demand. Agents adopt receipts only if `transaction_cost(receipt) < transaction_cost(metal)`,
which the simulation actually computes rather than assumes. Receipts are 100 % backed at first.

### 3.5 Phase 2 — Currency, fractional reserve, and the break

- Warehouses notice redemptions are a small fraction of receipts outstanding and begin issuing receipts
  against **loans** rather than deposits. Money supply becomes endogenous and elastic.
- The **reserve ratio is a choice variable each warehouse learns** (profit vs. run risk), not a parameter.
- If redemption demand exceeds reserves → **suspension of convertibility** → the receipt floats free of
  metal → that country now has fiat money. Each of the five countries reaches this point at a different
  tick, by a different route, or not at all. **That is where the five currencies come from.**
- A state can also nationalise its warehouse (institution-dependent, see §6) and issue directly.

### 3.6 Phase 3 — FX

Once two currencies exist, an importer in Kaigo who wants Ferruman ore must first obtain Ferruman currency.
That is genuine FX demand, and it gets a book per ordered pair (10 books for 5 currencies). While both
currencies are convertible, metal-content arbitrage pins the rate in a tight band automatically — no peg is
coded, the arbitrage agents just find it. When one side suspends convertibility, its rate floats and is
then driven by trade flows, relative money growth, and the interest differential. **Purchasing-power parity
and uncovered interest parity should appear as approximate empirical regularities in the output.** If they
do, the model is working. Triangular-arbitrage agents keep the 10 books mutually consistent.

### 3.7 Fallback if the emergence phase misbehaves

Money emergence is the highest-risk component. Mitigation: `config.MONEY_MODE` with three settings —
`emergent` (default), `assisted` (agents get a stronger prior toward indirect exchange, tipping faster),
and `seeded` (a commodity money is declared at t=0 and only Phases 1–3 are emergent). Even `seeded` never
sets a *price*; it only shortcuts the medium-of-exchange discovery. Ship `emergent` working; keep the
others as escape hatches so a stubborn Phase 0 can never block the rest of the project.

---

## 4. Goods: the production system

Five tradeable goods. The chain is **circular**, not linear — parts are required to extract ore, and ore is
required to make parts. Circularity is what makes the real-cost calculation a fixed point instead of a
lookup, and it is what lets capital accumulation drive endogenous growth.

| Good | Recipe (per unit) | Decay/tick | Bulk (haulage per unit) | Divisible |
|---|---|---|---|---|
| **Grain** | Land + Labour + (Parts ↑ yield) + Fuel | 2 % | high | yes |
| **Ore** | Deposit + Labour + Parts(wear) + Fuel | 0 % | very high | yes |
| **Fuel** | Reserve + Labour + Parts(wear) | 0.5 % | medium | yes |
| **Metal** | 3 Ore + 1 Fuel + Labour + Parts(wear) | 0 % | medium | yes |
| **Parts** | 2 Metal + 1 Fuel + skilled Labour + Parts(wear) | 0 % | low | no (lumpy) |

Notes that matter:

- **Parts are capital.** A firm's output capacity is a function of its installed Parts stock. Parts wear out
  at a rate that depends on whether the firm bought **Maintenance** service. So capital depreciation is
  partly a *choice*, and skimping on maintenance is a strategy with a delayed cost — exactly the kind of
  thing that produces cycles.
- **Ore deposits are finite.** `depletion_penalty` rises as reserves fall, so extraction cost rises over
  decades. Resource exhaustion is a real endgame risk for Ferrum and Petrarch.
- **Grain is subsistence.** Every human consumes Grain each tick or their health falls; sustained shortfall
  raises mortality and cuts births. This couples the demography directly to the market.
- **Fuel is in every recipe**, which makes a fuel shock propagate through the entire cost structure — the
  cleanest stagflation mechanism available.

`goods.py` exposes `real_cost_vector(world)` → the Leontief fixed point `x = Ax + l`, by Jacobi
iteration (5–10 sweeps on a 5×5 matrix, microseconds). Returns real cost in labour-hour units, per country,
because input coefficients differ by country technology.

---

## 5. Services: five, and every one load-bearing

Services are **non-storable**: capacity is created each tick and perishes unsold. That gives their books a
completely different microstructure — sellers discount aggressively as the tick's micro-rounds run out,
producing an intra-tick price decay pattern that goods books never show. It is a nice thing to visualise.

| Service | Attached to | Capacity from | What breaks without it |
|---|---|---|---|
| **Haulage** | all cross-border trade | Parts + Fuel + Labour | Cross-border delivery is impossible. Trade collapses to autarky. Haulage price is the effective tariff on distance. |
| **Refining** | Grain, Fuel | Parts + Labour | Contract processing for firms lacking own capacity. Its absence forces vertical integration → concentration. |
| **Maintenance** | Parts, Metal | skilled Labour + Parts | Capital decays 3–4× faster. Cheap now, expensive later. |
| **Finance** | Metal / money / debt | skilled Labour | No warehouses, no receipts, no credit intermediation, no netting. The economy stays in barter. |
| **Training** | Labour itself | skilled Labour + Grain | Worker skill decays with no replacement; the skill distribution collapses over a generation. |

Finance and Training are the interesting ones: Finance is the service that *creates money* (§3.4), and
Training is the service that determines whether a country's comparative advantage persists across
generations. Kaigo's entire strategy is buying a lot of both.

---

## 6. The five countries

Heterogeneous on eight axes: resource endowment, land fertility, population size, population growth,
initial skill distribution, initial capital stock, institutional quality (contract enforcement → default
recovery rate), and household time preference (→ savings → the emergent interest rate).

### Ferrum — the ore republic
Huge iron deposits, poor farmland, cold. Moderate population, low growth, high initial capital, strong
contract enforcement. **Expected trajectory:** early industrial leader, exports ore and metal, faces slow
depletion and a long-run terms-of-trade decline. Whether it converts resource rents into capital before the
deposits thin is the country's whole story.

### Verdania — the granary
Excellent land, largest population, highest birth rate, low capital, weak contract enforcement (low recovery
on default → high credit spreads → expensive investment). **Expected:** food exporter, chronic capital
scarcity, vulnerable to Malthusian pressure if yield growth lags population. Its high spreads are
*endogenous* — a direct consequence of its institutions, visible on the credit-spread chart.

### Petrarch — the fuel state
Enormous fuel reserves, tiny population, high state ownership, aggressive sovereign accumulation.
**Expected:** Dutch disease. Fuel export revenue appreciates its currency, its non-fuel sectors become
uncompetitive and shrink, and its GDP tracks the fuel price. Nothing in the code implements Dutch disease;
if it appears, it appears because the mechanism is real.

### Kaigo — the workshop
No natural resources whatsoever. Highest initial skill, heaviest Training and Maintenance consumption,
lowest time preference (highest savings rate → cheapest domestic capital). **Expected:** imports raw,
exports Parts and services, becomes the capital exporter and probably the creditor of the world.

### Marisol — the entrepôt
Central geography — lowest average distance to all others, so its Haulage service is structurally cheapest.
Small industry, deep Finance sector, high institutional quality. **Expected:** becomes the trade hub, and is
the most likely currency to win **reserve status** endogenously (most pairs route through it because its FX
books are deepest because its trade is most diversified). Worth watching whether it actually does.

**Geography.** A 5×5 symmetric distance matrix drives haulage requirements, producing a gravity structure in
the trade flows for free. Fit a gravity regression on the output as a validation check (§14).

---

## 7. Agents

### 7.1 Individuals — 5 000 at start, structure-of-arrays

Stored as parallel numpy arrays, never as Python objects, because 5 000 × 2 600 ticks of attribute access
would dominate the runtime. One row per person:

`country, age, sex, skill, health, hours_available, employer_id, household_id, time_preference,
risk_tolerance, wealth_goods[5], wealth_currency[5], claim_slots[K], alive`

Life cycle: born → dependent → enters labour force → works, earns, consumes, saves, may found or join a
household → skill grows with Training and job experience, decays with idleness → ages → dies. Birth hazard
is a function of household food security, wealth and mother's age; death hazard of age, health and
cumulative nutrition. **Population growth is therefore an economic outcome**, and a country can genuinely
Malthus itself into stagnation.

Migration (optional, Milestone 9): people move toward higher real wages net of a mobility cost. Turning it
on is a great experiment because it should compress cross-country wage differentials.

### 7.2 Households
Groups of individuals pooling a budget. They supply labour to the labour book, demand the consumption
basket, hold precautionary savings, and choose a portfolio across goods, currency and claims. Their
aggregate time preference *is* the supply side of the credit market — the interest rate emerges from it.

### 7.3 Firms
2–4 per sector per country initially (~120 total), each with: installed capital, inventory, a technology
draw, a learned markup, a cash/goods balance and a debt stack. They plan output from expected demand,
bid for labour and inputs, ask for output, invest in Parts when expected return exceeds the market discount
rate on their own debt, borrow by issuing claims, and **go bankrupt** when they cannot meet a maturity.
Entry: profitable sectors attract new firms funded by household savings. Exit: bankruptcy liquidates capital
into the market. Entry/exit is what keeps markups from ratcheting up forever.

### 7.4 States
Tax (a rate is a policy, not a price), spend on public Training and Haulage infrastructure, set tariffs,
issue sovereign claims, and hold reserves. Petrarch's state additionally owns the fuel sector directly.
States differ in *policy rules*, which is a fifth axis of country divergence.

### 7.5 Warehouses / banks
Emergent, not pre-placed. Any Finance firm with enough capital can open a warehouse (§3.4). Reserve ratio is
learned. Runs are possible. Failure is possible and cascades.

---

## 8. Market microstructure

### 8.1 The book

`OrderBook` supports: limit orders, market orders, partial fills, cancel, time-in-force expiry, price–time
priority, and a **two-leg atomic order type** used by creditor swaps and FX triangular arbitrage. Internally:
two heaps (bids max, asks min) plus a dict from order-id to node for O(1) cancel. It records a trade tape,
depth snapshots, VWAP, spread, and realised volatility.

Books in the system:

- **Barter pair books**, 10 per venue, Phase 0 only
- **Goods books**, 5 goods × 5 venues, quoted in local currency once currency exists
- **Service books**, 5 services × 5 venues, non-storable
- **Labour books**, 1 per country (segmented by skill tier) → the wage is emergent
- **FX books**, 10 ordered pairs
- **Credit books**, bucketed by `(issuer_credit_class, maturity ∈ {1,4,16,64}, denomination)` → yields
- **Equity books**, one per firm, thin by design → this is where bubbles can form
- **Swap book**, two-leg claim-for-claim with a cash adjustment leg

That is roughly 120 live books. Each is small; total memory is trivial.

### 8.2 Micro-rounds

Within one tick the engine runs `M` micro-rounds (default 4). Each micro-round lets every agent revise and
submit to every relevant book. This matters because an importer must be able to (1) sell output, (2) buy FX
with the proceeds, (3) buy the import — a sequence that needs multiple passes within one tick. It also
generates intra-tick price paths, which is what makes candlestick charts meaningful.

---

## 9. Debt, swaps and the emergent interest rate

### 9.1 The Claim

```
Claim(id, issuer, holder, face, denomination, maturity_tick, collateral_liens, covenant, origination_tick)
```

Issued by *selling* it: a firm posts "I will deliver 100 units at tick T" as an ask; buyers bid a present
quantity. The clearing price `P < face` implies a yield `y = (face/P)^(1/(T−t)) − 1`. **There is no interest
rate parameter anywhere in the codebase.** The yield curve is read off the four maturity buckets; the credit
spread is the difference between issuer classes at the same maturity.

### 9.2 Secondary market and creditor swaps

Claims are tradeable, so a creditor is never locked in. Two mechanisms:

- **Outright sale** into the bucket book.
- **Creditor swap** — an atomic two-leg trade exchanging claim A for claim B plus a cash adjustment.
  Demand for swaps is real, not decorative: every agent has a **per-issuer exposure cap** proportional to its
  own capital, so a lender that has become concentrated in one issuer must diversify or stop lending. This
  produces a genuine swap market with its own pricing of relative credit risk.

### 9.3 Multilateral netting

Each settlement tick, the **Finance** service runs a clearing pass over the obligation graph: find cycles
(Tarjan SCC, then greedy cycle cancellation on the minimum edge within each SCC), cancel the minimum
obligation around each cycle. Real effect: settlement demand for money drops sharply, visible as a fall in
required money balances at unchanged trade volume. Netting efficiency is a chart.

### 9.4 Default and cascades

Failure to deliver at maturity → collateral liquidated into the spot book → the fire sale moves the price →
other agents holding that collateral are marked down → their own covenants breach → cascade. Recovery rate
depends on the country's institutional quality, which is what makes Verdania's spreads structurally wide.
A `config.CIRCUIT_BREAKER` (liquidation rate-limiting) exists so that a runaway cascade is a *studied*
outcome rather than an every-run crash.

---

## 10. The tick

Order matters enormously for reproducibility and for economic sense. One tick:

| # | Stage | What happens |
|---|---|---|
| 1 | **Nature** | Deposit depletion, land regeneration, capital depreciation (modulated by Maintenance bought last tick), harvest/weather shock draw, fuel-field decline. |
| 2 | **Demography** | Aging, birth draws, death draws, household formation and dissolution, optional migration. |
| 3 | **Information** | Agents read the tick t−1 public tape: last prices, depth, fill rates, default events. Beliefs update (EWMA on prices, salability, credit scores). *No agent sees true state.* |
| 4 | **Planning** | Firms set target output and input demand; households set consumption/savings split and labour supply; states set tax/spend/tariff; banks set reserve target. |
| 5 | **Labour market** | Labour-hour books clear. Wages emerge. Employment is assigned. |
| 6 | **Micro-rounds ×M** | Goods books, service books, FX books and credit books all take orders and match, repeatedly. Services face an end-of-tick perish deadline and discount into it. |
| 7 | **Production** | Inputs consumed, outputs created (with per-sector lags), capacity constraints binding, yields realised. |
| 8 | **Settlement** | Physical delivery (Haulage consumed for cross-border), claim maturities paid, netting pass, defaults triggered, collateral liquidated. |
| 9 | **Consumption** | Households eat; health and skill update; unmet subsistence recorded. |
| 10 | **Accounting** | Double-entry balance sheets close, national accounts computed, conservation assertions run (debug mode). |
| 11 | **Statistics + logging** | Metrics computed, ring buffers appended, run log written every `LOG_EVERY` ticks. |

Stages 5, 6 and 8 are the expensive ones and are the C++ targets.

---

## 11. Performance and the C++ layer

### 11.1 The budget

5 000 individuals + ~1 500 households + ~120 firms + 5 states + banks, over 2 600 ticks, with 4 micro-rounds
and ~120 books. Naïve per-agent Python object code lands around 10–60 minutes per run — fine for batch,
useless for a live dashboard. Targets:

| Path | Target throughput | Use |
|---|---|---|
| Pure Python (no numpy) | ≥ 0.5 ticks/s | correctness reference, CI |
| numpy SoA | ≥ 8 ticks/s | usable live dashboard |
| numpy + C++ DLL | ≥ 40 ticks/s | comfortable live dashboard, batch sweeps |

### 11.2 Why a C-ABI DLL and not pybind11

This machine has **MinGW g++ 15.2 but no MSVC**. CPython 3.11 on Windows is MSVC-built, so a Python
extension module compiled with MinGW has to match the MSVC C runtime and the CPython ABI — historically
fragile and a bad thing to depend on. The robust alternative: compile a plain shared library that **exposes
only `extern "C"` functions over flat arrays and primitive types**, with no Python headers involved at all,
and call it from `ctypes`. numpy arrays pass through as raw pointers via `arr.ctypes.data_as(...)`, which is
zero-copy. This is boring, portable and cannot break on a CPython upgrade.

Build flags: `-O3 -march=native -ffast-math -fno-exceptions -static-libgcc -static-libstdc++ -shared`.
Static-linking the runtimes means the DLL has no MinGW dependencies on the load path.
`-fopenmp` optional for parallel micro-rounds; keep it behind a build flag since it drags in libgomp.

### 11.3 What actually goes into C++

Ranked by measured payoff — **do not port anything until `bench.py` says it is hot**:

1. **Matching engine** (`book.cpp`) — millions of order insertions and matches per run. Biggest single win.
2. **Individual decision kernel** (`agents.cpp`) — 5 000 agents × 4 micro-rounds × 2 600 ticks. Pure SoA
   arithmetic over flat arrays; ideal for the C side.
3. **Netting** (`netting.cpp`) — Tarjan SCC + cycle cancellation on a graph with thousands of edges.
4. **Demography** (`demog.cpp`) — vectorised hazard draws.

Everything structural (firm strategy, policy, money emergence logic, statistics) stays in Python where it is
readable and easy to change. The C layer is deliberately dumb.

### 11.4 Determinism across both paths — the non-negotiable

Same seed must give the same run whether the DLL is loaded or not.

- **One RNG implementation, reimplemented identically in both languages.** PCG64 with explicit 64-bit
  arithmetic. `tests/test_rng_parity.py` draws 1 000 000 values from each and asserts exact equality.
- **Named streams.** `rng.stream("demography.birth")`, `rng.stream("firm.tech")` etc., each seeded by
  `hash(name) ^ world_seed`. Adding a new consumer of randomness must never shift an existing stream.
- **No floating-point reassociation.** Do not use `-ffast-math` on any function whose result feeds a
  comparison that changes control flow. In practice: compile `agents.cpp` and `book.cpp` **without**
  `-ffast-math`; reserve it for pure statistics kernels. *(This overrides the flag list above where they
  conflict — correctness wins.)*
- **Deterministic iteration order everywhere.** No `set` iteration, no dict-ordering assumptions across
  versions, no unordered parallel reduction. If OpenMP is enabled, only for embarrassingly parallel loops
  with per-index independent writes.
- **Parity test in CI:** run 200 ticks both ways, hash the full world state each tick, assert the hash
  sequences match. This test is the reason the C++ layer can be trusted at all.

---

## 12. The display

`matplotlib` with `FuncAnimation`, one figure, a `GridSpec` layout, dark theme, one signature colour per
country used consistently in every panel.

### 12.1 Country cards (top strip, five of them)

Each card is a compact mini-panel: country name and colour, population with trend arrow, real GDP, GDP/capita,
capital stock, the currency's name and current index level, top export and top import, current-account
balance, unemployment, and a small sparkline of real GDP. Colour-coded stress indicators: famine risk,
bank-run risk, sovereign-stress, depletion warning.

### 12.2 Chart wall (selectable, tabbed by keyboard)

| Panel | Shows | Why it earns its place |
|---|---|---|
| **Price candlesticks** | OHLC per tick for the selected good in the selected venue | the core "the order book made this" evidence |
| **Order-book depth ladder** | live bid/ask depth for the selected book | shows liquidity, spread, and thin-book pathology |
| **Real GDP (5 lines)** | growth and divergence | the headline "growing economies" chart |
| **Money emergence** | trade-leg share of each good over time, tipping point marked | proves money emerged rather than being declared |
| **Barter search cost** | labour-hours lost to failed search | the drop when money appears is the payoff shot |
| **FX matrix** | 10 pair rates, plus a heatmap of the 5×5 rate table | plus a triangular-consistency residual trace |
| **Yield curve + spreads** | curve per country per maturity bucket; spread by credit class | the emergent interest rate |
| **Trade flows** | 5×5 chord/heatmap of bilateral trade by value | gravity structure becomes visible |
| **Current account / NIIP** | balances and cumulative net foreign asset positions | who is the creditor of the world |
| **Wealth distribution** | Lorenz curve + Gini per country, and the population pyramid | the individual-agent layer paying off |
| **Sector output & inventory** | production and stocks per good per country | inventory cycles |
| **CPI & money supply** | inflation vs. money growth, and velocity | quantity theory as an *outcome*, not an input |
| **Bank health** | reserve ratios, receipts outstanding, redemption pressure | run risk building visibly |
| **Event ticker** | scrolling log: money emerged, bank suspended, firm failed, default cascade, deposit exhausted | narrative thread through the run |

### 12.3 Controls
Space = pause/resume, `→` = single tick, `+`/`−` = speed, `1`–`5` = focus country, `q`/`w` = cycle good,
`Tab` = cycle chart page, `s` = save snapshot PNG + state dump.

### 12.4 Rendering cost
Render every `RENDER_EVERY` ticks (default 5) with blitting on. All series come from pre-allocated numpy
ring buffers; no per-frame list growth. The simulation runs on its own thread with the UI reading a
double-buffered snapshot, so a slow frame never stalls the economy.

---

## 13. Coding tasks

Ordered by dependency. Each task states **what**, **why**, and **done when**. Sizes: S ≈ under an hour,
M ≈ a few hours, L ≈ a day, XL ≈ multi-day.

### Milestone 0 — Foundations

**T0.1 — Project skeleton and dependencies** · S · `requirements.txt`, package dirs, `__init__.py`
Create the tree from §2. `pip install numpy matplotlib`. Add `scripts/run.py` as a stub that imports the
package and exits 0.
*Done when:* `python -c "import mercator"` works and `pip list` shows numpy + matplotlib.

**T0.2 — Deterministic RNG with named streams** · M · `mercator/rng.py`
Implement PCG64 in explicit 64-bit Python integer arithmetic (masked, not relying on numpy's generator, so
the C++ port can match exactly). API: `Rng(seed)`, `.stream(name) -> Rng`, `.uniform()`, `.normal()`,
`.exponential()`, `.choice(weights)`, `.poisson(lam)`. Stream seeding = `splitmix64(seed ^ fnv1a(name))`.
*Why:* every later guarantee about reproducibility rests on this file. Build it first, freeze it.
*Done when:* `tests/test_rng.py` pins the first 20 outputs of three named streams as literals.

**T0.3 — Typed ids and enums** · S · `mercator/ids.py`
`CountryId`, `GoodId`, `ServiceId`, `AgentId`, `FirmId`, `BookId`, `ClaimId` as `NewType(int)`; `Good` and
`Service` as `IntEnum` so they index numpy arrays directly.
*Done when:* enums index arrays without conversion.

**T0.4 — Configuration and country archetypes** · M · `mercator/config.py`
Frozen dataclasses: `GoodSpec` (recipe coefficients, decay, bulk, divisibility), `ServiceSpec`,
`CountrySpec` (endowments, fertility, initial population, skill distribution parameters, initial capital,
institution quality, time preference, policy rule parameters), `WorldConfig` (seed, n_ticks, micro_rounds,
money_mode, circuit_breaker, log_every, render_every).
**Enforce the no-price rule here:** add `tests/test_no_price_literals.py` that greps the whole package for
suspicious monetary constants and fails the build if a price-dimensioned parameter appears in config.
*Done when:* all five archetypes from §6 are expressed purely in physical/dimensionless parameters.

**T0.5 — World container** · M · `mercator/world.py`
Owns: config, rng, tick counter, all agent arrays, all books, all claims, the tape, the stats buffers.
Provides `World.snapshot()` → a hashable state digest used by the parity test, and `World.checkpoint()` /
`World.restore()` for replay.
*Done when:* an empty world constructs, snapshots, and round-trips through checkpoint/restore.

### Milestone 1 — The order book

**T1.1 — `OrderBook` core** · L · `mercator/book.py`
Limit and market orders, partial fills, cancel, price–time priority, TIF expiry. Two heaps plus an
id→node dict for O(1) cancel; lazy deletion of cancelled nodes on pop. Emits `Trade` records.
*Why:* this class is the single source of every price in the project. It deserves the most careful tests.
*Done when:* `tests/test_book.py` covers: crossing, partial fill, price priority, time priority at equal
price, cancel-then-no-fill, market order sweeping multiple levels, market order with insufficient depth,
self-trade prevention, and expiry.

**T1.2 — Book analytics** · M · `mercator/book.py`
`best_bid`, `best_ask`, `spread`, `mid` (undefined when a side is empty — must return `None`, never a
default number), `depth(n_levels)`, `vwap(window)`, `ohlc(tick)`, `realised_vol`.
*Critical:* `mid` returning `None` on an empty book is what forces the rest of the code to handle "no price
exists yet" honestly instead of silently inventing one.
*Done when:* an empty book yields `None` everywhere and no caller crashes.

**T1.3 — Two-leg atomic orders** · M · `mercator/book.py`
An order type that executes both legs or neither, used by creditor swaps (§9.2) and triangular FX arbitrage.
*Done when:* a test proves a partially-fillable two-leg order does not execute one leg alone.

**T1.4 — Trade tape and ring buffers** · M · `mercator/tape.py`
Pre-allocated numpy ring buffers for every logged series, plus an append-only event log (`MONEY_EMERGED`,
`BANK_SUSPENDED`, `FIRM_FAILED`, `DEFAULT_CASCADE`, `DEPOSIT_EXHAUSTED`, …) with tick, country, and payload.
*Done when:* 10 000 ticks of logging allocates no new memory after warm-up.

### Milestone 2 — The real economy

**T2.1 — Recipe graph and the real-cost fixed point** · L · `mercator/goods.py`
Encode the §4 recipes as an input-coefficient matrix `A` (per country, since technology differs) and a labour
vector `l`. Solve `x = Ax + l` by Jacobi iteration with a convergence check and a hard failure if the system
is not productive (spectral radius ≥ 1 means the economy cannot reproduce itself — a legitimate and
interesting failure that must be reported, not silently clamped).
*Why:* this is the mechanism that makes the brief's "prices emerge from production methods" literally true.
*Done when:* a unit test with a hand-computed 2-good circular example matches the analytic answer, and the
5-good system converges in under 15 sweeps.

**T2.2 — Geography and haulage requirement** · S · `mercator/geography.py`
Symmetric 5×5 distance matrix; `haulage_units(good, from, to)` = bulk × distance. Marisol must come out
lowest on average distance.
*Done when:* the matrix satisfies the triangle inequality and Marisol's row mean is the minimum.

**T2.3 — Population SoA and initialisation** · L · `mercator/population.py`
Allocate the individual arrays from §7.1 for 5 000 people split unevenly across countries. Draw age from a
country-specific age structure, skill from a country-specific lognormal, time preference from a country-
specific beta. Provide `add_person`, `kill_person`, and a free-list so arrays can grow without reallocating
every tick.
*Done when:* initial population totals 5 000, per-country splits match the archetypes, and array growth to
20 000 people is tested.

**T2.4 — Demography** · L · `mercator/population.py`
Age increment, birth hazard `f(household food security, wealth, mother's age)`, death hazard
`f(age, health, cumulative nutrition)`, household formation/dissolution.
*Why:* this is what makes "growing economies" a real outcome rather than a trend line.
*Done when:* with abundant food a population grows at a plausible rate; with a food cutoff it declines; both
are deterministic under a fixed seed.

**T2.5 — Household formation and preferences** · M · `mercator/households.py`
Stone–Geary utility with a Grain subsistence floor; a nested CES aggregator over the remaining goods.
`mrs(basket, i, j)`, `demand_plan(basket, budget_in_goods)`.
*Done when:* MRS for Grain diverges as the basket approaches the subsistence floor (test the asymptote).

**T2.6 — Firms and production** · L · `mercator/firms.py`, `mercator/production.py`
Firm state, capacity from installed Parts, production lags, input consumption, output creation, yield shock.
Adaptive markup learned from fill rate. Investment rule comparing expected marginal return to the market
discount on the firm's own debt (once credit exists; before that, a physical payback-period rule).
*Done when:* a single-firm, single-good sandbox produces, sells, invests and grows over 200 ticks.

**T2.7 — Services with perishable capacity** · M · `mercator/services.py`
Capacity generated per tick from inputs; unsold capacity destroyed at end of tick; end-of-tick discounting
behaviour in the micro-round loop.
*Done when:* a test shows service prices decay across micro-rounds within a tick when supply exceeds demand,
and that unsold capacity does not carry over.

**T2.8 — Labour market** · M · `mercator/labor.py`
Labour-hour books per country per skill tier. Households ask (reservation wage from the marginal disutility
of work vs. marginal utility of consumption — a real ratio, not a number); firms bid from the marginal
product of labour. Wage is the clearing price.
*Done when:* the wage responds correctly to a productivity shock and to a labour-supply shock, in the right
directions, with no wage constant anywhere in the file.

### Milestone 3 — Barter and first price discovery

**T3.1 — Pair books** · M · `mercator/barter.py`
Ratio-quoted books for all 10 storable-good pairs per venue, built on `OrderBook` with the price field
reinterpreted as an exchange ratio.
*Done when:* two agents with complementary endowments trade and the realised ratio lands between their two
reservation ratios.

**T3.2 — Reservation-ratio generation** · L · `mercator/barter.py`, `firms.py`, `households.py`
Wire T2.1 (seller real cost + markup) and T2.5 (buyer MRS) into actual pair-book orders.
*Why:* **this is the task that satisfies "no explicit first price."** Review it specifically for hidden
constants.
*Done when:* a fresh world with zero price history produces its first trade, and the assertion
"no price existed before tick of first trade" holds.

**T3.3 — Search friction and scarce attention** · M · `mercator/barter.py`
Per-agent market-visit budget, liquidity-belief-weighted book selection, labour-hours consumed by failed
search, and the aggregate `barter_search_cost` metric.
*Done when:* total output is measurably lower with friction on than off, and the cost metric is charted.

**T3.4 — Salability tracking** · M · `mercator/money.py`
Private per-agent `S_c` estimates updated from own fills plus the public tape, using the §3.3 formula.
*Done when:* `S_metal` rises when metal books deepen, and salability estimates differ across agents.

### Milestone 4 — Money emerges

**T4.1 — Indirect exchange acceptance rule** · L · `mercator/money.py`
The accept-for-resale decision from §3.3, including the search-cost comparison and the discount factor.
*Why:* the single most important behavioural rule in the project; money exists or does not exist because of it.
*Done when:* in a controlled 2-good test with one artificially liquid good, agents demonstrably accept the
liquid good without wanting it.

**T4.2 — Emergence detection and instrumentation** · M · `mercator/money.py`
`money_share(c)` per country and globally; tipping detection (>0.5 sustained 20 ticks); `MONEY_EMERGED` event.
*Done when:* a full run reports a winner, and a seed sweep shows the winner is *not always the same good*.

**T4.3 — Emergence tuning and the mode switch** · L · calibration work
Sweep the weights `w1..w4`, the attention budget and the discount factor until `emergent` mode tips within a
reasonable fraction of the run in most seeds. Implement `assisted` and `seeded` fallbacks (§3.7).
*Why:* this is the highest-risk task in the plan; budget real time for it and keep the fallbacks working
throughout so nothing downstream is ever blocked.
*Done when:* ≥ 70 % of seeds tip in `emergent` mode before tick 800, and all three modes run end-to-end.

### Milestone 5 — Credit

**T5.1 — `Claim` and primary issuance** · L · `mercator/credit.py`
The claim object, issuance as an ask into a bucket book, clearing price → implied yield. Exposure caps per
issuer per holder.
*Done when:* a firm raises present goods against a future promise and the implied yield is computed from the
clearing price alone — with no rate parameter in the file.

**T5.2 — Bucketing, yield curve, credit classes** · M · `mercator/credit.py`
Bucket by `(credit_class, maturity ∈ {1,4,16,64}, denomination)`. Credit class from public default history.
Extract per-country yield curves and per-class spreads.
*Done when:* Verdania's spread exceeds Ferrum's *without* any parameter saying so — purely via realised
recovery rates.

**T5.3 — Secondary market and creditor swaps** · L · `mercator/credit.py`
Outright resale plus the atomic two-leg swap (T1.3). Swap demand driven by exposure caps.
*Done when:* a concentrated lender diversifies via swaps rather than stopping lending, and the swap tape is
non-empty in a full run.

**T5.4 — Multilateral netting** · L · `mercator/netting.py`
Build the obligation graph each settlement tick; Tarjan SCC; greedy min-edge cycle cancellation; report
`netting_efficiency = cancelled / gross`.
*Done when:* a hand-built 3-cycle test cancels exactly the minimum edge, and a full run shows a measurable
drop in settlement money demand once netting is active.

**T5.5 — Default, collateral and cascades** · L · `mercator/settlement.py`
Maturity failure → liquidation into the spot book → price impact → mark-to-market on other holders →
covenant breach → cascade. Recovery rate from institutional quality. Circuit breaker.
*Done when:* a forced-default test produces a cascade, and enabling the circuit breaker demonstrably damps it.

### Milestone 6 — Currency, banking, FX

**T6.1 — Warehouse receipts** · L · `mercator/banks.py`
Deposit → receipt issuance → redemption. Adoption gated on a *computed* transaction-cost comparison against
using the commodity directly.
*Done when:* receipts are adopted for long-distance trade first (where haulage cost is highest) — that
ordering is a prediction of the model and a good test.

**T6.2 — Fractional reserve and the learned reserve ratio** · L · `mercator/banks.py`
Lending against reserves; reserve target learned from realised redemption volatility vs. profit; endogenous
money supply; measured money multiplier.
*Done when:* money supply expands endogenously and the multiplier is an output, not an input.

**T6.3 — Runs, suspension and fiat birth** · L · `mercator/banks.py`, `mercator/money.py`
Redemption pressure, run dynamics, suspension of convertibility, transition to floating fiat. Emit
`BANK_SUSPENDED` and `CURRENCY_FLOATED`.
*Done when:* at least one country floats in a default run, and the five currencies have distinguishable
birth histories.

**T6.4 — FX pair books** · L · `mercator/fx.py`
Ten ordered pair books. Import settlement requires the exporter's currency, creating real FX demand.
*Done when:* an importer completes sell → FX → buy within one tick across micro-rounds.

**T6.5 — Arbitrage agents** · M · `mercator/fx.py`
Triangular arbitrage across the 10 books, plus metal-content arbitrage while convertibility holds.
*Done when:* the triangular-consistency residual stays small and visibly widens during a crisis — the
residual itself becomes a stress indicator on the dashboard.

### Milestone 7 — States and policy

**T7.1 — Taxation and spending** · M · `mercator/states.py`
Tax rules (rates are policy parameters, which is legitimate), public Training and Haulage provision, budget
constraint, sovereign claim issuance.
*Done when:* a state runs a deficit, funds it in the credit market at an emergent yield, and can be
downgraded by its own default history.

**T7.2 — Tariffs and trade policy** · M · `mercator/states.py`
Ad valorem tariffs on imports at the venue boundary; retaliation rule.
*Done when:* raising a tariff visibly redirects trade flows in the chord chart.

**T7.3 — Petrarch's state-owned fuel sector** · S · `mercator/states.py`
State ownership of fuel firms; sovereign wealth accumulation in foreign claims.
*Done when:* Petrarch accumulates a foreign asset position tracking the fuel price.

### Milestone 8 — Accounting and statistics

**T8.1 — Double-entry balance sheets** · L · `mercator/accounts.py`
Every agent gets assets/liabilities/equity. Every transaction posts two entries.
*Why:* this is the strongest possible correctness check on the whole simulation — if the books balance, the
plumbing is right.
*Done when:* a full run ends with every balance sheet balancing to floating-point tolerance and a global
`Σ assets − Σ liabilities = Σ equity` identity holding each tick.

**T8.2 — National accounts** · M · `mercator/accounts.py`
Real and nominal GDP (production, income and expenditure approaches — they must agree), consumption,
investment, government, net exports, current account, NIIP.
*Done when:* the three GDP approaches agree to tolerance; disagreement is a bug hunt, not a rounding excuse.

**T8.3 — Metrics library** · M · `mercator/stats.py`
CPI from an emergent basket, inflation, money velocity, Gini, Lorenz points, terms of trade, HHI
concentration, unemployment, capacity utilisation, netting efficiency, barter search cost, money share,
triangular FX residual, depletion fraction.
*Done when:* every panel in §12.2 has its series available from this module.

### Milestone 9 — The dashboard

**T9.1 — Theme and layout** · M · `mercator/ui/theme.py`, `ui/dashboard.py`
Dark palette, one signature colour per country used everywhere, `GridSpec` skeleton, figure assembly.
*Done when:* the empty dashboard renders at a sensible size with all panel slots outlined.

**T9.2 — Country cards** · L · `mercator/ui/cards.py`
The five compact cards from §12.1 including sparklines and stress indicators.
*Done when:* cards update live and stress indicators light up under a forced famine and a forced bank run.

**T9.3 — Core panels** · XL · `mercator/ui/panels/`
One module per panel from the §12.2 table. Build in this order: real GDP → price candlesticks → depth ladder
→ money emergence → FX matrix → yield curve → trade flows → wealth distribution → the rest.
*Done when:* every panel in the table renders from live data with correct axes and units.

**T9.4 — Animation, threading and controls** · L · `mercator/ui/dashboard.py`, `ui/controls.py`
Simulation on a worker thread, double-buffered snapshot for the UI, `FuncAnimation` with blitting, the §12.3
key bindings.
*Done when:* a 2 600-tick run animates without stalling, pause/step/speed work, and a slow frame never
blocks the simulation thread.

**T9.5 — Event ticker** · M · `mercator/ui/panels/ticker.py`
Scrolling narrative log of significant events with colour by severity.
*Done when:* a full run produces a readable story: money emerged → banks opened → credit expanded → a bank
suspended → a cascade → recovery.

**T9.6 — Replay mode** · M · `scripts/replay.py`
Load a saved run log and drive the same dashboard from it, with a scrub bar.
*Done when:* a replayed run is visually identical to the live run that produced it.

### Milestone 10 — C++ acceleration

**T10.1 — Benchmark harness first** · M · `scripts/bench.py`
Per-stage timing with `perf_counter`, plus a cProfile pass, reporting the top hotspots per tick stage.
*Why:* nothing gets ported before this file says it is worth porting. Guessing at hotspots is how this kind
of project wastes a week.
*Done when:* a run prints a per-stage time breakdown and identifies the top 10 functions.

**T10.2 — C ABI surface and DLL loader** · M · `native/api.h`, `mercator/native.py`
Define every exported function as `extern "C"` over flat arrays and primitives. `native.py` locates the DLL,
probes an ABI version symbol, and falls back to pure Python if the DLL is missing, stale or mismatched.
*Done when:* deleting the DLL changes only speed, never behaviour or output.

**T10.3 — Build scripts** · S · `build_native.ps1`, `build_native.sh`, `native/Makefile`
MinGW g++, `-O3 -march=native -static-libgcc -static-libstdc++ -shared`. **No `-ffast-math` on `book.cpp` or
`agents.cpp`** (§11.4). Embed an ABI version constant.
*Done when:* one command produces `mercator_native.dll` and the loader picks it up.

**T10.4 — PCG64 in C++ with a parity test** · M · `native/rng.cpp`, `tests/test_rng_parity.py`
Bit-exact match with `mercator/rng.py`.
*Done when:* 1 000 000 draws from three named streams match exactly.

**T10.5 — Matching engine in C++** · XL · `native/book.cpp`
Port `OrderBook` behind the C ABI. Flat arena of order nodes, index heaps, id→slot map. Behaviour must match
the Python reference exactly, including tie-breaking.
*Done when:* the full `tests/test_book.py` suite passes against the C++ engine unchanged, plus a randomised
differential test of 1 000 000 operations comparing both engines step by step.

**T10.6 — Individual decision kernel in C++** · XL · `native/agents.cpp`
SoA arithmetic over the population arrays for the per-micro-round agent decisions.
*Done when:* the state-hash parity test over 200 ticks passes.

**T10.7 — Netting and demography in C++** · L · `native/netting.cpp`, `native/demog.cpp`
Port only if T10.1 still shows them hot after T10.5 and T10.6.
*Done when:* parity holds and the benchmark shows a real gain; otherwise deliberately skip and document why.

**T10.8 — Full-run parity test** · M · `tests/test_native_parity.py`
Hash the whole world state each tick for 200 ticks, both paths, assert identical sequences.
*Why:* this test is the entire justification for trusting the C++ layer. Treat a failure as a release blocker.
*Done when:* it passes in CI on both paths.

### Milestone 11 — Validation, experiments, polish

**T11.1 — Conservation and invariant sweep** · M · `tests/test_invariants.py`
Goods conserved, money conserved, balance sheets balance, no negative inventories, no orphaned claims, no
double-spent collateral. Run every tick under `--debug`.
*Done when:* a 2 600-tick run passes with zero violations.

**T11.2 — Emergence validation suite** · L · `tests/test_emergence.py`
Assert the phenomena the design predicts, across a seed sweep: money emerges; a yield curve forms with a
positive-sloped average; Verdania's spread exceeds Ferrum's; trade flows fit a gravity relationship in
distance; Petrarch shows a real-appreciation/non-fuel-contraction correlation; Kaigo accumulates a positive
NIIP. Report each as pass/fail with the measured statistic.
*Why:* this suite is how we distinguish "it runs" from "it works". It is also the most interesting output of
the whole project.
*Done when:* the suite runs over ≥ 20 seeds and reports a stability rate per phenomenon.

**T11.3 — Scenario / shock harness** · M · `scripts/batch.py`
Injectable shocks: harvest failure, fuel-field collapse, tariff war, bank run, sovereign default, deposit
exhaustion. Each shock is a dated event applied to the world.
*Done when:* each shock runs and its dashboard signature is documented in the README.

**T11.4 — Seed sweep and outcome atlas** · M · `scripts/batch.py`
Run 50 seeds headless in parallel across the 16 cores; summarise the distribution of outcomes: which good
became money, which currency became reserve, which country ended richest, crisis frequency.
*Done when:* a summary table and a set of distribution plots are produced.

**T11.5 — README and interpretation guide** · M · `README.md`
Quickstart, what each panel means, what to look for, the list of emergent phenomena with example screenshots.
*Done when:* someone who has not read `plan.md` can run it and understand what they are looking at.

**T11.6 — Performance pass** · M
Profile again post-C++, fix remaining hotspots, tune `RENDER_EVERY` and `micro_rounds` for a comfortable live
experience.
*Done when:* ≥ 40 ticks/s headless with the DLL and smooth live animation.

---

## 14. How we will know it actually works

Beyond unit tests, the model is validated by whether it reproduces regularities nobody coded:

| Prediction | Test |
|---|---|
| One good becomes money | trade-leg share > 0.5, sustained |
| Money reduces transaction costs | barter search cost falls sharply at the tipping tick |
| Yield curve slopes upward on average | mean 64-tick yield > mean 1-tick yield |
| Weak institutions ⇒ wide credit spreads | Verdania spread > Ferrum spread, no parameter says so |
| Trade follows gravity | log(trade) regressed on log(GDP·GDP) and log(distance) gives the expected signs |
| Resource exporters catch Dutch disease | Petrarch: fuel price ↑ correlates with real appreciation and non-fuel output ↓ |
| Savers become creditors | Kaigo's NIIP positive and rising |
| Comparative advantage without being told | each country's export mix aligns with its endowment |
| Quantity theory holds loosely | long-run inflation correlates with money growth minus real growth |
| Inventory cycles exist | autocorrelation structure in sector output at business-cycle frequencies |

If most of these hold, the simulation is genuinely modelling an economy and not just animating parameters.

---

## 15. Risks and mitigations

| # | Risk | Severity | Mitigation |
|---|---|---|---|
| R1 | Money never emerges — barter is a stable trap | **High** | `MONEY_MODE` ladder (§3.7); build `seeded` mode early so Milestones 5–9 are never blocked by Milestone 4. |
| R2 | Prices diverge or collapse; hyperinflation every run | High | Adaptive markups bounded by entry/exit; conservation assertions; a diagnostics mode that dumps the full book state at the divergence tick. |
| R3 | Default cascades end every run in a crash | Medium | Circuit breaker; liquidation rate limits; recovery-rate calibration. Some crises are *desirable* — the goal is a distribution of outcomes, not zero crises. |
| R4 | Too slow for a live dashboard | Medium | numpy SoA from the start; C++ layer; render decimation; run the sim on a worker thread. |
| R5 | C++ and Python diverge subtly | **High** | T10.8 full-run parity test as a release blocker; no `-ffast-math` in control-flow-relevant code; single shared RNG spec. |
| R6 | MinGW/CPython ABI trouble | Medium | Avoided entirely by the C-ABI + `ctypes` design (§11.2). Never link against `python311.lib`. |
| R7 | Complexity overwhelms the schedule | **High** | Strict milestone ordering; every milestone ends in something runnable; the dashboard can be built against a partially-complete economy. |
| R8 | Emergent phenomena are actually artefacts | Medium | T11.2 seed sweeps; ablation runs with mechanisms disabled to confirm the mechanism is really the cause. |

---

## 16. Suggested build order (pragmatic, not purist)

Milestones 0 → 1 → 2 give a working single-country real economy with order books and no money. That is
already a demo. Then take the **shortcut branch**: turn on `MONEY_MODE=seeded`, build Milestones 5–9 on top
(credit, banking, FX, states, statistics, dashboard) so you have a *complete, watchable simulation* early.
Only then come back and do Milestones 3–4 properly (barter and true money emergence) with the whole
apparatus already in place to observe them. This ordering means the riskiest research component is attempted
when you have the best possible instrumentation for it, and a failure there costs a feature rather than the
project.

---

## 17. Open questions for you

1. **Population scale.** Is 5 000 the global total (my assumption A1) or 5 000 *per country* (25 000 total)?
   Per-country is roughly 5× the cost and makes the C++ layer mandatory rather than optional.
2. **Run length.** Is ~50 simulated years right, or do you want centuries (deep demographic transitions,
   full resource exhaustion) or decades (tighter, more market-microstructure-focused)?
3. **Player interaction.** Should this be purely observational, or do you want to steer a country's policy
   (tariffs, taxes, rates) live from the dashboard? That is a meaningful extra milestone.
4. **Money-emergence effort budget.** How much time is Milestone 4 worth if `emergent` mode proves stubborn?
   My recommendation is the §16 ordering, which caps the downside.
5. **War, migration, technological change.** All three are natural extensions and all three are out of scope
   as written. Say the word on any of them and they become Milestone 12.
