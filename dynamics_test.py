"""The reef does not hold still. Does our advantage survive it?

Our edge comes from memory: we remember where we searched. If fish move
between dives that memory decays. If new fish keep arriving, a single pass
is hopeless and sustained search should matter more. Both effects are real;
this measures which dominates.
"""
from reef import Reef
from belief import Belief
import planner, baseline, pilot, identify

REEFS, DIVES, DENSITY, RECALL = 15, 6, 10.0, 240
START = (2, 2)


def run_dives(which, drift, recruit, seed):
    r = Reef(density_per_ha=DENSITY, seed=seed)
    b = Belief(r, expected_fish=r.n_fish_initial)
    ii = identify.make_identifier(seed=seed, threshold=0.80)
    mem, t, n = [], 0, 0
    for d in range(DIVES):
        if which == "sweep":
            res = baseline.run_dive(r, start=START, seed=seed * 10 + d)
        elif which == "operator":
            res = pilot.run_dive(r, start=START, seed=seed * 10 + d,
                                 prior_memory=mem)
            mem = res["path"][-RECALL:]
        else:
            res = planner.run_dive(r, b, start=START, seed=seed * 10 + d,
                                   identify=ii)
        t += res["caught"]; n += res["natives"]
        r.between_dives(sigma=drift, rate=recruit)
    return t, n, len(r.fish)


SCENARIOS = [
    ("static reef (what we had)",        0.0, 0.00),
    ("fish drift, no new arrivals",      2.0, 0.00),
    ("no drift, reef refills",           0.0, 0.06),
    ("drift and refill",                 2.0, 0.06),
    ("heavy drift and fast refill",      5.0, 0.12),
]

print(f"\n  {REEFS} reefs, {DIVES} dives, 90 lionfish to start\n")
print(f"  {'':<30} {'sweep':>7} {'operator':>9} {'ours':>7} {'x sweep':>8} "
      f"{'left on reef':>13}")
for label, drift, recruit in SCENARIOS:
    out = {}
    for which in ("sweep", "operator", "ours"):
        tot = rem = 0
        for s in range(REEFS):
            t, n, left = run_dives(which, drift, recruit, s)
            tot += t; rem += left
        out[which] = (tot / REEFS, rem / REEFS)
    sw, op, ou = out["sweep"][0], out["operator"][0], out["ours"][0]
    print(f"  {label:<30} {sw:>7.1f} {op:>9.1f} {ou:>7.1f} {ou/max(sw,1e-9):>8.2f} "
          f"{out['ours'][1]:>7.0f} vs {out['sweep'][1]:>3.0f}")
print()
