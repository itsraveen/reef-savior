"""Live-run risk with the corrected pilot: how often do we lose or tie?"""
import numpy as np
from reef import Reef
from belief import Belief
import planner, baseline, pilot

START, DENSITY, SEEDS, DIVES = (2, 2), 10.0, 40, 6
RECALL = 240

def campaign(s):
    r = Reef(density_per_ha=DENSITY, seed=s)
    bel = Belief(r, expected_fish=r.n_fish_initial)
    ours = sum(planner.run_dive(r, bel, start=START, seed=s*10+d)["caught"]
               for d in range(DIVES))
    r = Reef(density_per_ha=DENSITY, seed=s)
    sw = sum(baseline.run_dive(r, start=START, seed=s*10+d)["caught"]
             for d in range(DIVES))
    r = Reef(density_per_ha=DENSITY, seed=s); mem = []
    pl = 0
    for d in range(DIVES):
        res = pilot.run_dive(r, start=START, seed=s*10+d, prior_memory=mem)
        pl += res["caught"]
        mem = res["path"][-RECALL:]
    return ours, sw, pl

res = np.array([campaign(s) for s in range(SEEDS)])
ours, sw, pl = res[:,0], res[:,1], res[:,2]
print(f"\n  {SEEDS} reefs, {DIVES}-dive campaigns, pilot recall = {RECALL} cells\n")
print(f"  coverage sweep  {sw.mean():5.1f}")
print(f"  human pilot     {pl.mean():5.1f}")
print(f"  reef savior     {ours.mean():5.1f}   "
      f"{ours.mean()/sw.mean():.2f}x sweep, {ours.mean()/pl.mean():.2f}x pilot\n")
print(f"  lose to pilot:  {np.mean(ours < pl):5.1%}")
print(f"  tie with pilot: {np.mean(ours == pl):5.1%}")
print(f"  beat pilot:     {np.mean(ours > pl):5.1%}\n")
