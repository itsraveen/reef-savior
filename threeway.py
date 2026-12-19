import numpy as np
from reef import Reef
from belief import Belief
import planner, baseline, pilot

START, DENSITY, REEFS, DIVES = (2, 2), 10.0, 25, 6

def camp(fn, memory=False):
    tot = np.zeros(DIVES)
    for s in range(REEFS):
        r = Reef(density_per_ha=DENSITY, seed=s)
        b = Belief(r, expected_fish=r.n_fish_initial) if memory else None
        for d in range(DIVES):
            res = (planner.run_dive(r, b, start=START, seed=s*10+d) if memory
                   else fn(r, start=START, seed=s*10+d))
            tot[d] += res["caught"]
    return tot / REEFS

sw = camp(baseline.run_dive)
pl = camp(pilot.run_dive)
ou = camp(None, memory=True)

n_fish = int(round(DENSITY * 9))
print(f"\n  9 ha reef, {n_fish} fish, {DIVES} dives, {REEFS} reefs, detection 15.9%\n")
print("  dive            ", "  ".join(f"{i+1:>5}" for i in range(DIVES)), "    total")
for name, v in [("coverage sweep  ", sw), ("human pilot     ", pl), ("reef savior     ", ou)]:
    print(f"  {name}", "  ".join(f"{x:5.2f}" for x in v), f"   {v.sum():6.1f}")
print(f"\n  vs coverage sweep: {ou.sum()/sw.sum():.2f}x")
print(f"  vs human pilot:    {ou.sum()/pl.sum():.2f}x")
print(f"  pilot vs sweep:    {pl.sum()/sw.sum():.2f}x\n")
