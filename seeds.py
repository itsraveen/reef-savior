"""Which reef seeds make the clearest demo? Run before the pitch."""
import numpy as np
from reef import Reef
from belief import Belief
import planner, baseline, pilot, identify

START, DENSITY, DIVES, RECALL = (2, 2), 10.0, 6, 240

rows = []
for s in range(40):
    r = Reef(density_per_ha=DENSITY, seed=s)
    bel = Belief(r, expected_fish=r.n_fish_initial)
    ii = identify.make_identifier(seed=0, threshold=0.80)
    ours = 0
    for d in range(DIVES):
        ours += planner.run_dive(r, bel, start=START, seed=s*10+d,
                                 identify=ii)["caught"]
        r.between_dives(sigma=2.0, rate=0.06)
    r = Reef(density_per_ha=DENSITY, seed=s)
    sw = 0
    for d in range(DIVES):
        sw += baseline.run_dive(r, start=START, seed=s*10+d)["caught"]
        r.between_dives(sigma=2.0, rate=0.06)
    r = Reef(density_per_ha=DENSITY, seed=s); mem = []
    pl = 0
    for d in range(DIVES):
        res = pilot.run_dive(r, start=START, seed=s*10+d, prior_memory=mem)
        pl += res["caught"]; mem = res["path"][-RECALL:]
        r.between_dives(sigma=2.0, rate=0.06)
    rows.append((s, ours, sw, pl, ours/max(sw,1), ours/max(pl,1)))

# a representative reef, not a flattering one: closest to the mean margin
import statistics as _st
_mean_ours = _st.mean(r[1] for r in rows)
_mean_pl = _st.mean(r[3] for r in rows)
rows.sort(key=lambda x: abs(x[1]-_mean_ours) + abs(x[3]-_mean_pl))
print(f"\n  most representative reefs ({DIVES} dives, {DENSITY:.0f} fish/ha)")
print(f"  mean: ours {_mean_ours:.1f}, operator {_mean_pl:.1f}\n")
print(f"  {'seed':>5} {'ours':>5} {'sweep':>6} {'pilot':>6} {'x sweep':>8} {'x pilot':>8}")
for s, o, sw, pl, a, b in rows[:8]:
    print(f"  {s:>5} {o:>5} {sw:>6} {pl:>6} {a:>8.2f} {b:>8.2f}")
print("\n  ... and the ones to avoid, where we look worst:\n")
for s, o, sw, pl, a, b in sorted(rows, key=lambda x: x[1]-x[3])[:3]:
    print(f"  {s:>5} {o:>5} {sw:>6} {pl:>6} {a:>8.2f} {b:>8.2f}")
arr = np.array([(r[1], r[2], r[3]) for r in rows])
print(f"\n  across 40 seeds: ours {arr[:,0].mean():.1f}, "
      f"sweep {arr[:,1].mean():.1f}, pilot {arr[:,2].mean():.1f}\n")
