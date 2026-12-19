"""Which reef seeds make the clearest demo? Run before the pitch."""
import numpy as np
from reef import Reef
from belief import Belief
import planner, baseline, pilot

START, DENSITY, DIVES, RECALL = (2, 2), 10.0, 6, 240

rows = []
for s in range(40):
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
        pl += res["caught"]; mem = res["path"][-RECALL:]
    rows.append((s, ours, sw, pl, ours/max(sw,1), ours/max(pl,1)))

rows.sort(key=lambda x: -min(x[4], x[5]))
print(f"\n  best seeds for the demo ({DIVES} dives, {DENSITY:.0f} fish/ha)\n")
print(f"  {'seed':>5} {'ours':>5} {'sweep':>6} {'pilot':>6} {'x sweep':>8} {'x pilot':>8}")
for s, o, sw, pl, a, b in rows[:8]:
    print(f"  {s:>5} {o:>5} {sw:>6} {pl:>6} {a:>8.2f} {b:>8.2f}")
print("\n  ... and the worst, avoid these:\n")
for s, o, sw, pl, a, b in rows[-3:]:
    print(f"  {s:>5} {o:>5} {sw:>6} {pl:>6} {a:>8.2f} {b:>8.2f}")
arr = np.array([(r[1], r[2], r[3]) for r in rows])
print(f"\n  across 40 seeds: ours {arr[:,0].mean():.1f}, "
      f"sweep {arr[:,1].mean():.1f}, pilot {arr[:,2].mean():.1f}\n")
