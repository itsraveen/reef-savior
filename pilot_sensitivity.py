"""How much does the pilot result depend on assuming zero memory between dives?

A real operator remembers something: "we did the north ledges last trip".
Test pilots with increasing cross-dive recall.
"""
import numpy as np
from reef import Reef
from belief import Belief
import planner, baseline, pilot

START, DENSITY, REEFS, DIVES = (2, 2), 10.0, 25, 6

def pilot_campaign(carry):
    """carry = fraction of this dive's searched cells remembered next dive."""
    tot = np.zeros(DIVES)
    for s in range(REEFS):
        r = Reef(density_per_ha=DENSITY, seed=s)
        memory = []
        for d in range(DIVES):
            res = pilot.run_dive(r, start=START, seed=s*10+d, prior_memory=memory)
            tot[d] += res["caught"]
            visited = res["path"]
            keep = int(len(visited) * carry)
            memory = (memory + visited)[-max(keep, 1):] if carry > 0 else []
    return tot / REEFS

sw = np.zeros(DIVES); ou = np.zeros(DIVES)
for s in range(REEFS):
    r = Reef(density_per_ha=DENSITY, seed=s)
    for d in range(DIVES):
        sw[d] += baseline.run_dive(r, start=START, seed=s*10+d)["caught"]
    r = Reef(density_per_ha=DENSITY, seed=s)
    b = Belief(r, expected_fish=r.n_fish_initial)
    for d in range(DIVES):
        ou[d] += planner.run_dive(r, b, start=START, seed=s*10+d)["caught"]
sw /= REEFS; ou /= REEFS

print(f"\n  coverage sweep     {sw.sum():6.1f}")
print(f"  reef savior        {ou.sum():6.1f}\n")
for carry in [0.0, 0.5, 1.0, 2.0]:
    p = pilot_campaign(carry)
    print(f"  pilot, {carry:>4.1f}x recall {p.sum():6.1f}   "
          f"ours is {ou.sum()/p.sum():.2f}x   "
          f"[{'  '.join(f'{x:4.1f}' for x in p)}]")
print()
